# Kiroween 2026 Submission: The Ghost in the Machine

**Category: Costume Contest.** Ambition: Overall First Place. This file states what is verified and what is not, so judges can check each claim.

## Concept
Upload a photo of a room. The app finds the furniture, places haunting effects on it, writes a short ghost story that names those objects, and renders the room as an interactive haunted 3D scene in the browser. The "costume" is the UI: a polished, accessible haunted interface over a working detection and generation pipeline.

## Release status
**Not ready to publish as a live demo.** The code, tests and containers work, but there is no public deployment and several integrations have not run. Summary:

| Area | Status |
|---|---|
| Backend (FastAPI, five-stage pipeline, Alembic) and frontend (Next.js, Three.js) | VERIFIED: tests, lint, type check, production build, local smoke test (see [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md)) |
| Real object detection | VERIFIED on CPU with YOLO11n on real room photos, in the torch image (peak RSS about 502 MB) and in the slim ONNX production image (whole-backend peak RSS about 286 MB with a 16 MP upload; the 512 MB limit itself could not be enforced in the sandbox). Detects only sofa, chair, tv, bed and table; other photos fall back to a flagged default room |
| PostgreSQL 16 and the compose stack | VERIFIED under Podman and podman-compose; not run with Docker itself |
| Real browser (WebGL, keyboard, mobile viewport, reduced motion) | VERIFIED once: Playwright 10/10 on Chrome 151 with SwiftShader (FEAT-003). The final rerun could not launch Chrome in the sandbox (see TEST_RESULTS) |
| Live LLM narrative | BLOCKED: no LLM credential. Template narrative is used; the API reports `story.provider` and `story.fallback` |
| SAM detector class | NOT RUN |
| Public HTTPS deployment | BLOCKED: no hosting credential. `render.yaml` is a prepared free-plan Blueprint (free web services and free Postgres only; checked by `scripts/check_render_blueprint.py`, not applied on Render). The paid private-service layout is `render.paid.yaml`. No URL exists |
| Kiro IDE, CLI, Web and Crew integrations | NOT EXECUTED: none of these tools existed in the build sandbox |

## Kiro usage: what ran and what did not
All `.kiro/` files were written by an AI coding agent in a sandbox, following Kiro file formats. No Kiro IDE, CLI or Web session took place, so there are no Kiro transcripts or screenshots. "Exists" means tracked by git. "Verified" means it ran, and the table says where.

### Evidence
| GamePlan deliverable | Path | Verified | Not verified |
|---|---|---|---|
| Three specs | `.kiro/specs/{vision,narrative,orchestration}/` (`requirements.md`, `design.md`, `tasks.md`, 9 files) | Files exist and are tracked. The code they describe is implemented and tested | Never opened in the Kiro spec UI. The build was not driven by Kiro's spec flow |
| Three steering files | `.kiro/steering/{coding-standards,design-system,agent-behavior}.md` | Exist, tracked. Rules followed by hand | Not confirmed loaded by Kiro |
| Three hooks | `.kiro/hooks/{auto-lint,pre-commit-tests,secret-scan}.kiro.hook` | Valid JSON. The commands they ask for (`make lint`, `make test`, `scripts/scan_secrets.py`) run and pass | The hooks never fired inside Kiro. "Functioning" is not proven |
| MCP server | `.kiro/settings/mcp.json` -> `scripts/asset_mcp_server.py` | Server answers `initialize` and `tools/list` over stdio (rerun in FEAT-004) and has a unit test (`scripts/test_scan_secrets.py::test_mcp_server_lists_assets`) | Never connected from Kiro. The relative `scripts/...` path assumes Kiro starts it from the repo root |
| Custom Power | `.kiro/powers/haunting-assets/` (`POWER.md`, `mcp.json`, `assets/library.json`, `templates/narrative.json`) | Files exist, JSON parses. `mcp.json` was added in FEAT-004 to mirror the workspace MCP config | Not installed or activated in Kiro. Whether Kiro accepts this layout is untested |
| Property-based tests | `backend/tests/test_haunting_properties.py` (6 Hypothesis tests), `test_vision_properties.py` (1) | Pass with pytest and Hypothesis, outside Kiro | None |
| Crew workflow | `.kiro/crew/workflow.yaml`, [docs/CREW_WORKFLOW.md](docs/CREW_WORKFLOW.md) | The Python orchestrator `backend/app/crew/orchestrator.py` ran and is tested, fallbacks included | Kiro Crew never executed the workflow. The Python orchestrator is not evidence of that |
| Spec-driven flow in Kiro | specs, steering, tasks | Layout follows Kiro conventions | No Kiro session of any kind |
| Kiro IDE, CLI, Web usage | README "How Kiro Was Used", this file | Documents the artifacts | No recorded session |

Repository hygiene: `LICENSE` is MIT (Copyright 2026 Akanksha Jagdish) at the repo root. `git ls-files .kiro` lists all 21 `.kiro` files and none is gitignored.

### Checklist for the owner in Kiro IDE (to produce screenshots)
1. Open the repo folder. Open each of the three specs and capture the spec view. Confirm the three steering files show under steering.
2. Hooks: edit and save a `.py` file to trigger Auto Lint. Save a `.py` file again for Secret Scan if its patterns match. Ask the agent to commit to trigger Pre-commit Tests. Capture each firing, or note which did not fire.
3. MCP: open the MCP panel, confirm `haunting-assets` connects, call `list_assets` and `get_template`.
4. Power: install `.kiro/powers/haunting-assets` from the local path, confirm it activates and its MCP server connects.
5. Crew: if Kiro Crew is available, run `.kiro/crew/workflow.yaml` and capture the result. If not, say the workflow is defined for Crew and implemented in Python.
6. Update the Evidence table above with what actually happened. Do not claim anything you did not capture.

## Demo
Outline: [docs/DEMO_OUTLINE.md](docs/DEMO_OUTLINE.md). Timed script: [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md). Devpost text: [docs/DEVPOST.md](docs/DEVPOST.md). Screenshots from the real browser run: [docs/screenshots/](docs/screenshots/).

## What is left before publishing
1. Deploy with `render.yaml` ([docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)) and confirm the public HTTPS URL works.
2. Optionally set an LLM key and confirm `story.provider` is `llm` and `story.fallback` is false.
3. Exercise the Kiro artifacts in Kiro IDE as above and update the Evidence table with what actually ran.
4. Push the branch and open the pull request.

## Licensing
Repo files are MIT. The production backend image bundles the YOLO11n model exported to ONNX (a derivative of AGPL-3.0 weights) and runs it with MIT-licensed ONNX Runtime; the torch fallback image also bundles Ultralytics code. Treat the deployed backend as AGPL-3.0 material. Whether to relicense the whole repository is the owner's decision. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
