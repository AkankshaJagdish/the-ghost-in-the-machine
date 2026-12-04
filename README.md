# The Ghost in the Machine

Upload a photo of a room. The production backend image runs a YOLO11n object detector (exported to ONNX, run by ONNX Runtime on CPU, no torch) and finds sofas, chairs, TVs, beds and tables in the photo. It places haunting effects on those objects, writes a short ghost story, and renders an interactive 3D haunted scene in the browser. Built for Kiroween 2026, Costume Contest category.

**What YOLO can and cannot see.** The detector uses COCO classes, mapped to `sofa`, `chair`, `tv`, `bed` and `table`. It never produces `window`, `door`, `mirror`, `lamp`, `painting` or `bookshelf`. If a photo has none of the five supported objects, the app returns a default haunted room and flags it (`fallbacks.vision` true, detector `default`). Without a model file (for example a plain `make setup` checkout with `DETECTOR` unset) the detector is a seeded heuristic that ignores image content and reports `detector: "heuristic"`.

Status: **not deployed.** There is no public URL (docs use the token `<LIVE_URL>`). `render.yaml` is a prepared **free** Render Blueprint (two free web services and a free Postgres, no paid plan), not applied on Render; the earlier paid layout is kept as `render.paid.yaml`. Verified: backend and frontend tests, lint, type check and build; PostgreSQL 16 with Alembic; the compose stack under Podman (not Docker itself); Playwright browser tests on Chrome with software WebGL (the last rerun could not launch Chrome); YOLO detection on real room photos on CPU, in the torch image and in the ONNX production image (measured peak RSS of the whole backend about 286 MB, see [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md)). Not verified: live LLM narrative (no key; the response reports `story.provider` and `story.fallback`), the MobileSAM detector class, a public HTTPS deployment, and any Kiro IDE, CLI, Web or Crew execution. See [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md) and [KIROWEEN_SUBMISSION.md](KIROWEEN_SUBMISSION.md).

## Quickstart

```bash
make setup                      # venv + pip install + npm install
cp .env.example .env            # optional: set LLM_API_KEY for LLM narrative
# terminal 1 (backend)
cd backend && ../.venv/bin/uvicorn app.main:app --port 8000
# terminal 2 (frontend, http://localhost:3000)
cd frontend && BACKEND_URL=http://localhost:8000 npm run dev
```

With no LLM key, no YOLO weights and no GPU, the app uses deterministic fallbacks: a heuristic detector, template narrative, and a default room. To run the real detector locally without torch: `DETECTOR=onnx ONNX_MODEL_PATH=backend/models/yolo11n.onnx DETECTOR_STRICT=true`; `docker compose up --build` uses it by default. The torch YOLO path (`backend/requirements-vision.txt`, `YOLO_MODEL_PATH`, `backend/Dockerfile.torch`) is still supported. SQLite is used when `DATABASE_URL` is unset.

Checks: `make lint test build PY=.venv/bin/python`, and `python scripts/scan_secrets.py`.

## Architecture

```
Browser (Next.js + Three.js) -> /api/* route handler (server-only BACKEND_URL) -> FastAPI
FastAPI -> Crew orchestrator: Vision -> Haunting Engine -> Narrative -> Scene -> QA
        -> SQLAlchemy/Alembic -> PostgreSQL (SQLite in tests)
```

- `backend/app/agents/`: vision (heuristic and optional SAM detector), narrative (LLM provider with template fallback), scene, QA.
- `backend/app/haunting/`: Haunting Engine, placement rules and asset library.
- `backend/app/crew/orchestrator.py`: runs the stages, with fallback and one QA repair.
- `frontend/src/`: upload UI, scene viewer, fallback scene, API proxy. The LLM key never reaches the browser.
- Request limits: the proxy and an ASGI middleware reject bodies over `MAX_UPLOAD_MB` (plus 64 KB multipart framing) with 413 before parsing. Over-limit `POST /api/haunt*` calls get 429 with `Retry-After`. The backend keys the limit on `X-Forwarded-For` only when the direct peer is in `TRUSTED_PROXIES`; see docs/DEPLOYMENT.md. Caveat: with the default `TRUSTED_PROXY_HOPS=0` and port 3000 exposed directly, a caller can choose its own bucket by sending `X-Forwarded-For`, so the limit only holds per client behind a reverse proxy you control (set `TRUSTED_PROXY_HOPS=1`).
- Scene links: `GET /api/scenes/{id}` is intentionally unauthenticated. IDs are 128-bit random, so a scene is shared by link, like an unlisted URL. Scenes hold only generated content, never the uploaded photo.
- Endpoints: `POST /api/haunt`, `POST /api/haunt/default`, `GET /api/scenes/{id}`, `GET /api/health`, `GET /api/ready` (both are allowlisted in the frontend proxy; `/api/openapi.json` is not).

## Environment variables

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | SQLAlchemy URL | `sqlite:///./ghost.db` |
| `LLM_API_KEY` | Narrative LLM key (server only) | empty, template narrative |
| `LLM_MODEL`, `LLM_BASE_URL` | LLM model and OpenAI-compatible base URL | `gpt-4o-mini`, OpenAI |
| `DETECTOR` | `auto`, `sam`, `yolo`, `onnx` or `heuristic` | `auto` (the backend image sets `onnx`) |
| `DETECTOR_STRICT` | With `DETECTOR=yolo`, `onnx` or `sam`, an unavailable detector stops startup instead of using the heuristic | `false` (the backend image sets `true`) |
| `ONNX_MODEL_PATH` | YOLO11n ONNX model for `DETECTOR=onnx` (needs only `onnxruntime`, `numpy`, `pillow`) | empty (the backend image sets `/app/models/yolo11n.onnx`) |
| `MAX_PIXELS` | Largest decoded upload in pixels (memory bound) | 40000000 (the backend image sets 16000000) |
| `YOLO_MODEL_PATH` | Torch YOLO weights file for `DETECTOR=yolo`; needs `backend/requirements-vision.txt` | empty (`backend/Dockerfile.torch` sets `/app/models/yolo11n.pt`) |
| `NEXT_PUBLIC_SOURCE_URL` | Frontend footer "Source code" link (AGPL-3.0 section 13) | this repository on GitHub |
| `SAM_MODEL_PATH` | MobileSAM checkpoint; needs torch | empty, heuristic detector |
| `MAX_UPLOAD_MB` | Upload limit | 8 |
| `RATE_LIMIT_PER_MINUTE` | Per-client limit on `POST /api/haunt*`, in memory per process; 0 disables | 20 |
| `TRUSTED_PROXIES` | CIDRs whose `X-Forwarded-For` is believed. Not set in the Render Blueprint | empty |
| `PROXY_SHARED_SECRET` | Shared token the frontend proxy sends; the backend takes the client address only from requests carrying it | empty (generated by the Blueprint; required by compose) |
| `GLOBAL_RATE_LIMIT_PER_MINUTE` | Total `POST /api/haunt*` bound per backend process | 0 (the Blueprint sets 120) |
| `POSTGRES_HOST` | With `POSTGRES_USER/PASSWORD/DB/PORT`, builds a URL-encoded `DATABASE_URL` | unset |
| `CORS_ORIGINS` | Comma-separated origins | `http://localhost:3000` |
| `AUTO_CREATE_TABLES` | Create tables at startup | `true` |
| `BACKEND_URL` | Frontend proxy target, server only. Use the public `https://` URL on the free Render topology | `http://localhost:8000` |
| `UPSTREAM_TIMEOUT_MS` | How long the frontend proxy waits for the backend (a sleeping free backend needs about a minute) before answering 504 | 120000 |
| `BACKEND_HOSTPORT` | Alternative to `BACKEND_URL`: `host:port` without scheme (used by `render.paid.yaml`). `BACKEND_URL` wins if both are set | unset |
| `POSTGRES_USER/PASSWORD/DB` | docker-compose database | `ghost` |

## Deployment

- Local: `cp .env.example .env`, set `POSTGRES_PASSWORD` and `PROXY_SHARED_SECRET`, then `docker compose up --build`. Verified with podman-compose; `scripts/compose_smoke.sh` checks a running stack.
- Hosted (prepared, not deployed): `render.yaml` is a free Render Blueprint: a free frontend web service, a free backend web service (public URL, API guarded by a generated shared secret, ONNX detector), and a free Postgres. Free limits apply: services sleep after 15 idle minutes and take about a minute to wake, and the free database expires after 30 days. The paid alternative (private backend, torch image) is `render.paid.yaml`. No hosting credential was available, so there is no public URL yet.

Steps and caveats: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Values you must supply: [docs/CREDENTIALS.md](docs/CREDENTIALS.md).

## How Kiro Was Used

Everything below was produced by an AI coding agent working in a sandbox from the Kiro spec-driven layout. It was not done inside a live Kiro IDE session, and no Kiro IDE feature (hook triggers, Power activation, MCP connection, Crew run) has been verified in the IDE.

Authored in Kiro file formats under `.kiro/`:

- Specs: `.kiro/specs/{vision,narrative,orchestration}/` each with requirements, design and tasks.
- Steering: `.kiro/steering/{coding-standards,design-system,agent-behavior}.md`.
- Hooks: `.kiro/hooks/` auto-lint, pre-commit tests, secret scan (`.kiro.hook` files). Their commands were run by hand, not triggered by Kiro.
- MCP: `.kiro/settings/mcp.json` points to `scripts/asset_mcp_server.py`. Tested with a handler unit test and a stdio `tools/list` call, not from Kiro. The Power also has `mcp.json`.
- Power: `.kiro/powers/haunting-assets/` (POWER.md, assets, templates). Not installed in Kiro.
- Crew workflow: `.kiro/crew/workflow.yaml` and [docs/CREW_WORKFLOW.md](docs/CREW_WORKFLOW.md). The runtime is a Python orchestrator that implements the documented workflow. It is not executed by Kiro Crew.
- Property-based testing: Hypothesis tests for the Haunting Engine and for vision bounding boxes (run by pytest, outside Kiro).

No Kiro IDE, CLI or Web session took place while building this repo, so there are no Kiro usage recordings. The Evidence table in [KIROWEEN_SUBMISSION.md](KIROWEEN_SUBMISSION.md) separates artifacts that exist from integrations that executed, and lists the steps to verify each one in Kiro IDE. Demo: [docs/DEMO_OUTLINE.md](docs/DEMO_OUTLINE.md), [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md), Devpost text: [docs/DEVPOST.md](docs/DEVPOST.md).

## Licensing

This repository's own files are MIT ([LICENSE](LICENSE)). The production backend image bundles the YOLO11n model exported to ONNX (a derivative of the AGPL-3.0 `yolo11n.pt` weights; exporting does not change that) and runs it with ONNX Runtime (MIT). It does not contain Ultralytics code; the optional `backend/Dockerfile.torch` image does. Treat the deployed backend as AGPL-3.0 material; relicensing the repository is the owner's decision. AGPL-3.0 section 13 gives users who interact with the deployed service over a network the right to the Corresponding Source. The complete source of this project is public at [github.com/AkankshaJagdish/the-ghost-in-the-machine](https://github.com/AkankshaJagdish/the-ghost-in-the-machine) and the web footer links to it. The Ultralytics code is used unmodified. Commercial use without AGPL compliance needs an Ultralytics Enterprise License. Details and caveats: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). This is documentation, not legal advice.
