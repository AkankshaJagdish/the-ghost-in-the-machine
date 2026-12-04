# Deployment

Status: NOT deployed to any public host. No Render credential was available in the build environment, so there is no public URL and nothing here has been observed on Render. What was run: the compose stack with Podman 5.2.3 and `podman-compose`, the backend and frontend images, and the Playwright suite (see [TEST_RESULTS.md](TEST_RESULTS.md)). Docker itself was not used.

## Default target: free Render Blueprint (`render.yaml`)

The earlier Blueprint failed on a free account with `Create private service ghost-backend (service type is not available for this plan)`. Render private services are not free, and the 1c-2g plan it used is paid. The default `render.yaml` now uses only free resources. The old layout is kept as [`render.paid.yaml`](../render.paid.yaml) (see "Paid fallback" below).

```
Browser --HTTPS--> ghost-frontend (free web) --HTTPS + x-ghost-proxy-token--> ghost-backend (free web, public URL)
                                                                                   |  private network
                                                                              ghost-db (free Postgres)
```

| Resource | Type, plan | Public | Notes |
|---|---|---|---|
| `ghost-frontend` | web, Docker `./frontend`, `free` | yes | Next.js proxy, the page users open. Health check `/healthz` (does not call the backend). |
| `ghost-backend` | web, Docker `./backend`, `free` | yes, but every API route except `GET /api/health` and a minimal `GET /api/ready` needs the shared secret | Slim ONNX Runtime image. Runs `alembic upgrade head`, then uvicorn. Health check `/api/health`. |
| `ghost-db` | Postgres 16, `free`, `ipAllowList: []` | no | Reached over the private network by the backend (a free web service can send private traffic, it just cannot receive it). |
| `ghost-shared` | env group | n/a | Generated `PROXY_SHARED_SECRET`, attached to both services. |

### Why this shape (Render's documented free limits)
Checked on <https://render.com/docs/free> (content paraphrased):
- Free web services run on 0.1 CPU and 512 MB RAM (compute plan table in the same page's glossary).
- A free web service spins down after 15 minutes without inbound traffic and takes about a minute to spin up again.
- Free web services cannot receive private network traffic, so a frontend cannot call a free backend over the private network. They can send private requests to data stores in the same region.
- No persistent disks, no scaling beyond one instance, no one-off jobs, no shell access.
- 750 free instance hours per workspace per calendar month. Spun-down services do not use hours. Two services that stay awake all month would use about 1,488 hours, so keep both from being pinged around the clock. When the hours run out Render suspends all free web services until next month.
- Free Postgres: one per workspace, 1 GB, **expires 30 days after creation** with a 14-day grace period to upgrade before deletion. No backups.
- From <https://render.com/docs/blueprint-spec>: `preDeployCommand` is available for paid services only, `ipAllowList` on web services needs a Scale or Enterprise workspace (not used here), databases accept `plan`, `region`, `postgresMajorVersion`, `databaseName`, `user` and `ipAllowList` (`[]` = internal connections only), and `healthCheckPath` is for web services. The Blueprint uses none of the paid-only fields. `scripts/check_render_blueprint.py` enforces this (profile `free`: only `type: web` with `plan: free`, database `free`, no `pserv`, no pre-deploy command, no `BACKEND_HOSTPORT`).

The `free` database plan value is accepted by Render's published JSON schema (vendored in `scripts/data/`), but it is not shown in the plan table of the spec page itself; the free-tier page above is the source for its existence.

### Memory: does the backend fit 512 MB?
The torch image peaked at about 502 MB RSS, which does not fit. The ONNX image (YOLO11n exported once to `backend/models/yolo11n.onnx`, run by ONNX Runtime CPU, no torch, no ultralytics at runtime) was measured in a Podman container with Postgres: peak RSS of the whole backend process **286 MB** with a maximum-size upload, **184 MB** after normal photos. Details and caveats in [TEST_RESULTS.md](TEST_RESULTS.md). The 512 MB memory limit could NOT be enforced in the build sandbox (no memory cgroup controller), so the headroom is a measurement, not an observed pass under the limit. Render's own accounting of memory (page cache, sidecars) is unknown.

Two settings keep memory down: `MAX_PIXELS=16000000` in the image (a 40-megapixel upload peaked at 476 MB with a `--cpus 0.1` run, too close to the limit) and the uploaded image is held in memory twice at most while it is decoded.

### Exact Render steps (you need a Render account; no card is needed for free resources)
1. Sign in to <https://dashboard.render.com>, authorize the Render GitHub app for this repository if asked.
2. **New** then **Blueprint**. Select this repository and the branch to deploy. Keep the Blueprint path `render.yaml`.
3. The plan summary should list two Web Services and one Postgres, all **Free**. If it lists a private service or any paid plan, stop: you selected `render.paid.yaml` or an old branch.
4. Prompted values (`sync: false`):
   - `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` on the backend: optional, may be empty (template narrative). See [CREDENTIALS.md](CREDENTIALS.md).
   - `BACKEND_URL` on the frontend: Render has no Blueprint property for a service's public URL, and the backend does not exist yet. If the form accepts an empty value, leave it empty. If it insists on a value, enter `https://example.invalid` for now. Whether the form accepts an empty value was not verified.
5. Click **Apply**. Render builds both images and creates the database. Only one free Postgres can exist per workspace: if you already have one, the Blueprint fails; delete or upgrade the old one first.
6. When `ghost-backend` is live, copy its URL from the dashboard (shape: `https://<name>.onrender.com`; Render may add a suffix to the name, so copy it, do not guess). Open `ghost-frontend`, **Environment**, set `BACKEND_URL` to that **https** URL (no trailing path), save. Render redeploys the frontend.
7. Open the frontend URL. The first request after idle takes about a minute (see below).
8. Run `scripts/verify_live.sh https://<frontend>.onrender.com https://<backend>.onrender.com`.

`PROXY_SHARED_SECRET` is generated by Render and shared through `ghost-shared`; you never copy it. Do not paste it anywhere public: anyone holding it can call the backend directly and choose their own rate-limit identity.

### Environment variables (free Blueprint)
| Service | Variable | Value |
|---|---|---|
| both | `PROXY_SHARED_SECRET` | generated, from group `ghost-shared` |
| backend | `POSTGRES_HOST/PORT/USER/PASSWORD/DB` | `fromDatabase` (the app URL-encodes the password; no URL interpolation) |
| backend | `DETECTOR`, `ONNX_MODEL_PATH`, `DETECTOR_STRICT`, `MAX_PIXELS`, `MALLOC_ARENA_MAX` | set in the image: `onnx`, `/app/models/yolo11n.onnx`, `true`, `16000000`, `2` |
| backend | `AUTO_CREATE_TABLES`, `MAX_UPLOAD_MB`, `RATE_LIMIT_PER_MINUTE`, `GLOBAL_RATE_LIMIT_PER_MINUTE` | `false`, `8`, `20`, `120` |
| backend | `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` | optional, `sync: false` |
| frontend | `BACKEND_URL` | the backend's public **https** URL, no trailing slash |
| frontend | `UPSTREAM_TIMEOUT_MS` | `120000`: how long the proxy waits for a sleeping backend, then answers 504 "ghosts are still waking up" |
| frontend | `TRUSTED_PROXY_HOPS` | `1` |
| frontend | `MAX_UPLOAD_MB` | `8` |

### Free-tier behaviour you will notice
- **Cold start.** After 15 idle minutes both services sleep. Render says waking takes about a minute. The frontend answers its own `/healthz` without touching the backend, and its proxy waits up to 120 s for a sleeping backend. In the sandbox with `--cpus 0.1` the backend itself needed about 32 s from container start to healthy (imports, Alembic on an empty database, model load, warm-up). Render's real cold start was not measured.
- **Speed.** With a 0.1 CPU share, one detection request took about 1.3 s for a 960 px photo and 3.5 s for a 16 MP upload in the sandbox (`--cpus 0.1`, enforced there); about 0.13 s without the limit. Render's CPU scheduling may differ.
- **Database expiry.** The free Postgres expires 30 days after creation. Plan for it: upgrade it, or create a new one and re-apply the Blueprint. Scenes saved in it are lost on deletion.
- **Single instance.** The rate limiter is in memory in one process. A restart or spin-down resets it. Free services cannot scale out, so there is no cross-instance sharing issue.
- **Instance hours.** See above: do not keep both services awake with uptime pings.
- **Migrations.** Free services have no `preDeployCommand`, so the image `CMD` runs `alembic upgrade head && exec uvicorn ...`. `alembic upgrade head` is idempotent (a second run at head does nothing; checked on Postgres in the compose smoke run, which restarts the stack).

### Client identity and rate limiting when the backend is public
- The frontend proxy drops every caller header except `content-type`, then sets `x-ghost-proxy-token` (the secret) and `x-ghost-client-ip` (one address it derived) on the call to the backend.
- The backend accepts `x-ghost-client-ip` **only** on requests whose `x-ghost-proxy-token` matches. It then ignores `X-Forwarded-For` and `TRUSTED_PROXIES` for those requests. Render's edge in front of the backend therefore adds no hop to count: the backend does not parse `X-Forwarded-For` on authenticated requests. Requests without the secret get 403 on API routes before any identity logic runs (tested in `backend/tests/test_api.py`).
- `TRUSTED_PROXY_HOPS=1` applies to the frontend only: it takes the right-most `X-Forwarded-For` entry. This is an assumption about Render's edge. Render's documentation does not describe the header; a 2021 Render feedback post says Render puts the real client IP first in the list ([source](https://feedback.render.com/features/p/send-the-correct-x-forwarded-for)), and a third-party report says Render sits behind Cloudflare and offers `True-Client-IP` ([source](https://github.com/arcjet/arcjet-js/issues/3899)). Neither was verified here. If the right-most entry is an edge address, all visitors share one 20/min bucket (and the 120/min global limit applies); if a caller can inject entries on the right, they can pick buckets (the global limit still bounds total load). The client address is used for the per-client rate limit only, not for authorization.
- Real behaviour on Render is **not verified**. `scripts/verify_live.sh` probes it with spoofed `X-Forwarded-For` values. Local runs skip that probe.
- `/api/ready` on the public backend returns only `{"status":"ready"}` (or 503) to callers without the secret. Detector name, loaded state and strict flag are returned only with the secret (the frontend proxy has it) or when auth is off (local use). `/api/health` returns `{"status":"ok"}`. `/docs` and `/openapi.json` are disabled when a secret is set.
- `BACKEND_URL` must start with `https://`: the proxy sends the shared secret in a header, so an `http://` URL to a public host would expose it. Nothing in the code rejects `http://`; compose and local runs use it on a private network on purpose.
- Residual risk: the backend URL is public, so anyone can hit `/api/health`, `/api/ready` and burn instance hours by waking it. API calls without the secret are rejected before they reach the database or the detector. The anonymous `GET /api/ready` still runs one `select ... limit 1` against the database.

### Paid fallback (`render.paid.yaml`)
The previous topology: private backend (`pserv`, plan `1c-2g`) running `backend/Dockerfile.torch` (CPU torch and Ultralytics YOLO11n, about 502 MB peak RSS) and `BACKEND_HOSTPORT` from `fromService`, behind a free frontend. It needs a paid workspace plan. To use it, select `render.paid.yaml` as the Blueprint path. The frontend still supports `BACKEND_HOSTPORT` for that layout. `python scripts/check_render_blueprint.py render.paid.yaml` validates it with the `paid` profile. Not deployed either.

### After deploy
1. `https://<frontend>/healthz` returns `{"status":"ok"}`.
2. `https://<frontend>/api/ready` returns `status: ready`, `detector: onnx`, `detector_loaded: true`, `strict: true`. If the backend is asleep, expect a slow first answer or a 504 and retry.
3. `https://<backend>/api/ready` returns only `{"status":"ready"}`; `POST https://<backend>/api/haunt/default` returns 403.
4. Press "Use default room", then upload a room photo.
5. `scripts/verify_live.sh https://<frontend> https://<backend>` (set `EXPECT_LLM=1` if you configured an LLM). It has been run only against a local stack, not a Render deployment.

### Rollback
Dashboard, service, **Deploys**, roll back to the previous deploy (Render keeps the two most recent previous deploys on free services). Migrations are not reversed by a code rollback. To remove everything, delete both services, the database and the `ghost-shared` group.

### Validation done offline
- `python scripts/check_render_blueprint.py` (free profile) and `python scripts/check_render_blueprint.py render.paid.yaml` (paid profile): key allowlists, plan tables, and validation against Render's published JSON schema (`https://render.com/schema/render.yaml.json`, vendored). Covered by `scripts/test_check_render_blueprint.py`.
- The Render CLI (`render blueprints validate`) was not run: it needs the CLI and a login.

### Known unverified
- Nothing has been deployed: build time on Render, real memory use, cold-start time, whether Render's free CPU matches `--cpus 0.1`.
- `X-Forwarded-For` behaviour behind Render's edge.
- Whether the Blueprint form accepts an empty `BACKEND_URL` at creation.
- Live LLM calls (no key was available).
- That the free database `host` property resolves from a free web service in `oregon` (the docs say free web services can reach data stores in the same region).

## ONNX model: how it was produced
`backend/models/yolo11n.onnx` (10,741,396 bytes, sha256 `d5fdebff03b010f04f7545c15d963d494336f2e9483be64a386e16473194b2d6`) was exported once from the sha256-pinned `yolo11n.pt` (`0ebbc80d...4ee1`) with `python scripts/export_onnx.py --weights yolo11n.pt` (torch 2.15.0, ultralytics 8.4.226, onnx 1.23.2, onnxslim 0.1.99, opset 17, 640x640, static shape, FP32; see `backend/requirements-export.txt`). It is committed, and the Dockerfile verifies its sha256 at build. A second export on the same machine produced a different hash (same size), so the export is not byte-reproducible; treat the committed file and its recorded hash as the reference, not a rebuild. Only `onnxruntime`, `numpy` and `pillow` are used at runtime. Known difference from the torch detector: the ONNX model has a fixed 640x640 input, so images are always padded to a square, while the torch path pads to a stride multiple, and resizing uses Pillow bilinear instead of OpenCV. The measured effect is in TEST_RESULTS.md (one borderline detection differs).

## docker-compose
```bash
cp .env.example .env     # set POSTGRES_PASSWORD and PROXY_SHARED_SECRET, optionally LLM_API_KEY
docker compose up --build
```
Services: `db` (postgres:16-alpine, healthcheck), `backend` (uvicorn on 8000), `frontend` (next start on 3000, `BACKEND_URL=http://backend:8000`).

Compose uses the backend image defaults: detector `onnx`, model at `/app/models/yolo11n.onnx`, strict startup. `scripts/compose_smoke.sh` asserts that `/api/ready` (through the proxy, which holds the secret) reports `onnx` and that real photos from `backend/tests/fixtures` give detections (dining room) and a flagged default room (kitchen). The heavy torch image is `backend/Dockerfile.torch` (`dockerfile: Dockerfile.torch` under `build:`; about 1.7 GB, 502 MB peak RSS). The compose subnet `172.28.0.0/24` is fixed; if it collides, change it, the frontend `ipv4_address` and `TRUSTED_PROXIES` together.

In compose, the backend image runs `alembic upgrade head` before starting and `AUTO_CREATE_TABLES=false`, so Alembic is the only schema path. Outside compose the default is still `AUTO_CREATE_TABLES=true` (SQLite dev). The migration has been run on SQLite and on PostgreSQL 16.

## Client identity and rate limiting
- The frontend proxy discards any caller `X-Forwarded-For` and sends one address, taken from the right of the header (`TRUSTED_PROXY_HOPS` entries in from the right, minimum 1).
- The backend believes `X-Forwarded-For` only when the direct peer is in `TRUSTED_PROXIES`, then uses the right-most hop that is not itself a trusted proxy. Compose pins the frontend to 172.28.0.10 and trusts only that address, so each visitor gets a separate bucket.
- Observed on Next.js 15.5 (`next start`, a header-echo server as backend): with no caller header, Next sets `X-Forwarded-For` to the socket address (`::ffff:127.0.0.1`). With a caller header, Next leaves it unchanged and appends nothing. So the route handler cannot see the socket address when the caller sends its own `X-Forwarded-For`. If clients reach the frontend directly, a caller can still pick its own bucket by sending that header. Put a reverse proxy you control in front that overwrites the header, and set `TRUSTED_PROXY_HOPS=1`.
- The limiter holds at most 10,000 client keys. Above that it drops expired keys, then the oldest ones, so chosen keys cannot force a full scan on every request.
- The backend port is published on 127.0.0.1 only. Do not publish it on a public interface.

## Compose requirements
- Any Compose v2. The file does not use `env_file`, so Compose 2.24 is not needed. Values come from `.env` through normal interpolation.
- The database URL is built in the backend from `POSTGRES_*`, so the password may contain any characters (`@ : / # %`).

## Notes
- In compose only the frontend should be public. On the free Render topology the backend is public too but guarded by the shared secret (above). `BACKEND_URL`, `BACKEND_HOSTPORT` and `LLM_API_KEY` are server-side only.
- Set `CORS_ORIGINS` to the public frontend origin if the backend is exposed.
- The frontend image runs `npm ci` and `npm run build` inside the image; both images built under Podman.
- Compose requires `POSTGRES_PASSWORD` and `PROXY_SHARED_SECRET` (no defaults) and does not publish port 5432. Containers run as non-root users.
- Health: `GET /api/health` (process up) and `GET /api/ready` (database reachable and migrated, 503 otherwise) on the backend, reachable on `127.0.0.1:8000`. Without the shared secret `/api/ready` returns only `{"status":"ready"}`; with it (the frontend proxy sends it) it adds detector, loaded and strict. `/api/ready` is allowlisted in the frontend proxy and used by `verify_live.sh`. `/docs` and `/openapi.json` are disabled whenever `PROXY_SHARED_SECRET` is set, and the backend logs a warning at startup when it is empty (auth off).
- ONNX detector: built into the backend image (`backend/Dockerfile`). The model is committed and its sha256 is checked at build; nothing is downloaded at runtime. Outside Docker: `DETECTOR=onnx ONNX_MODEL_PATH=backend/models/yolo11n.onnx DETECTOR_STRICT=true`.
- Torch YOLO (optional): `backend/Dockerfile.torch` downloads `yolo11n.pt` at build time (sha256 checked). Outside Docker: `pip install -r backend/requirements-vision.txt && pip install --no-deps ultralytics==8.4.226`, then `DETECTOR=yolo YOLO_MODEL_PATH=...`.
- SAM: needs torch and mobile_sam installed in the backend image and a checkpoint mounted at `SAM_MODEL_PATH`. Not included.

## Verify a deployment
```bash
cp .env.example .env            # set POSTGRES_PASSWORD and PROXY_SHARED_SECRET
scripts/compose_smoke.sh        # build, up, readiness, networking, proxy routes, Postgres rows,
                                # Playwright, restart persistence, rate limit; removes the volume at the end
# COMPOSE=podman-compose scripts/compose_smoke.sh   for Podman
# SKIP_E2E=1 to skip the browser tests, KEEP=1 to leave the stack running
```
The browser tests need Chromium: `cd frontend && npm ci && npx playwright install chromium` (add `--with-deps` on Linux), or set `CHROME_PATH` to an installed Chrome.

Manual checks the script cannot do: hear the ambient sound after pressing the sound button, pinch-zoom on a real phone, view the scene on real GPU hardware and in Firefox and Safari.

## Running under Podman in a restricted sandbox
Only needed where the root filesystem is read-only (this was the case in the build sandbox). Point Podman at a conmon you have, use vfs storage in a scratch directory, and run inside `unshare -m` with writable mounts over `/run`, `/var/tmp`, `/var/cache`, `/etc` (overlay) and a remounted-writable `/sys/fs/cgroup`. Set `[containers] cgroups="disabled"` in `CONTAINERS_CONF`. Run `podman healthcheck run <db container>` in a loop if systemd timers are unavailable, and `podman system renumber` after a crashed run. On a normal host none of this is needed. With `cgroups="enabled"` (and the remount above) `--cpus 0.1` was enforced in the sandbox, but `--memory` was not available: the cgroup v2 root lists only `cpuset cpu pids`, and `podman run --memory` fails with `opening file memory.max ... No such file or directory`. With `cgroups="disabled"` both flags are accepted and silently not enforced (a 300 MB allocation under `--memory 100m` succeeded).

## Without containers
PostgreSQL only: `docker run -d -e POSTGRES_PASSWORD=... -p 5432:5432 postgres:16-alpine`, then from `backend/`: set `POSTGRES_HOST=127.0.0.1` plus `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, run `alembic upgrade head`, then `python ../scripts/pg_readwrite_check.py`.
