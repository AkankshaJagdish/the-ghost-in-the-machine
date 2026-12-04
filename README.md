# The Ghost in the Machine

Upload a photo of a room. The app detects objects, places haunting effects on them, writes a short ghost story, and renders an interactive 3D haunted scene in the browser. Built for Kiroween 2026.

Status: backend and frontend pass automated tests and build. Real browser rendering, Postgres, Docker and the SAM detector have not been tested. See [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md).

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
- Endpoints: `POST /api/haunt`, `POST /api/haunt/default`, `GET /api/scenes/{id}`, `GET /api/health`.

## Environment variables

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | SQLAlchemy URL | `sqlite:///./ghost.db` |
| `LLM_API_KEY` | Narrative LLM key (server only) | empty, template narrative |
| `LLM_MODEL`, `LLM_BASE_URL` | LLM model and OpenAI-compatible base URL | `gpt-4o-mini`, OpenAI |
| `SAM_MODEL_PATH` | MobileSAM checkpoint; needs torch | empty, heuristic detector |
| `MAX_UPLOAD_MB` | Upload limit | 8 |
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
