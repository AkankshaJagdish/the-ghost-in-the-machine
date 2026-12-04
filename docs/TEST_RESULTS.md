# Test Results

Run in the development sandbox (Python 3.11, Node 22). Commands: `make lint test build PY=.venv/bin/python` and `python scripts/scan_secrets.py`.

| Command | Result |
|---|---|
| `ruff check backend scripts` | All checks passed |
| `npm run lint` and `tsc` (frontend) | Pass |
| `pytest backend/tests scripts` | 66 passed (60 backend, 6 scripts; includes request limit tests, Haunting Engine and vision bbox Hypothesis tests, scanner tests) |
| `npm test` (vitest) | 7 files, 20 tests passed |
| `npm run build` (Next.js 15.5) | Compiled; 4 static pages; `/api/[...path]` dynamic |
| `python scripts/scan_secrets.py` | No hardcoded secrets found |
| Smoke (earlier feature): backend + `next start`, curl via proxy | `/api/health`, `/api/haunt/default` OK; bad upload returned 415 detail; disallowed path 404 |

## Integration attempts in this feature
- Docker: `docker info` failed (podman, "could not find a working conmon binary"). No image was built and `docker compose up` was not run.
- Postgres: not available, so the Alembic migration was not run against Postgres.
- Headless browser: `pip install playwright` worked, but the driver failed to start (missing `libatomic.so.1`). No browser check of the landing page or WebGL was done.

## Tested / Untested / Stubbed

| Item | Status | Notes |
|---|---|---|
| Haunting Engine placement | Tested | Property-based and unit tests |
| Vision bbox validity (heuristic) | Tested | Hypothesis test |
| Upload validation | Tested | Unit and API tests |
| Request body cap (backend middleware, proxy helper), rate limit | Tested | API tests (413 by content-length and by streamed bytes, 429, forwarded-IP keying), vitest for `readCapped`. The proxy route handler itself was not exercised end to end after this change |
| Orchestrator, QA, fallbacks | Tested | Backend tests |
| API endpoints | Tested | FastAPI TestClient on SQLite, plus curl smoke |
| Frontend components, proxy | Tested | vitest, build, curl smoke |
| MCP asset server | Tested | Handler unit test, manual stdio `tools/list` |
| Secret scanner | Tested | Unit tests, run on repo |
| LLM provider | Mock-tested only | httpx MockTransport; no live API call |
| SAM detector | Untested | No torch, weights or GPU |
| Heuristic detector | Stubbed | Seeded stand-in; does not recognize objects in the photo |
| Real-browser WebGL, touch, audio, contrast | Untested | |
| PostgreSQL and Alembic on Postgres | Untested | Tests use SQLite |
| Dockerfiles, docker-compose | Untested | No working container runtime. Non-root users, `npm ci`, Alembic-on-start and required password are unrun edits |
| Kiro hooks, Power, MCP, Crew in the Kiro IDE | Untested | See KIROWEEN_SUBMISSION.md |
