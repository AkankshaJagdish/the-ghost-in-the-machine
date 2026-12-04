# Deployment

Status: none of this was executed. No container runtime worked in the build sandbox.

## docker-compose
```bash
cp .env.example .env     # set POSTGRES_PASSWORD, optionally LLM_API_KEY
docker compose up --build
```
Services: `db` (postgres:16-alpine, healthcheck), `backend` (uvicorn on 8000), `frontend` (next start on 3000, `BACKEND_URL=http://backend:8000`).

The backend creates tables at startup (`AUTO_CREATE_TABLES=true`). To use Alembic instead, set it to `false` and run `alembic upgrade head` in `backend/` with `DATABASE_URL` set. The migration has only been run on SQLite.

## Notes
- Expose only the frontend publicly. `BACKEND_URL` and `LLM_API_KEY` are server-side only.
- Set `CORS_ORIGINS` to the public frontend origin if the backend is exposed.
- The frontend image runs `npm install` and `npm run build` inside the image; this build is unverified.
- Change the default `ghost/ghost` database credentials and do not publish port 5432.
- SAM: needs torch and mobile_sam installed in the backend image and a checkpoint mounted at `SAM_MODEL_PATH`. Not included.
