# Deployment

Status: NOT deployed to any public host. No hosting credential was present in the build environment (names checked, values never read: `RENDER_API_KEY`, `FLY_API_TOKEN`, `FLY_ACCESS_TOKEN`, `RAILWAY_TOKEN`, `VERCEL_TOKEN`, `HEROKU_API_KEY`, `NETLIFY_AUTH_TOKEN`; none set). There is no public URL. The compose stack was built and run with Podman 5.2.3 and `podman-compose` (see [TEST_RESULTS.md](TEST_RESULTS.md)). It has not been run with Docker itself.

## Chosen target: Render Blueprint (`render.yaml`)

Why Render: it builds the two existing Dockerfiles unchanged, gives HTTPS on an `onrender.com` URL with no certificate setup, offers managed PostgreSQL, and has private services so the backend is never public. Everything runs on CPU. Fly.io (`fly.toml` per app plus Fly Postgres) was considered; it needs two app configs, a separate Postgres app and the `flyctl` CLI, so it has more moving parts for the same result.

| Resource | Render type | Public | Notes |
|---|---|---|---|
| `ghost-frontend` | web service, Docker, `./frontend` | yes, HTTPS | Next.js proxy; only public entry point |
| `ghost-backend` | private service, Docker, `./backend` | no | runs `alembic upgrade head` then uvicorn on 8000; needs a paid instance type (private services are not on the free plan) |
| `ghost-db` | managed PostgreSQL | no (`ipAllowList: []`) | credentials passed to the backend as `POSTGRES_*` |

The Blueprint has not been validated by Render. It was checked only as valid YAML. Field names follow the Render Blueprint reference.

### Shortest sequence (needs a Render account; you supply every value)
1. Push this branch and merge it to the branch Render should deploy.
2. Render dashboard: New, Blueprint, pick this GitHub repository. Render reads `render.yaml`.
3. When prompted for `sync: false` values: leave `LLM_*` empty (or see [CREDENTIALS.md](CREDENTIALS.md)), and enter any placeholder for `BACKEND_URL`.
4. After `ghost-backend` is live, copy its internal address from its Render page and set `BACKEND_URL=http://<that internal host>:8000` on `ghost-frontend`. Save, which redeploys the frontend.
5. Open the `ghost-frontend` URL Render shows. Check `https://<frontend URL>/api/health` returns `{"status":"ok"}`, press "Use default room", then upload a room photo.

With a Render API key the same steps can be scripted, but that path was not tried here.

### Deployment caveats
- Rate limiting is in memory per process. Render scales by instance, so limits are per instance.
- `TRUSTED_PROXY_HOPS=1` assumes Render's edge appends one `X-Forwarded-For` hop. This was not observed on Render. If every visitor shares one rate-limit bucket, or a caller can pick its bucket, adjust it.
- `TRUSTED_PROXIES=10.0.0.0/8` trusts the whole private network. Narrow it if you run other services in the same Render account.
- The backend image ships the CPU YOLO11n detector (weights baked in and sha256-verified at build time, `DETECTOR=yolo`, `DETECTOR_STRICT=true`). A missing or broken detector stops startup, so a bad deploy fails visibly instead of serving invented labels. Measured peak RSS is about 502 MB (see docs/TEST_RESULTS.md), so a 512 MB instance does not have headroom: use `1c-2g` for the backend. The image is 1.74 GB and the detector is AGPL-3.0 (see THIRD_PARTY_NOTICES.md). `GET /api/ready` returns `detector`, `detector_loaded` and `strict`, so check that it says `yolo`.
- Free web services sleep when idle; the first request after a sleep is slow.

## docker-compose
```bash
cp .env.example .env     # set POSTGRES_PASSWORD and PROXY_SHARED_SECRET, optionally LLM_API_KEY
docker compose up --build
```
Services: `db` (postgres:16-alpine, healthcheck), `backend` (uvicorn on 8000), `frontend` (next start on 3000, `BACKEND_URL=http://backend:8000`).

Compose uses the backend image defaults: detector `yolo`, weights at `/app/models/yolo11n.pt`, strict startup. The first build downloads CPU torch and the weights, and the image is about 1.7 GB. `scripts/compose_smoke.sh` asserts that `/api/ready` reports `yolo` and that real photos from `backend/tests/fixtures` give yolo detections (dining room) and a flagged default room (kitchen). For a small image without the detector build with `--build-arg INSTALL_VISION=0 --build-arg DEFAULT_DETECTOR=heuristic`. The compose subnet `172.28.0.0/24` is fixed; if it collides, change it, the frontend `ipv4_address` and `TRUSTED_PROXIES` together.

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
- Expose only the frontend publicly. `BACKEND_URL` and `LLM_API_KEY` are server-side only.
- Set `CORS_ORIGINS` to the public frontend origin if the backend is exposed.
- The frontend image runs `npm ci` and `npm run build` inside the image; both images built under Podman.
- Compose requires `POSTGRES_PASSWORD` and `PROXY_SHARED_SECRET` (no defaults) and does not publish port 5432. Containers run as non-root users.
- Health: `GET /api/health` (process up) and `GET /api/ready` (database reachable and migrated, 503 otherwise) on the backend, reachable on `127.0.0.1:8000`. Neither `ready` nor `openapi.json` is exposed through the frontend proxy.
- YOLO: built into the backend image (`backend/Dockerfile`, `INSTALL_VISION=1`). Weights are downloaded once at build time from the Ultralytics assets release and checked with `sha256sum -c`; nothing is downloaded at runtime (`YOLO_OFFLINE=true`). Outside Docker: `pip install -r backend/requirements-vision.txt && pip install --no-deps ultralytics==8.4.226`, then set `YOLO_MODEL_PATH`.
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
Only needed where the root filesystem is read-only (this was the case in the build sandbox). Point Podman at a conmon you have, use vfs storage in a scratch directory, and run inside `unshare -m` with writable mounts over `/run`, `/var/tmp`, `/var/cache`, `/etc` (overlay) and a remounted-writable `/sys/fs/cgroup`. Set `[containers] cgroups="disabled"` in `CONTAINERS_CONF`. Run `podman healthcheck run <db container>` in a loop if systemd timers are unavailable, and `podman system renumber` after a crashed run. On a normal host none of this is needed.

## Without containers
PostgreSQL only: `docker run -d -e POSTGRES_PASSWORD=... -p 5432:5432 postgres:16-alpine`, then from `backend/`: set `POSTGRES_HOST=127.0.0.1` plus `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, run `alembic upgrade head`, then `python ../scripts/pg_readwrite_check.py`.
