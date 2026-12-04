# Items Needing Your Intervention

| Item | What to do |
|---|---|
| LLM API key | Set `LLM_API_KEY`, and `LLM_MODEL` / `LLM_BASE_URL` for any OpenAI-compatible provider. Without it the template narrative is used. **Live calls are untested: no LLM credential was present in the verification environment (checked names `LLM_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`; none set).** |
| PostgreSQL | Provide a `DATABASE_URL` (or use compose `db`). Run and verify the Alembic migration on Postgres. |
| Real detector weights | `pip install -r backend/requirements-vision.txt`, download `yolo11n.pt` from the [Ultralytics assets release](https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt) (AGPL-3.0 licensed, check terms before a commercial deploy), set `YOLO_MODEL_PATH=/path/yolo11n.pt` and optionally `DETECTOR=yolo`. Verified on CPU, see TEST_RESULTS. Without it the seeded heuristic stand-in is used and the API reports `detector: "heuristic"`. |
| SAM (optional) | `SamDetector` expects the `mobile_sam` package and `SAM_MODEL_PATH`. MobileSAM weights loaded and segmented on CPU via Ultralytics, but the `SamDetector` class itself was not run, and SAM is class-agnostic so its labels come from box geometry, not recognition. |
| Hosting | Choose a host for the frontend and backend containers and a managed Postgres. Verify `docker compose up --build`. |
| Browser check | Open the app in a real browser to verify WebGL scene, touch, audio and contrast. |
| Kiro IDE verification | Open the repo in Kiro and confirm the specs, steering, the three hooks, the MCP server in `.kiro/settings/mcp.json`, and the `haunting-assets` Power load and work. Then run the crew workflow if Kiro Crew is available. |
| Pull request | Push the branch and open the PR (not done by this agent). |

## Enabling the live LLM narrative

The narrative agent reads only these server-side variables. It speaks the OpenAI-compatible `/chat/completions` protocol and does not read `OPENAI_API_KEY` or other provider names.

| Variable | Required | Example |
|---|---|---|
| `LLM_API_KEY` | yes | your provider key |
| `LLM_BASE_URL` | no, default `https://api.openai.com/v1` | `https://api.groq.com/openai/v1`, `https://openrouter.ai/api/v1` |
| `LLM_MODEL` | no, default `gpt-4o-mini` | a model name your provider serves |

Example (shell, key from your secret store, never committed):

```
export LLM_API_KEY=...            # set from your secret manager
export LLM_MODEL=gpt-4o-mini
export YOLO_MODEL_PATH=/path/yolo11n.pt
make run-backend   # or uvicorn app.main:app
curl -F file=@room.jpg http://localhost:8000/api/haunt
```

Check that `narrative.provider` is `llm` and `narrative.fallback` is `false`, and that the story names the detected labels. The provider must return JSON only: `{"story": ..., "beats": {"<object_id>": "..."}}`. Failures or stories outside 150 to 250 words or missing a label fall back to the template narrative.
