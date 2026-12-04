# Orchestration Spec: Design

- Workflow definition: `.kiro/crew/workflow.yaml`; documented in `docs/CREW_WORKFLOW.md`.
- Runtime: `backend/app/orchestrator.py` executes stages sequentially, each agent a pure function over Pydantic models.
- Haunting Engine: `backend/app/haunting.py`, uses the asset library (`.kiro/powers/haunting-assets/assets/library.json`, copied or referenced by the backend).
- Persistence: SQLAlchemy models, `runs` table; tests use SQLite, deployment uses PostgreSQL.
- API: `POST /api/haunt` (multipart), `GET /api/runs/{id}`, `GET /api/health`.
- Property tests: placements are compatible, unique per object, deterministic for a given seed, never reference missing objects.
