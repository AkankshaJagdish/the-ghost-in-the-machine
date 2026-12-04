"""FastAPI application. Exposes POST /api/haunt and GET /api/scenes/{id}."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.agents.narrative import NarrativeProvider, build_provider
from app.agents.vision import Detector, build_detector, describe_detector, warm_up
from app.config import Settings
from app.crew.orchestrator import CrewResult, run_crew
from app.db import Base, SceneRecord, StoryRecord, Upload, make_engine, make_session_factory
from app.limits import (
    OVERHEAD_BYTES,
    TRUSTED_SCOPE_KEY,
    BodyLimitMiddleware,
    ProxyAuthMiddleware,
    RateLimiter,
    RateLimitMiddleware,
    parse_trusted_proxies,
)
from app.schemas import HauntResponse
from app.validation import UploadError, validate_image

log = logging.getLogger(__name__)


def _response(scene_id: str, r: CrewResult) -> HauntResponse:
    return HauntResponse(
        scene_id=scene_id,
        objects=r.objects,
        placements=r.placements,
        story=r.story,
        scene=r.scene,
        qa=r.qa,
        fallbacks=r.fallbacks,
    )


def create_app(
    settings: Settings | None = None,
    detector: Detector | None = None,
    provider: NarrativeProvider | None = None,
) -> FastAPI:
    cfg = settings or Settings.from_env()
    engine = make_engine(cfg.database_url)
    factory = make_session_factory(engine)
    if detector is None:
        # In strict mode this raises, the process exits and the deploy fails visibly.
        det = build_detector(
            cfg.sam_model_path,
            cfg.detector,
            cfg.yolo_model_path,
            strict=cfg.detector_strict,
            onnx_model_path=cfg.onnx_model_path,
        )
        if det.name != "heuristic":
            warm_up(det, strict=cfg.detector_strict)
        # The uvicorn logger has a handler at INFO, so this line shows in deploy logs.
        logging.getLogger("uvicorn.error").info(describe_detector(det))
    else:
        det = detector
    prov = provider or build_provider(cfg)

    @asynccontextmanager
    async def lifespan(_: FastAPI):  # type: ignore[no-untyped-def]
        if cfg.auto_create_tables:
            Base.metadata.create_all(engine)
        yield

    if not cfg.proxy_shared_secret:
        logging.getLogger("uvicorn.error").warning(
            "PROXY_SHARED_SECRET is empty: backend auth is off and any caller can name its own client address."
        )
    # /docs and /openapi.json sit outside /api/ and skip the token check, so hide them when auth is on.
    docs_off = {"docs_url": None, "redoc_url": None, "openapi_url": None} if cfg.proxy_shared_secret else {}
    app = FastAPI(title="The Ghost in the Machine", lifespan=lifespan, **docs_off)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.cors_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )
    # Last added runs first: oversized bodies, then excess requests, are rejected before any parsing.
    limiter = RateLimiter(cfg.rate_limit_per_minute)
    global_limiter = RateLimiter(cfg.global_rate_limit_per_minute) if cfg.global_rate_limit_per_minute > 0 else None
    app.add_middleware(
        RateLimitMiddleware,
        limiter=limiter,
        trusted_proxies=parse_trusted_proxies(cfg.trusted_proxies),
        global_limiter=global_limiter,
    )
    app.add_middleware(BodyLimitMiddleware, max_body=cfg.max_upload_bytes + OVERHEAD_BYTES)
    # Outermost: callers without the shared secret are refused before anything else looks at them.
    app.add_middleware(ProxyAuthMiddleware, secret=cfg.proxy_shared_secret)

    def get_db() -> Iterator[Session]:
        session = factory()
        try:
            yield session
        finally:
            session.close()

    def persist(db: Session, result: CrewResult, upload: Upload | None) -> str:
        if upload is not None:
            db.add(upload)
            db.flush()
        scene = SceneRecord(
            upload_id=upload.id if upload else None, payload={}, vision_fallback=result.fallbacks.vision
        )
        db.add(scene)
        db.flush()
        body = _response(scene.id, result)
        scene.payload = body.model_dump(mode="json")
        db.add(
            StoryRecord(
                scene_id=scene.id,
                text=result.story.text,
                beats=[b.model_dump() for b in result.story.beats],
                fallback=result.story.fallback,
                provider=result.story.provider,
            )
        )
        db.commit()
        return scene.id

    @app.exception_handler(UploadError)
    async def upload_error(_: Request, exc: UploadError) -> JSONResponse:
        return JSONResponse(status_code=exc.status, content={"detail": exc.message})

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception) -> JSONResponse:
        log.error("unhandled error: %s", type(exc).__name__)
        return JSONResponse(status_code=500, content={"detail": "Something went wrong in the haunted machinery"})

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/ready")
    def ready(request: Request) -> JSONResponse:
        """Readiness: the process is up and the database answers and has been migrated. Detector details are
        shown only without proxy auth (local use) or to a caller holding the shared secret, so a publicly
        reachable backend reveals nothing beyond up or down."""
        try:
            with engine.connect() as conn:
                conn.execute(select(SceneRecord.id).limit(1))
        except SQLAlchemyError as exc:
            log.warning("readiness check failed: %s", type(exc).__name__)
            return JSONResponse(status_code=503, content={"status": "unavailable"})
        if cfg.proxy_shared_secret and not request.scope.get(TRUSTED_SCOPE_KEY):
            return JSONResponse(content={"status": "ready"})
        return JSONResponse(
            content={
                "status": "ready",
                "detector": det.name,
                "detector_loaded": det.name != "heuristic",
                "strict": cfg.detector_strict,
            }
        )

    @app.post("/api/haunt", response_model=HauntResponse)
    def haunt(file: UploadFile = File(...), db: Session = Depends(get_db)) -> HauntResponse:
        data = file.file.read(cfg.max_upload_bytes + 1)
        valid = validate_image(data, cfg)
        result = run_crew(valid.image, valid.sha256, det, prov)
        upload = Upload(
            sha256=valid.sha256,
            format=valid.format,
            width=valid.width,
            height=valid.height,
            size_bytes=valid.size_bytes,
        )
        return _response(persist(db, result, upload), result)

    @app.post("/api/haunt/default", response_model=HauntResponse)
    def haunt_default(db: Session = Depends(get_db)) -> HauntResponse:
        """Default haunted room, for users without a photo or when they decline to retry."""
        result = run_crew(None, None, det, prov)
        return _response(persist(db, result, None), result)

    @app.get("/api/scenes/{scene_id}", response_model=HauntResponse)
    def get_scene(scene_id: str, db: Session = Depends(get_db)) -> HauntResponse:
        rec = db.get(SceneRecord, scene_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="Scene not found")
        return HauntResponse.model_validate(rec.payload)

    return app


app = create_app()
