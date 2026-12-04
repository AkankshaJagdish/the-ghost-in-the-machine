# Demo Outline (target 2:50, hard limit 3:00)

The timed narration is in [DEMO_SCRIPT.md](DEMO_SCRIPT.md). This file is the shorter outline.

Record against a running stack (local compose; the Render deployment at <LIVE_URL> does not exist yet). Use real room photos you have rights to. Do not show any screen with secrets or `.env` values.

| Time | Show | Say |
|---|---|---|
| 0:00 to 0:15 | Landing page | "Upload a room, get it haunted. Everything you see is generated from the photo." |
| 0:15 to 0:50 | Upload a living room photo (the production backend image uses YOLO11n via ONNX Runtime). Scene loads | "YOLO runs on CPU and finds the sofa, chair and TV. It knows five kinds of furniture. Effects are placed on those objects, not at random." Show the `objects` labels and confidences in the `/api/haunt` response in browser dev tools, or cut to `scripts/run_detector.py --detector yolo` on the same photo (it prints `detector: yolo`) |
| 0:50 to 1:20 | Drag to orbit, click the TV, read its story beat. Press the sound button | "Each object has a beat in the story. Keyboard and mouse both work." |
| 1:20 to 1:40 | Upload a different room (dining room) | "Different photo, different objects, different story." Show that labels changed. If a photo has none of the five supported objects (the kitchen fixture), show the flagged default room instead and say so |
| 1:40 to 1:55 | Toggle reduced motion or show the mobile view | "Reduced motion stops the animation; the text scene works without WebGL." |
| 1:55 to 2:35 | Kiro workflow in the editor | Show `.kiro/specs/vision/requirements.md` next to `backend/app/agents/vision.py`; a steering file; trigger a hook by saving a file; call `list_assets` through the MCP server. Only show steps you actually performed in Kiro on camera |
| 2:35 to 2:50 | Test run summary | `make lint test build scan` passing, including the Hypothesis property tests |
| 2:50 to 3:00 | Repo and license | "Repo files are MIT. The backend image bundles AGPL YOLO, so it ships under AGPL. Specs, steering, hooks, Power and MCP config are in `.kiro/`." |

## Honesty rules for the recording
- If no LLM key is set, the story comes from the template. Say so, or set a key first.
- Without YOLO weights the detector is a placeholder that ignores image content. Do not present that mode as detection. YOLO never labels windows, doors, mirrors, lamps, paintings or bookshelves.
- Do not describe the Python orchestrator as Kiro Crew. If Crew was not run, say the workflow is defined for Crew and implemented in Python.
- Do not show a public URL until the deployment exists. Use <LIVE_URL> as a placeholder only.
