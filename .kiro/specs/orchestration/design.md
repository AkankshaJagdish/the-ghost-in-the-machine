# Orchestration Spec: Design

- Workflow definition: `.kiro/crew/workflow.yaml`; documented in `docs/CREW_WORKFLOW.md`.
- Runtime: `backend/app/crew/orchestrator.py` executes stages sequentially, each agent a pure function over Pydantic models.
- Haunting Engine: `backend/app/haunting/engine.py`; the library and templates are copied to `backend/app/data/` (a test asserts they match the Power), uses the asset library (`.kiro/powers/haunting-assets/assets/library.json`, copied or referenced by the backend).
- Persistence: SQLAlchemy models, `uploads`, `scenes`, and `stories` tables (Alembic migration 0001); tests use SQLite, deployment uses PostgreSQL.
- API: `POST /api/haunt` (multipart), `POST /api/haunt/default`, `GET /api/scenes/{id}`, `GET /api/health`.
- Property tests: placements are compatible, unique per object, deterministic for a given seed, never reference missing objects.
