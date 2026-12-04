---
inclusion: always
---
# Coding Standards

- Frontend: Next.js App Router, React, TypeScript with `strict: true`. No `any`; prefer `unknown` plus narrowing.
- Backend: Python 3.11, type hints everywhere, Pydantic models at boundaries, `ruff` for lint.
- Secrets only from environment variables. Never in code, logs, or client bundles. Never use `NEXT_PUBLIC_` for secrets.
- Validate all external input (uploads, request bodies) at the API boundary.
- Every agent has a deterministic fallback so tests need no network, GPU, or API key.
- Tests: pytest and Hypothesis (backend), Vitest (frontend). Run `make lint` and `make test` before committing.
- Docs contain no em dashes and state honestly what is tested versus stubbed.
- Commit messages use `feat:`, `fix:`, `chore:`, `docs:`, `refactor:` prefixes.
