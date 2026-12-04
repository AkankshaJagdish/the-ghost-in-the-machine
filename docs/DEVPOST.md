# Devpost submission text

Category: **Costume Contest**. Live demo: <LIVE_URL> (not deployed yet; replace or remove this line before submitting). Source: https://github.com/AkankshaJagdish/the-ghost-in-the-machine

Paste the sections below into Devpost. Everything stated here is backed by [TEST_RESULTS.md](TEST_RESULTS.md) and [../KIROWEEN_SUBMISSION.md](../KIROWEEN_SUBMISSION.md).

## Inspiration
Rooms are full of things that watch us: the sofa in the corner, the TV that is never quite off. We wanted a costume for software that makes an ordinary photo feel haunted, with a polished, accessible interface over a pipeline that actually reads the photo.

## What it does
Upload a photo of a room. A YOLO11n detector (ONNX Runtime on CPU) finds sofas, chairs, TVs, beds and tables. A Haunting Engine places ghostly effects on those objects, a narrative agent writes a short ghost story that names them, and the browser renders an interactive 3D scene with Three.js. You can orbit, click an object to read its story beat, toggle sound, use the keyboard, and turn on reduced motion. Without WebGL a text version of the scene still works.

Limits we state up front: YOLO only produces five labels (sofa, chair, tv, bed, table). It never labels windows, doors, mirrors, lamps, paintings or bookshelves. A photo with none of the five gets a default haunted room, flagged as a fallback. Without an LLM key the story comes from a template, and the API reports it in `story.provider` and `story.fallback`.

## How we built it with Kiro
We used Kiro's project layout for the build: three specs (vision, narrative, orchestration), three steering files, three hooks (auto lint, pre-commit tests, secret scan), a local MCP server for the asset library, a custom Power (`haunting-assets`), and a Crew workflow file for the five-stage pipeline (Vision, Haunting Engine, Narrative, Scene, QA). Hypothesis property tests check placement rules and bounding boxes.

What actually ran: an AI coding agent wrote these artifacts in a sandbox. The Python orchestrator that implements the Crew workflow runs and is tested. The MCP server answers `initialize` and `tools/list` over stdio. The hooks' commands pass when run by hand. We did **not** run the hooks, Power, spec flow or Crew inside Kiro IDE, CLI or Web in this build, and we say so in the repo. The owner checklist for doing it is in KIROWEEN_SUBMISSION.md.

Stack: FastAPI, SQLAlchemy and Alembic on PostgreSQL 16, Next.js 15 with Three.js, Ultralytics YOLO11n exported to ONNX and run with ONNX Runtime on CPU (the torch image is the fallback), Podman and compose for containers, a free-plan Render Blueprint for hosting.

## Challenges
- Memory and cost. The torch YOLO backend peaked at about 502 MB RSS, which needs a paid Render plan, and Render private services are not free. We exported YOLO11n to ONNX and measured about 286 MB peak RSS for the whole backend, so the backend fits a free web service (public URL, API guarded by a shared secret). The free tier sleeps when idle and the free database expires after 30 days; that is documented, and not yet tested on Render.
- Honest detection. COCO has no window or mirror class, so we map five classes and flag the default room instead of inventing objects. The old heuristic stand-in is labelled `heuristic` and is never presented as detection.
- Safe proxying. The frontend proxy caps request bodies, adds a shared secret token, and passes one client address, so the backend rate limit cannot be steered by a caller header.
- A restricted sandbox. Containers ran under rootless Podman with workarounds recorded in the repo.

## Accomplishments
- Real YOLO inference on real room photos, different results per photo, also inside the ONNX production container (no network needed at runtime). ONNX and torch agree on the room photos (box IoU 0.85 to 0.99 on matched objects; one low-confidence chair at 0.264 was missed by ONNX).
- Tests: backend and script suites, 41 frontend tests, Hypothesis properties, and a Playwright run of 10 of 10 browser tests on Chrome with software WebGL (the last rerun could not launch Chrome in the sandbox).
- PostgreSQL migration, read/write check and the compose stack verified under Podman.
- A secret scanner and a Render Blueprint checker in CI-style scripts.

## What we learned
- Say what the model cannot do, in the UI and in the docs. It made the fallback behaviour easier to design.
- Measure memory in the real image before choosing a hosting plan.
- Keep a clear line between "the file exists" and "it ran in its target environment". Our Kiro evidence table keeps that line.

## What's next
- Deploy the Blueprint to Render and fill in <LIVE_URL>, then run `scripts/verify_live.sh`.
- Run the specs, hooks, Power and Crew inside Kiro IDE and record screenshots.
- Try a live LLM narrative (`story.provider` should become `llm`).
- Broader detection (for example an open-vocabulary model) so windows and lamps can be found.
- Decide on repository licensing: repo files are MIT, but the backend image bundles AGPL-3.0 licensed model weights (as ONNX; the torch fallback image also bundles Ultralytics code), so treat the deployed backend as AGPL-3.0 material. That decision belongs to the owner.

## Built with
Python, FastAPI, SQLAlchemy, Alembic, PostgreSQL, Ultralytics YOLO11n, ONNX Runtime, PyTorch (CPU, fallback image), Next.js, React, TypeScript, Three.js, Playwright, Vitest, Hypothesis, Podman, Render, Kiro.
