# Kiroween 2026 Submission: The Ghost in the Machine

## Concept
Upload a room photo and get an interactive haunted 3D scene with a generated ghost story.

## What exists and was tested
- FastAPI backend with Vision, Haunting Engine, Narrative, Scene and QA stages run by a Python orchestrator. 61 Python tests pass (SQLite).
- Next.js and Three.js frontend. 16 vitest tests, type check, lint and production build pass. A curl smoke test through the proxy passed.
- Property-based tests (Hypothesis) for the Haunting Engine and vision bounding boxes.

Details and gaps: [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md).

## Actual Kiro usage
The Kiro artifacts were written as files by an AI coding agent in a sandbox, following Kiro formats. They were not created or exercised in the Kiro IDE.

| Requirement | Artifact | Status |
|---|---|---|
| Three specs | `.kiro/specs/{vision,narrative,orchestration}` (requirements, design, tasks) | Authored. Not used via the Kiro spec UI. |
| Three steering docs | `.kiro/steering/*.md` | Authored. Not confirmed loaded by Kiro. |
| Three hooks | `.kiro/hooks/*.kiro.hook` | Authored. Underlying commands run manually. Not triggered by Kiro. |
| MCP server | `.kiro/settings/mcp.json`, `scripts/asset_mcp_server.py` | Server tested standalone. Not connected from Kiro. |
| Custom Power | `.kiro/powers/haunting-assets/` | Authored. Not installed in Kiro. |
| Property-based tests | `backend/tests/test_haunting_properties.py`, `test_vision_properties.py` | Run and passing. |
| Crew workflow | `.kiro/crew/workflow.yaml`, `docs/CREW_WORKFLOW.md` | Documented. Implemented as a Python orchestrator, not run by Kiro Crew. |

## Not done or unverified
Real browser WebGL rendering, Docker builds, Postgres, live LLM calls, SAM detection, and all Kiro IDE integrations. See [docs/CREDENTIALS.md](docs/CREDENTIALS.md).
