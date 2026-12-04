"""Runtime settings read from the environment. Secrets never leave the server."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy.engine import URL

DATA_DIR = Path(__file__).parent / "data"


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def database_url_from_env() -> str:
    """DATABASE_URL if set, else built from POSTGRES_* so the password is URL-encoded, else SQLite."""
    explicit = os.environ.get("DATABASE_URL", "").strip()
    if explicit:
        return explicit
    host = os.environ.get("POSTGRES_HOST", "").strip()
    if host:
        url = URL.create(
            "postgresql",
            username=os.environ.get("POSTGRES_USER", "ghost"),
            password=os.environ.get("POSTGRES_PASSWORD") or None,
            host=host,
            port=_int("POSTGRES_PORT", 5432),
            database=os.environ.get("POSTGRES_DB", "ghost"),
        )
        return url.render_as_string(hide_password=False)
    return Settings.database_url


@dataclass(frozen=True)
class Settings:
    database_url: str = "sqlite:///./ghost.db"
    max_upload_mb: int = 8
    max_dimension: int = 8000
    min_dimension: int = 32
    max_pixels: int = 40_000_000
    llm_api_key: str = field(default="", repr=False)
    llm_model: str = "gpt-4o-mini"
    llm_base_url: str = "https://api.openai.com/v1"
    sam_model_path: str = ""
    yolo_model_path: str = ""
    onnx_model_path: str = ""
    detector: str = "auto"  # auto | sam | yolo | onnx | heuristic
    # With detector yolo, onnx or sam, an unavailable detector stops startup instead of using the heuristic stand-in.
    detector_strict: bool = False
    cors_origins: tuple[str, ...] = ("http://localhost:3000",)
    auto_create_tables: bool = True
    rate_limit_per_minute: int = 20
    # Across all clients, POST /api/haunt*: a bound on CPU use if per-client keys are defeated. 0 disables.
    global_rate_limit_per_minute: int = 0
    # Shared with the frontend proxy. When set, /api/* (except health and ready) needs header x-ghost-proxy-token.
    proxy_shared_secret: str = field(default="", repr=False)
    # CIDRs or IPs of proxies whose X-Forwarded-For is believed. Empty: the header is ignored.
    trusted_proxies: tuple[str, ...] = ()

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @classmethod
    def from_env(cls) -> Settings:
        origins = os.environ.get("CORS_ORIGINS", "http://localhost:3000")
        return cls(
            database_url=database_url_from_env(),
            max_upload_mb=_int("MAX_UPLOAD_MB", 8),
            max_pixels=_int("MAX_PIXELS", cls.max_pixels),
            llm_api_key=os.environ.get("LLM_API_KEY", ""),
            llm_model=os.environ.get("LLM_MODEL") or cls.llm_model,
            llm_base_url=os.environ.get("LLM_BASE_URL") or cls.llm_base_url,
            sam_model_path=os.environ.get("SAM_MODEL_PATH", ""),
            yolo_model_path=os.environ.get("YOLO_MODEL_PATH", ""),
            onnx_model_path=os.environ.get("ONNX_MODEL_PATH", ""),
            detector=os.environ.get("DETECTOR", "auto").strip().lower() or "auto",
            detector_strict=os.environ.get("DETECTOR_STRICT", "false").strip().lower() in ("1", "true", "yes"),
            cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip()),
            auto_create_tables=os.environ.get("AUTO_CREATE_TABLES", "true").lower() == "true",
            rate_limit_per_minute=_int("RATE_LIMIT_PER_MINUTE", 20),
            global_rate_limit_per_minute=_int("GLOBAL_RATE_LIMIT_PER_MINUTE", 0),
            proxy_shared_secret=os.environ.get("PROXY_SHARED_SECRET", "").strip(),
            trusted_proxies=tuple(p.strip() for p in os.environ.get("TRUSTED_PROXIES", "").split(",") if p.strip()),
        )
