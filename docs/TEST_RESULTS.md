# Test Results

Run in the development sandbox (Python 3.11, Node 22). Commands: `make lint test build PY=.venv/bin/python` and `python scripts/scan_secrets.py`.

## Free deployment: ONNX detector and free Render Blueprint

Run in the same sandbox (8 cores, 31 GB RAM, Podman 5.2.3, Python 3.11, Node 22, onnxruntime 1.32.0, numpy 2.4.6). Nothing here ran on Render.

### ONNX vs torch YOLO (`scripts/compare_detectors.py`, same images, conf 0.25, the same COCO subset)
Images are the two Wikimedia room photos used before (`dining_room.jpg`, `living_room.jpg`, in `/projects/sandbox/_w/img`; `dining_room.jpg` and `kitchen.jpg` are also in `backend/tests/fixtures`).

| Image | torch | onnx | Matched objects, IoU | Difference |
|---|---|---|---|---|
| dining_room | 6 (4 chair, 2 table) | 5 | table 0.994, chair 0.968, chair 0.989, chair 0.977, table 0.988 | one chair at confidence 0.264 (threshold 0.25) is missing in ONNX. ONNX confidences differ by up to 0.09 |
| living_room | 3 (tv, chair, sofa) | 3 | tv 0.993, chair 0.846, sofa 0.967 | none in labels or count |
| kitchen | 0 (default room) | 0 (default room) | n/a | same flagged fallback |

The differences come from resizing: Pillow bilinear (antialiased) in ONNX preprocessing against OpenCV bilinear in torch. Class labels, counts and bounding boxes agree except for the one borderline detection.

### Memory, startup, latency (Podman, `localhost/ghost-backend:onnx`, Postgres 16 container, host network)
Peak RSS is `VmHWM` of PID 1 (uvicorn, the whole backend process including onnxruntime and the psycopg client, not the Postgres server). Requests: 5 per image, then one maximum-size upload (4000x4000 px noise JPEG, 4.27 MB, the 16 MP cap).

| Run | Cold start (run to `/api/health` 200, with Alembic on an empty DB) | After startup + warm-up | After normal photos | After max-size upload | Request median (960 px photo) | Max-size upload |
|---|---|---|---|---|---|---|
| no CPU limit | 3.6 s | 176 MB peak | 184 MB peak | **286 MB peak** (150 MB at rest after) | 0.13 s | 0.33 s |
| `--cpus 0.1` (enforced) | 31.9 s | 176 MB | 184 MB | **286 MB peak** | 1.30 s | 3.50 s |
| `--cpus 0.1`, `MAX_PIXELS=40000000`, 6300x6300 px 7.5 MB JPEG | 32.1 s | 176 MB | 184 MB | **476 MB peak** | 1.30 to 1.40 s | 6.60 s |

- **Memory limit: not enforced.** The sandbox's cgroup v2 root exposes only `cpuset cpu pids`, with no `memory` controller. With `cgroups=disabled`, `--memory 100m` was accepted but a 300 MB allocation succeeded. With cgroups enabled, `--memory` fails (`opening file memory.max ... No such file or directory`). So no run was made under a real 512 MB limit. The numbers above are measured peak RSS, not an observed survive-under-limit.
- **`--cpus 0.1` was enforced** (a 1.0 s CPU loop took 9.9 s wall; without the flag 1.0 s). That is a CFS quota. Render's free CPU share may behave differently.
- **Judgement.** With the shipped `MAX_PIXELS=16000000`, the worst measured peak is 286 MB, about 226 MB (44%) under 512 MB. That is a reasonable margin for one request at a time, but not proven: concurrent max-size uploads were not measured (decode runs before the inference lock, so two simultaneous 16 MP uploads could add roughly another 100 MB), Render may count memory differently, and Render's kernel and page cache are not the sandbox's. With the old 40 MP cap the peak was 476 MB (36 MB headroom), which is not safe, so the image sets `MAX_PIXELS=16000000`. One memory fix made along the way: upload validation held three copies of the decoded image, now two (peak 344 MB to 286 MB at 16 MP).
- Image size: 428 MB (torch image 1.74 GB). Runtime has no torch and no ultralytics (checked in the image: `find_spec` gives `None` for both). Strict startup with a missing model exits 1 with `DetectorUnavailableError`. The container runs as uid 999.

### Passed
| Check | Command | Result |
|---|---|---|
| Lint (Python) | `ruff check backend scripts` | All checks passed |
| Lint, type check (frontend) | `npm run lint`, `npx tsc --noEmit` | Pass |
| Python tests incl. Hypothesis | `pytest scripts`; `pytest backend/tests` | 18 passed; 107 passed, 1 skipped (was 92) |
| New backend tests | `backend/tests/test_onnx_detector.py`, one new test in `test_api.py` | NMS, decode and letterbox maths, strict startup failure (missing and corrupt model), no heuristic fallback in strict mode, ONNX env settings, content dependence on `dining_room.jpg` vs `kitchen.jpg` with the real model, `/api/ready` detector fields only with the proxy token, 403 on a public backend without or with a wrong secret |
| Frontend tests | `npm test` (vitest) | 11 files, 45 tests (was 43): 504 on upstream timeout, https backend URL and abort signal |
| Production build | `npm run build` | Compiled |
| Secret scan | `python scripts/scan_secrets.py` | OK |
| Render Blueprint | `python scripts/check_render_blueprint.py` (free profile) and `... render.paid.yaml` (paid profile) | both OK against the published schema; free profile asserts only `type: web` and `plan: free`, no `pserv`, no pre-deploy command |
| Whole make target | `make lint test build scan PY=.venv/bin/python` | Exit 0 |
| Images | `podman build` backend (`ghost-backend:onnx`, sha256 of model checked at build, `-c constraints.txt`), frontend (via compose) | Built |
| Compose stack on Postgres | `scripts/compose_smoke.sh` (`COMPOSE=podman-compose`, `SKIP_E2E=1`) | Exit 0. `/api/ready` through the proxy: `onnx`, loaded, strict. Anonymous backend `/api/ready`: `{"status":"ready"}`. Dining room: real detections `chair, table`; kitchen: flagged default room; 415 on a fake PNG; scene 200, unknown scene 404; Postgres `0001`, 3 scenes, 3 stories; scene survives down/up (Alembic rerun at head); rate limit 20 x 200, then 429 |
| `scripts/verify_live.sh` against a local frontend and public-style backend (containers, host network, `SKIP_RATE=1`) | `verify_live.sh http://127.0.0.1:3000 http://127.0.0.1:8000` | ALL CHECKS PASSED, including: backend without secret 403 on `POST /api/haunt/default`, `POST /api/haunt`, `GET /api/scenes/abc`; wrong secret 403; `/docs` and `/openapi.json` 404; anonymous `/api/ready` has only `status` |
| Playwright e2e | `local_e2e.sh` (uvicorn with `DETECTOR=onnx`, `next start`, Chrome at `/usr/local/bin/chrome`) | 10 passed (24 s) |
| Real inference through the frontend proxy on two different images | compose smoke above and `bench_client.py` | dining room and living room give different real labels; kitchen gives the flagged default room |

### Failed
None.

### Skipped
| Item | Reason |
|---|---|
| One backend test | Opt-in live torch YOLO test (`test_yolo_live_two_images_differ`), needs `YOLO_MODEL_PATH` and `VISION_TEST_IMAGES` |
| `scripts/verify_live.sh` rate-limit probe | `SKIP_RATE=1` locally: there is no Render edge, so the spoofed-header probe is not meaningful |

### Blocked or not verified
| Item | Detail |
|---|---|
| 512 MB memory enforcement | Not possible here (no memory cgroup controller). Peak RSS measured instead |
| Render deployment, real cold start, real free CPU speed, real `X-Forwarded-For` | No Render credential. Not run |
| Whether the Blueprint form accepts an empty `BACKEND_URL` | Not verifiable offline |
| Render CLI `blueprints validate` | Needs CLI and login |
| Torch image after the `requirements.txt` change (it now also installs `numpy==2.4.6` and `onnxruntime==1.32.0`) | `backend/Dockerfile.torch` was not rebuilt in this run |
| Live LLM narrative, Kiro IDE, CLI, Web and Crew | Not available |
| Concurrent max-size uploads | Not measured |
| ONNX export reproducibility | Not byte-reproducible: two exports on this machine gave different sha256 (same size). The committed file and its recorded hash are the reference |

## Earlier regression (FEAT-004, torch image, old Blueprint)

Run on the final tree, no `.env` committed (a throwaway `.env` with random values was generated for the compose run and deleted; no values printed). Python 3.11 venv, Node 22, Next.js 15.5, Podman 5.2.3 with the sandbox workarounds in DEPLOYMENT.md.

### Passed
| Check | Command | Result |
|---|---|---|
| Lint (Python) | `ruff check backend scripts` | All checks passed |
| Lint (frontend) | `npm run lint` (eslint) | Pass |
| Type check | `cd frontend && npx tsc --noEmit` | Pass |
| Python tests incl. Hypothesis | `pytest scripts`; `pytest backend/tests` | 14 passed; 92 passed, 1 skipped |
| Frontend tests | `npm test` (vitest) | 11 files, 43 tests passed |
| Production build | `npm run build` (next build) | Compiled |
| Secret scan | `python scripts/scan_secrets.py` | OK, no hardcoded secrets |
| Render Blueprint check | `scripts/check_render_blueprint.py` | `render.yaml: OK` (checked against the published schema, not applied on Render) |
| Whole make target | `make lint test build scan PY=.venv/bin/python` | Exit 0 |
| Backend image | `podman build -t ghost-backend:prod backend` | Built (layers cached from earlier runs) |
| Frontend image and compose stack | `scripts/compose_smoke.sh` via sandbox wrapper with `COMPOSE=podman-compose`, `SKIP_E2E=1` | Exit 0. Both images built; `/api/ready` reports detector `yolo`, strict; dining room fixture gives yolo `chair, table`; kitchen fixture gives the flagged default room; 415 on a fake PNG; scene 200 and unknown scene 404; Postgres `0001`, 3 scenes, 3 stories; scene survives `down`/`up`; rate limit 20 x 200 then 429 |
| Postgres migration and read/write | `alembic upgrade head`, `scripts/pg_readwrite_check.py`, downgrade/upgrade (Postgres 16 alpine, Podman) | `0001 (head)`, `PASS`, round trip OK |
| MCP server | stdio `initialize` and `tools/list` | Responds with `haunting-assets` and `list_assets`, `get_template` |
| Hook, Power and workflow files | parse `.kiro/hooks/*`, `.kiro/powers/haunting-assets/mcp.json`, `.kiro/crew/workflow.yaml` | Valid JSON and YAML |

### Failed
None.

### Skipped
| Item | Reason |
|---|---|
| One backend test | Opt-in live YOLO test (`test_yolo_live_two_images_differ`), needs `YOLO_MODEL_PATH` and `VISION_TEST_IMAGES`. Its live behaviour is covered by the compose smoke run |
| Playwright inside `compose_smoke.sh` | `SKIP_E2E=1`, because Chrome cannot launch (see Blocked) |

### Blocked
| Item | Detail |
|---|---|
| Playwright e2e | Tried once with `/usr/local/bin/chrome`: `chrome --headless --no-sandbox --disable-gpu --use-gl=swiftshader --disable-crash-reporter --disable-breakpad` with `HOME` set to a writable directory hung with no output (60 s timeout), and `local_e2e.sh` (uvicorn, `next start`, `playwright test`) was killed at its 200 s timeout with no test output. Troubleshooting stopped there, as planned. The last passing browser run is FEAT-003 (10/10, Chrome 151, SwiftShader) |
| Live LLM narrative | No LLM credential |
| Render deployment | No hosting credential. No public URL; docs use `<LIVE_URL>` |
| Kiro IDE, CLI, Web and Crew execution | Not available in the sandbox. See the Evidence table in [KIROWEEN_SUBMISSION.md](../KIROWEEN_SUBMISSION.md) |
| Real Docker | Only Podman is available; `docker compose` was not run |

Notes: `/api/ready` and `/api/health` are both allowlisted in the frontend proxy (the smoke script label was corrected from "not proxied" to "allowlisted"). The older tables below record earlier runs and keep their original wording where it is history.

## Earlier run

| Command | Result |
|---|---|
| `ruff check backend scripts` | All checks passed |
| `npm run lint` and `tsc` (frontend) | Pass |
| `pytest scripts`, `pytest backend/tests` | 6 passed; 68 passed, 1 skipped (includes request limit tests, Haunting Engine and vision bbox Hypothesis tests, scanner tests) |
| `npm test` (vitest) | 8 files, 25 tests passed |
| `npm run build` (Next.js 15.5) | Compiled; 4 static pages; `/api/[...path]` dynamic |
| `python scripts/scan_secrets.py` | No hardcoded secrets found |
| Smoke (earlier feature): backend + `next start`, curl via proxy | `/api/health`, `/api/haunt/default` OK; bad upload returned 415 detail; disallowed path 404 |

## Integration run (FEAT-003, release readiness)

Everything below was run in the sandbox. Container runtime: Podman 5.2.3 (the `docker` binary is a symlink to `podman`; there is no Docker daemon, `/var/run/docker.sock` refuses connections). Orchestration: `podman-compose` 1.6.0 reading the repo's unchanged `docker-compose.yml`. Real Docker (`docker compose`) was NOT run; see "Not verified" below.

### Diagnosis of the earlier blockers
| Blocker | Exact error | Cause and workaround |
|---|---|---|
| Podman | `could not find a working conmon binary (...): invalid argument` | conmon exists at `/inner_container/usr/local/lib/podman/conmon`; pointed `conmon_path` and `helper_binaries_dir` there through `CONTAINERS_CONF` |
| Podman | `mkdir /var/lib/containers: read-only file system`, also `/run/lock`, `/run/containers`, `/etc/containers`, `/var/tmp`, `/var/cache` | Read-only root fs. Ran inside `unshare -m` with tmpfs/bind mounts over those paths, vfs storage under a scratch dir |
| Podman | `crun: enable controllers ... cgroup.subtree_control: Read-only file system` | `mount -o remount,rw /sys/fs/cgroup` in the same mount namespace |
| Compose | `podman network create ... --subnet 172.28.0.0/24` exit 125 | A stale bridge from an earlier run (`podman2`) held that subnet; deleted the interface |
| Compose | `container and volume share lock ID 1: deadlock` | `podman system renumber` after clearing leftovers |
| Healthcheck | `depends_on: service_healthy` | No systemd timers in the sandbox, so `podman healthcheck run` was looped by hand. Docker runs healthchecks itself |
| Playwright | `libatomic.so.1` missing, `cdn.playwright.dev` 400 | A Chrome for Testing 151 binary already exists at `/usr/local/bin/chrome`; used through `CHROME_PATH`. No browser download needed |

### PostgreSQL and Alembic: VERIFIED
`postgres:16-alpine` (PostgreSQL 16.16) on the host network, backend code on the host venv with `POSTGRES_*` (password containing `@ : / %`):

- `alembic upgrade head` exit 0, `alembic current` = `0001 (head)`.
- `\dt`: `alembic_version`, `uploads`, `scenes`, `stories`.
- `scripts/pg_readwrite_check.py`: `dialect=postgresql driver=psycopg`, `alembic_version=0001`, `PASS` (POST `/api/haunt/default`, GET `/api/scenes/{id}` 200, one story row).
- `alembic downgrade base` then `upgrade head` round trip: ends at `0001 (head)`.

### Production images and compose stack: VERIFIED (Podman)
`scripts/compose_smoke.sh` (run through a sandbox wrapper that substituted Podman for Docker and looped the healthcheck by hand; the committed file itself was not run unmodified), fresh volume, password from a generated `.env` (never printed, file removed afterwards):

| Check | Result |
|---|---|
| Build `backend` (python:3.11-slim) and `frontend` (node:22-alpine, `npm ci`, `next build`) | Both built and tagged |
| `up -d` | db `Up (healthy)`, backend `Up` on `127.0.0.1:8000`, frontend `Up` on `3000` |
| Migrations on start | Backend came up with schema `0001` in Postgres (`alembic_version`) |
| `GET :8000/api/health`, `/api/ready` | 200 `{"status":"ok"}`, 200 `{"status":"ready"}` |
| Networking | frontend container to `backend:8000` OK; backend to `db:5432` OK; db has no published port; frontend container address 172.28.0.10 |
| Proxy routes (`:3000/api/...`) | `health` 200; `haunt/default` 200; `scenes/{id}` 200; unknown scene 404; text file posted as PNG 415 with detail; `ready` and `openapi.json` 404 (not allowlisted) |
| Postgres rows after requests | version `0001`, 1 scene, 1 story |
| Persistence | `compose down` (volume kept), `up`, same scene id returns 200 |
| Rate limit through the proxy | 20 x 200 then 429, 429 from one client. This does NOT show separate buckets per client (a single shared bucket gives the same result). Two clients through compose were not tested. Separate buckets are covered only by the unit test of `client_key` and by the header observation in the review fixes section |

Not verified: real `docker compose` (Docker daemon unavailable); Docker's own healthcheck scheduling; `docker build` BuildKit behavior; the frontend 3000 port is published on all interfaces by design.

### Real browser smoke tests: VERIFIED
`frontend/e2e/smoke.spec.ts`, Playwright 1.65 with Chrome for Testing 151, headless, SwiftShader software WebGL. Run twice: against a local `next start` + uvicorn (SQLite), and against the compose frontend with Postgres. 10 of 10 passed both times. Screenshots (JPEG) are in `docs/screenshots/`.

| Test | Covers |
|---|---|
| landing page and CTA | h1, CTA moves focus to the file input, upload panel scrolls into view |
| upload validation | client rejects `.txt`; server rejects a fake PNG (415) and shows the error, no scene |
| haunted scene renders | WebGL context present, no fallback, `/api/haunt` returned a scene id, scene fetched back via proxy |
| orbit and click-reveal | drag changes canvas pixels; clicking an object in 3D selects it and shows its beat |
| audio mute toggle | `aria-pressed` and label flip off/on/off. Playwright cannot hear audio: this checks UI state only, not sound output |
| keyboard navigation | skip link, Tab order, Enter on CTA, arrow keys and `+` change the view, Enter on an object button |
| loading, error, recovery | "Summoning..." disables input; forced 500 shows the message; default room recovers |
| WebGL fallback | with `getContext("webgl*")` forced to null, the text scene renders and objects reveal beats |
| reduced motion | `prefers-reduced-motion` stops CSS animation and the render loop (two frames identical) |
| mobile layout | 390x844 touch viewport, no horizontal overflow before or after a scene |

Limits: Chromium only; SwiftShader, not a GPU; no Firefox or Safari; touch gestures (pinch) not driven; the mobile test checks overflow and screenshots, not visual design; no colour-contrast audit; no check that sound is audible. The default `make test` does not run Playwright.

Run it: `cd frontend && npm ci && npx playwright install chromium && E2E_BASE_URL=http://localhost:3000 npm run e2e` (set `CHROME_PATH` to use an existing Chrome).

### Other
- New `GET /api/ready` (database check, 503 if unreachable or unmigrated) with two tests. It is not exposed through the frontend proxy.
- `make lint test build scan`: ruff clean, 68 backend tests passed (1 skipped), 6 script tests passed, 25 vitest passed, build OK, secret scan OK (with no `.env` in the tree).
- `npm audit` PostCSS advisories (GHSA-qx2v-qp2m-jg93, GHSA-6g55-p6wh-862q, GHSA-fxqj-rqcc-2cmp, GHSA-r28c-9q8g-f849): before, `2 vulnerabilities (1 moderate, 1 high)`, postcss <=8.5.22 nested under `next@15.5.29` (next pins 8.4.31), with `npm audit fix --force` offering only `next@16.5.0`. Mitigation applied without Next 16: `overrides: {"next": {"postcss": "^8.5.34"}}` in `frontend/package.json`, lockfile regenerated. After: `found 0 vulnerabilities`; `npm ls postcss` shows 8.5.34 under next; tsc, eslint, vitest (33 tests) and `npm run build` pass. The advisories concern PostCSS parsing and stringifying CSS and source maps. PostCSS runs in Next at build time on this repo's own CSS, not on user input at runtime, so exposure was build-time only. Note this forces a newer PostCSS than Next 15 declares; `next build` succeeded, but Next does not officially test that pairing.
- Proxy hardening (FEAT-001): `PROXY_SHARED_SECRET` (403 without `x-ghost-proxy-token` on `/api/*` except GET health and ready), single `x-ghost-client-ip` believed only with a valid token, and `GLOBAL_RATE_LIMIT_PER_MINUTE` as a bound. Render's X-Forwarded-For behaviour is not documented and is not assumed.

## Final run (FEAT-004, after all release changes)

Run on the final tree, with no `.env` present. Python 3.11 venv, Node 22, Next.js 15.5.

| Check | Command | Result |
|---|---|---|
| Lint (Python) | `ruff check backend scripts` | All checks passed |
| Lint (frontend) | `npm run lint` (eslint) | Pass |
| Type check | `cd frontend && npx tsc --noEmit` | Pass, no output |
| Python tests incl. Hypothesis | `pytest scripts` and `pytest backend/tests` | 6 passed; 68 passed, 1 skipped (opt-in live YOLO test) |
| Frontend tests | `npm test` (vitest) | 8 files, 25 tests passed |
| Production build | `npm run build` | Compiled; `/` static, `/api/[...path]` dynamic |
| Secret scan | `python scripts/scan_secrets.py` | `OK: no hardcoded secrets found` (covers the new `render.yaml`) |
| Render Blueprint | `yaml.safe_load(render.yaml)` | Valid YAML. Not validated by Render, not deployed |
| MCP server | stdio `initialize` and `tools/list` to `scripts/asset_mcp_server.py` | Responds with `list_assets` and other tools |
| Hook files | parse each `.kiro/hooks/*.kiro.hook` as JSON | All three valid JSON. Not triggered by Kiro |

Lint, tests, build and scan ran in one `make lint test build scan PY=.venv/bin/python` invocation, exit code 0. The last three rows were run separately.

### Frontend and backend smoke test (local, SQLite, heuristic detector)
uvicorn on 8000 and `next start` on 3000 with `BACKEND_URL` pointing at the backend.

| Request | Status |
|---|---|
| backend `GET /api/health`, `GET /api/ready` | 200, 200 |
| frontend `GET /` | 200 |
| proxy `GET /api/health` | 200 |
| proxy `GET /api/ready`, `GET /api/openapi.json` | 404, 404 (not allowlisted, as intended) |
| proxy `POST /api/haunt/default` | 200, 5 objects |
| proxy `GET /api/scenes/{id}` for that scene, and for an unknown id | 200, 404 |
| proxy `POST /api/haunt` with a text file labelled PNG | 415 `Unsupported file type. Use JPEG, PNG, or WebP` |
| proxy `POST /api/haunt` with a generated 320x240 JPEG | 200 |

The JPEG run used the heuristic detector (no YOLO weights configured), so its objects do not reflect the image.

### Playwright e2e: NOT RERUN (environment)
`CHROME_PATH=/usr/local/bin/chrome npm run e2e` failed 10 of 10 at browser launch, before any page loaded: `chrome_crashpad_handler: --database is required`, then the browser exited with SIGTRAP. The same crash happens with `chrome --headless --no-sandbox --dump-dom data:...` and no repo code, and with `HOME`/`XDG_*` pointed at a writable directory, so the sandbox's process restrictions changed since FEAT-003; it is not a test failure. No frontend code changed in FEAT-004. The last passing browser run is the FEAT-003 one above (10/10).

### Deployment: NOT DONE
No hosting credential was present (names checked only). `render.yaml` and [DEPLOYMENT.md](DEPLOYMENT.md) describe the deployment; nothing was deployed and no public URL exists.

### Kiro integrations: NOT EXECUTED
No Kiro IDE, CLI, Web or Crew was available. Artifacts exist and are tracked (`git ls-files .kiro`: 20 files; none ignored). See the audit in [KIROWEEN_SUBMISSION.md](../KIROWEEN_SUBMISSION.md).

## Tested / Untested / Stubbed

| Item | Status | Notes |
|---|---|---|
| Haunting Engine placement | Tested | Property-based and unit tests |
| Vision bbox validity (heuristic) | Tested | Hypothesis test |
| Upload validation | Tested | Unit and API tests |
| Request body cap (backend middleware, proxy helper), rate limit | Tested | API tests (413 by content-length and by streamed bytes, 429, forwarded-IP keying), vitest for `readCapped`. The proxy route handler was exercised through compose and Playwright, and against a header-echo backend (see review fixes), but has no automated test |
| Orchestrator, QA, fallbacks | Tested | Backend tests |
| API endpoints | Tested | FastAPI TestClient on SQLite, plus curl smoke |
| Frontend components, proxy | Tested | vitest, build, curl smoke |
| MCP asset server | Tested | Handler unit test, manual stdio `tools/list` |
| Secret scanner | Tested | Unit tests, run on repo |
| LLM provider | Mock-tested only | httpx MockTransport; no live API call. BLOCKED live: no credential env var set (see CREDENTIALS.md) |
| YOLO detector (`YoloDetector`) | Live-tested on CPU | Real inference on two room photos, results differ by content; opt-in test `test_yolo_live_two_images_differ` (skipped by default). Mocked/offline tests cover the fallback path |
| SAM detector class | Untested | MobileSAM weights ran via Ultralytics on CPU (about 65 s per image), but `SamDetector` (mobile_sam package) was not run |
| Heuristic detector | Stubbed | Seeded stand-in; does not recognize objects. Reported as `detector: "heuristic"`, never as real inference |
| Real-browser WebGL, keyboard, mobile viewport, reduced motion | Tested | Playwright, Chrome 151, SwiftShader (see above) |
| Real audio output, touch pinch, colour contrast, non-Chromium browsers | Untested | |
| PostgreSQL and Alembic on Postgres | Tested | Postgres 16 via Podman, upgrade, read/write, downgrade round trip |
| Dockerfiles, docker-compose | Tested under Podman | Built and run with podman-compose. Not run with Docker itself |
| Kiro hooks, Power, MCP, Crew in the Kiro IDE | Untested | See KIROWEEN_SUBMISSION.md |
| Public HTTPS deployment (`render.yaml`) | Untested | No hosting credential; not deployed |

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

Default suite after the change: `make lint test` with `PY=.venv/bin/python`: 64 backend passed at that point (68 on the final tree), 1 skipped (live YOLO test). With `YOLO_MODEL_PATH` and `VISION_TEST_IMAGES=dining_room.jpg,living_room.jpg` set, the live test passes (25 passed in `test_agents.py`).

## Live LLM (FEAT-002)

BLOCKED. No credential variable was present (names checked, values never printed). No live generation was run. Mocked-transport tests only. Setup steps: [CREDENTIALS.md](CREDENTIALS.md#enabling-the-live-llm-narrative).

## Review fixes (release readiness review 2026-01-02)

Run after the fixes with `PY=.venv/bin/python make lint test build scan`: ruff clean, 6 script tests, 68 backend tests passed (1 skipped), 25 vitest passed, build OK, secret scan OK. No browser or Docker rerun was done in this pass.

- Header behaviour, observed on Next.js 15.5 `next start` with a small echo server as `BACKEND_URL` (local, not compose): no caller header gives `X-Forwarded-For: ::ffff:127.0.0.1`; `1.2.3.4` stays `1.2.3.4`; `1.2.3.4, 5.6.7.8` stays unchanged (nothing appended). This matches the assumption in `clientIp.ts` and confirms a direct caller can pick its bucket at `TRUSTED_PROXY_HOPS=0`. Documented in README, `.env.example` and DEPLOYMENT.md. Not fixed in code: the route handler cannot tell a caller header from one Next added.
- `clientIp` returns null (backend falls back to the proxy peer) when the header has fewer entries than hops. New vitest case.
- `RateLimiter` is capped at 10,000 keys (expired, then oldest evicted). New test.
- Unknown `DETECTOR` values log a warning before falling back. New test.
- Compose forwards `DETECTOR` and `YOLO_MODEL_PATH`. Using YOLO in compose still needs torch and weights added to the image by the user. Not run.
- Not addressed: Render hop count (needs a first deploy to check, stated in DEPLOYMENT.md); two-client compose test (Docker/Podman not rerun); YOLO evidence images stay outside the repo; the AGPL note for the optional Ultralytics dependency stays in CREDENTIALS.md.

## Production backend image with YOLO11n (FEAT-002)

Built and run with Podman 5.2.3 in the restricted sandbox (vfs storage, cgroups disabled, see docs/DEPLOYMENT.md).

- `podman build -t ghost-backend:prod backend` succeeded. CPU wheels `torch 2.15.0+cpu` and `torchvision 0.29.2+cpu` came from `download.pytorch.org/whl/cpu` (no CUDA wheels). `ultralytics 8.4.226` was installed with `--no-deps` so `opencv-python` (needs libGL) is not pulled in, `opencv-python-headless 5.1.0.95` is used. The weights download was verified in the build: `/app/models/yolo11n.pt: OK` (sha256 `0ebbc80d...644ee1`).
- Image size: 1.74 GB (`podman images`). The image runs as uid 999 `ghost`.
- Startup log line: `detector loaded: yolo weights=yolo11n.pt bytes=5613764 sha256=0ebbc80d4a76`. Ready about 10 s after `podman run` (migrations, model load, warm-up).
- `GET /api/ready`: `{"status":"ready","detector":"yolo","detector_loaded":true,"strict":true}`.
- `POST /api/haunt` with the real photos (SQLite `DATABASE_URL`, run inside the container because of `--network none`):

| Photo | `fallbacks.vision` | Labels |
|---|---|---|
| dining_room.jpg | false | 4 chair, 2 table |
| living_room.jpg | false | chair, sofa, tv |
| kitchen.jpg | true (default room, detector `default`) | lamp, mirror, painting, sofa, window (default room objects) |

- `--network none`: identical results, so nothing is downloaded at runtime.
- Strict startup with `YOLO_MODEL_PATH=/nonexistent.pt`: the container exits with code 1 and a `DetectorUnavailableError: YOLO weights file not found` traceback.
- Memory, measured as `VmHWM` of the uvicorn process (PID 1 in the container): 453 MB after startup and warm-up, 502 MB after three inferences (960 px photos). With `--memory 512m` the container stayed up and was not OOM-killed, but this sandbox runs with cgroups disabled, so the limit was recorded and not enforced. That result does not prove the image survives a real 512 MB limit. Peak RSS of 502 MB leaves about 10 MB of headroom before counting page cache and the kernel, so plan for `1c-2g` on Render, not `0.5c-512mb`.
- Inference is serialized with a lock, so concurrent requests queue instead of multiplying memory.
- Host tests: `pytest backend/tests` passes (87 passed, 1 skipped by default); with `YOLO_MODEL_PATH` and `VISION_TEST_IMAGES=dining_room.jpg,living_room.jpg` set the live YOLO test passes. `ruff check backend scripts` clean. Frontend: `tsc`, `eslint`, vitest (35 tests, with new footer tests) pass.
- `scripts/compose_smoke.sh` now asserts detector yolo and the fixture photo results. It was edited for this feature but the full compose stack was not re-run after the edit.
