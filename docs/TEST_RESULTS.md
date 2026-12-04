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
| LLM provider | Mock-tested only | httpx MockTransport; no live API call. BLOCKED live: no credential env var set (see CREDENTIALS.md) |
| YOLO detector (`YoloDetector`) | Live-tested on CPU | Real inference on two room photos, results differ by content; opt-in test `test_yolo_live_two_images_differ` (skipped by default). Mocked/offline tests cover the fallback path |
| SAM detector class | Untested | MobileSAM weights ran via Ultralytics on CPU (about 65 s per image), but `SamDetector` (mobile_sam package) was not run |
| Heuristic detector | Stubbed | Seeded stand-in; does not recognize objects. Reported as `detector: "heuristic"`, never as real inference |
| Real-browser WebGL, touch, audio, contrast | Untested | |
| PostgreSQL and Alembic on Postgres | Untested | Tests use SQLite |
| Dockerfiles, docker-compose | Untested | No working container runtime. Non-root users, `npm ci`, Alembic-on-start and required password are unrun edits |
| Kiro hooks, Power, MCP, Crew in the Kiro IDE | Untested | See KIROWEEN_SUBMISSION.md |

## Real object detection (FEAT-002, live, CPU, no GPU)

Setup: `.venv/bin/pip install torch torchvision ultralytics opencv-python-headless` (PyPI CPU wheels; `opencv-python` needs `libGL`, so the headless build is used). Weights `yolo11n.pt` (5.6 MB) and `mobile_sam.pt` (40 MB) from the Ultralytics assets release, kept outside git.

Images (Wikimedia Commons, downscaled to 960 px wide, not committed):
- `dining_room.jpg`: "Abbotsford House Dining Room.jpg", CC0
- `living_room.jpg`: "Living room area.jpg", CC BY 2.0
- `kitchen.jpg`: "Futuro House no. 001, kitchen area, sink, kitchen table.jpg", CC0

Command: `python scripts/run_detector.py --detector yolo --yolo-model yolo11n.pt dining_room.jpg kitchen.jpg living_room.jpg`

| Image | detector | Result |
|---|---|---|
| dining_room | `yolo` | 2 tables (0.84, 0.59), 4 chairs (0.75, 0.67, 0.60, 0.26) |
| living_room | `yolo` | tv (0.94), chair (0.86), sofa (0.86) |
| kitchen | `default`, fallback=true | YOLO found no supported class, so the Vision Agent returned the default haunted room, labelled `default` |

The labels, counts and boxes differ by image content. Negative control: `--detector heuristic` on the same images returns invented labels (for example a "bed" and "mirror" in the kitchen, "door" and "bookshelf" in the dining room) with `detector: "heuristic"`; that output is not inference.

Limits: COCO has no window, door, mirror, lamp, painting or bookshelf class, so YOLO never emits those. No accuracy benchmark was run (three images only). A pip install of the project requirements with the heavy deps was not added to the default install.

SAM attempt (bounded): MobileSAM via `ultralytics.SAM("mobile_sam.pt")` ran on CPU, 91, 29 and 73 masks on the three images, about 65 s per image. It is class-agnostic and the repo's labels come from box geometry, so it was not chosen as the default real detector; `SamDetector` is kept and selectable with `DETECTOR=sam`.

Default suite after the change: `make lint test` with `PY=.venv/bin/python`: 64 backend passed, 1 skipped (live YOLO test), 24 vitest passed. With `YOLO_MODEL_PATH` and `VISION_TEST_IMAGES=dining_room.jpg,living_room.jpg` set, the live test passes (25 passed in `test_agents.py`).

## Live LLM (FEAT-002)

BLOCKED. No credential variable was present (names checked, values never printed). No live generation was run. Mocked-transport tests only. Setup steps: [CREDENTIALS.md](CREDENTIALS.md#enabling-the-live-llm-narrative).
