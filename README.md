# The Ghost in the Machine

Upload a photo of a room. With a YOLO weights file configured (`YOLO_MODEL_PATH`, optional deps in `backend/requirements-vision.txt`) the app detects couches, chairs, TVs, beds and tables in the photo; without them it uses placeholder objects that do not depend on the image content. It places haunting effects on those objects, writes a short ghost story, and renders an interactive 3D haunted scene in the browser. Built for Kiroween 2026.

Status: backend and frontend pass automated tests and build. Real browser rendering, Postgres and Docker have not been tested. The YOLO detector was run on real room photos on CPU; the MobileSAM-based detector class was not run. See [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md).

## Quickstart

```bash
make setup                      # venv + pip install + npm install
cp .env.example .env            # optional: set LLM_API_KEY for LLM narrative
# terminal 1 (backend)
cd backend && ../.venv/bin/uvicorn app.main:app --port 8000
# terminal 2 (frontend, http://localhost:3000)
cd frontend && BACKEND_URL=http://localhost:8000 npm run dev
```

With no LLM key, no SAM weights and no GPU, the app uses deterministic fallbacks: a heuristic detector, template narrative, and a default room. SQLite is used when `DATABASE_URL` is unset.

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
- Request limits: the proxy and an ASGI middleware reject bodies over `MAX_UPLOAD_MB` (plus 64 KB multipart framing) with 413 before parsing. Over-limit `POST /api/haunt*` calls get 429 with `Retry-After`. The backend keys the limit on `X-Forwarded-For` only when the direct peer is in `TRUSTED_PROXIES`; see docs/DEPLOYMENT.md.
- Scene links: `GET /api/scenes/{id}` is intentionally unauthenticated. IDs are 128-bit random, so a scene is shared by link, like an unlisted URL. Scenes hold only generated content, never the uploaded photo.
- Endpoints: `POST /api/haunt`, `POST /api/haunt/default`, `GET /api/scenes/{id}`, `GET /api/health`.

## Environment variables

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | SQLAlchemy URL | `sqlite:///./ghost.db` |
| `LLM_API_KEY` | Narrative LLM key (server only) | empty, template narrative |
| `LLM_MODEL`, `LLM_BASE_URL` | LLM model and OpenAI-compatible base URL | `gpt-4o-mini`, OpenAI |
| `DETECTOR` | `auto`, `sam`, `yolo` or `heuristic` | `auto` |
| `YOLO_MODEL_PATH` | Local YOLO weights file (COCO); needs `backend/requirements-vision.txt` | empty, heuristic detector |
| `SAM_MODEL_PATH` | MobileSAM checkpoint; needs torch | empty, heuristic detector |
| `MAX_UPLOAD_MB` | Upload limit | 8 |
| `RATE_LIMIT_PER_MINUTE` | Per-client limit on `POST /api/haunt*`, in memory per process; 0 disables | 20 |
| `TRUSTED_PROXIES` | CIDRs whose `X-Forwarded-For` is believed | empty |
| `POSTGRES_HOST` | With `POSTGRES_USER/PASSWORD/DB/PORT`, builds a URL-encoded `DATABASE_URL` | unset |
| `CORS_ORIGINS` | Comma-separated origins | `http://localhost:3000` |
| `AUTO_CREATE_TABLES` | Create tables at startup | `true` |
| `BACKEND_URL` | Frontend proxy target, server only | `http://localhost:8000` |
| `POSTGRES_USER/PASSWORD/DB` | docker-compose database | `ghost` |

## Deployment

`docker compose up --build` is provided but was never run here. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) and [docs/CREDENTIALS.md](docs/CREDENTIALS.md).

## How Kiro Was Used

Everything below was produced by an AI coding agent working in a sandbox from the Kiro spec-driven layout. It was not done inside a live Kiro IDE session, and no Kiro IDE feature (hook triggers, Power activation, MCP connection, Crew run) has been verified in the IDE.

Authored in Kiro file formats under `.kiro/`:

- Specs: `.kiro/specs/{vision,narrative,orchestration}/` each with requirements, design and tasks.
- Steering: `.kiro/steering/{coding-standards,design-system,agent-behavior}.md`.
- Hooks: `.kiro/hooks/` auto-lint, pre-commit tests, secret scan (`.kiro.hook` files). Their commands were run by hand, not triggered by Kiro.
- MCP: `.kiro/settings/mcp.json` points to `scripts/asset_mcp_server.py`. Tested with a handler unit test and a manual stdio `tools/list` call, not from Kiro.
- Power: `.kiro/powers/haunting-assets/` (POWER.md, assets, templates). Not installed in Kiro.
- Crew workflow: `.kiro/crew/workflow.yaml` and [docs/CREW_WORKFLOW.md](docs/CREW_WORKFLOW.md). The runtime is a Python orchestrator that implements the documented workflow. It is not executed by Kiro Crew.
- Property-based testing: Hypothesis tests for the Haunting Engine and for vision bounding boxes.

See [KIROWEEN_SUBMISSION.md](KIROWEEN_SUBMISSION.md).

## License

See [LICENSE](LICENSE).
