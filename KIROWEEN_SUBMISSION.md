# Kiroween 2026 Submission: The Ghost in the Machine

**Category: Costume Contest.** Ambition: Overall First Place. This file states what is verified and what is not, so judges can check each claim.

## Concept
Upload a photo of a room. The app finds the furniture, places haunting effects on it, writes a short ghost story that names those objects, and renders the room as an interactive haunted 3D scene in the browser. The "costume" is the UI: a polished, accessible haunted interface over a working detection and generation pipeline.

## Release status
**Not ready to publish as a live demo.** The code, tests and containers work, but there is no public deployment and several integrations have not run. Summary:

| Area | Status |
|---|---|
| Backend (FastAPI, five-stage pipeline, Alembic) and frontend (Next.js, Three.js) | VERIFIED: tests, lint, type check, production build, local smoke test (see [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md)) |
| Real object detection | VERIFIED on CPU with YOLO11n on real room photos; optional, off unless weights are configured |
| PostgreSQL 16 and the compose stack | VERIFIED under Podman and podman-compose; not run with Docker itself |
| Real browser (WebGL, keyboard, mobile viewport, reduced motion) | VERIFIED once: Playwright 10/10 on Chrome 151 with SwiftShader (FEAT-003). The final rerun could not launch Chrome in the sandbox (see TEST_RESULTS) |
| Live LLM narrative | BLOCKED: no LLM credential. Template narrative is used and labelled as such |
| SAM detector class | NOT RUN |
| Public HTTPS deployment | BLOCKED: no hosting credential. `render.yaml` is prepared, not validated by Render. No URL exists |
| Kiro IDE, CLI, Web and Crew integrations | NOT EXECUTED: none of these tools existed in the build sandbox |

## Kiro requirements audit
"Exists" means the artifact is in the repo and tracked by git. "Executed" means it ran in its intended Kiro environment. All `.kiro/` files were written by an AI coding agent in a sandbox, following Kiro file formats.

| GamePlan requirement | Artifact | Exists | Executed in Kiro | What was actually checked |
|---|---|---|---|---|
| Three complete specs | `.kiro/specs/{vision,narrative,orchestration}/` with `requirements.md`, `design.md`, `tasks.md` | Yes (9 files) | No | Files read; the code they describe is implemented and tested. Never opened in the Kiro spec UI |
| Three steering documents | `.kiro/steering/{coding-standards,design-system,agent-behavior}.md` | Yes | No | Rules followed by hand; not confirmed loaded by Kiro |
| Three functioning hooks | `.kiro/hooks/{auto-lint,pre-commit-tests,secret-scan}.kiro.hook` | Yes, valid JSON | No | The commands they ask for (`make lint`, `make test`, `scripts/scan_secrets.py`) run and pass. The hooks themselves never fired. "Functioning" is not proven |
| MCP integration | `.kiro/settings/mcp.json` launching `scripts/asset_mcp_server.py` | Yes | No | Server answers `initialize` and `tools/list` over stdio (rerun in FEAT-004) and has a unit test. Never connected from Kiro |
| Custom Kiro Power | `.kiro/powers/haunting-assets/` (`POWER.md`, `assets/library.json`, `templates/narrative.json`) | Yes | No | Not installed or activated in Kiro |
| Property-based tests | `backend/tests/test_haunting_properties.py` (5 properties), `test_vision_properties.py` (1) | Yes | Yes, with pytest and Hypothesis | Pass in the final run. These run outside Kiro, which is their intended environment |
| Kiro Crew orchestration | `.kiro/crew/workflow.yaml`, [docs/CREW_WORKFLOW.md](docs/CREW_WORKFLOW.md) | Yes | No | The runtime is a Python orchestrator (`backend/app/crew/orchestrator.py`) that follows the workflow and is tested. That is not evidence that Kiro Crew ran anything |
| Kiro IDE, CLI and Web usage docs | README "How Kiro Was Used", this file, [docs/CREDENTIALS.md](docs/CREDENTIALS.md) | Partly: they describe the artifacts and how to verify them, not a recorded Kiro session | No | No Kiro IDE, CLI or Web session took place, so there are no transcripts or screenshots of one |

Repository hygiene: `LICENSE` is MIT (Copyright 2026 Akanksha Jagdish) at the repo root and linked from the README. `git ls-files .kiro` lists all 20 `.kiro` files, and `git check-ignore` reports none of them ignored.

### To turn "exists" into "executed"
Open the repo in Kiro IDE, then: confirm the three specs and steering files appear; edit a `.py` file to fire Auto Lint and Secret Scan; start a commit from the agent to fire Pre-commit Tests; enable the `haunting-assets` MCP server and call `list_assets`; install the Power; run the Crew workflow if Crew is available. Record screenshots for the submission.

## Demo
Under-three-minute outline: [docs/DEMO_OUTLINE.md](docs/DEMO_OUTLINE.md). Screenshots from the real browser run: [docs/screenshots/](docs/screenshots/).

## What is left before publishing
1. Deploy with `render.yaml` ([docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)) and confirm the public HTTPS URL works.
2. Optionally set an LLM key and confirm `narrative.provider` is `llm`.
3. Exercise the Kiro artifacts in Kiro IDE as above and update the audit table with what actually ran.
4. Push the branch and open the pull request.
