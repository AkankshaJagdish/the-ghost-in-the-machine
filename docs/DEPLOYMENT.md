# Deployment

Status: none of this was executed. No container runtime worked in the build sandbox.

## docker-compose
```bash
cp .env.example .env     # set POSTGRES_PASSWORD, optionally LLM_API_KEY
docker compose up --build
```
Services: `db` (postgres:16-alpine, healthcheck), `backend` (uvicorn on 8000), `frontend` (next start on 3000, `BACKEND_URL=http://backend:8000`).

In compose, the backend image runs `alembic upgrade head` before starting and `AUTO_CREATE_TABLES=false`, so Alembic is the only schema path. Outside compose the default is still `AUTO_CREATE_TABLES=true` (SQLite dev). The migration has only been run on SQLite.

## Client identity and rate limiting
- The frontend proxy discards any caller `X-Forwarded-For` and sends one address, taken from the right of the header (`TRUSTED_PROXY_HOPS` entries in from the right, minimum 1).
- The backend believes `X-Forwarded-For` only when the direct peer is in `TRUSTED_PROXIES`, then uses the right-most hop that is not itself a trusted proxy. Compose pins the frontend to 172.28.0.10 and trusts only that address, so each visitor gets a separate bucket.
- Next.js cannot see the socket address when the caller sends its own `X-Forwarded-For`. If clients reach the frontend directly, a caller can still pick its own bucket by sending that header. Put a reverse proxy you control in front that overwrites the header, and set `TRUSTED_PROXY_HOPS=1`.
- The backend port is published on 127.0.0.1 only. Do not publish it on a public interface.

## Compose requirements
- Any Compose v2. The file does not use `env_file`, so Compose 2.24 is not needed. Values come from `.env` through normal interpolation.
- The database URL is built in the backend from `POSTGRES_*`, so the password may contain any characters (`@ : / # %`).

## Notes
- Expose only the frontend publicly. `BACKEND_URL` and `LLM_API_KEY` are server-side only.
- Set `CORS_ORIGINS` to the public frontend origin if the backend is exposed.
- The frontend image runs `npm ci` and `npm run build` inside the image; this build is unverified.
- Compose requires `POSTGRES_PASSWORD` (no default) and does not publish port 5432. Containers run as non-root users. None of this has been run.
- YOLO: `pip install -r backend/requirements-vision.txt` in the image, mount a weights file (for example `yolo11n.pt`) and set `YOLO_MODEL_PATH`. Weights are not downloaded at runtime and are not in git.
- SAM: needs torch and mobile_sam installed in the backend image and a checkpoint mounted at `SAM_MODEL_PATH`. Not included.
