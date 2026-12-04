# Items Needing Your Intervention

| Item | What to do |
|---|---|
| LLM API key | Set `LLM_API_KEY`, and `LLM_MODEL` / `LLM_BASE_URL` for any OpenAI-compatible provider. Without it the template narrative is used. **Live calls are untested: no LLM credential was present in the verification environment (checked names `LLM_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`; none set).** |
| PostgreSQL | Compose `db` or a managed Postgres (Render `ghost-db` in `render.yaml`). The Alembic migration was verified on PostgreSQL 16; nothing to do unless you host your own database. |
| Real detector weights | `pip install -r backend/requirements-vision.txt`, download `yolo11n.pt` from the [Ultralytics assets release](https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt) (AGPL-3.0 licensed, check terms before a commercial deploy), set `YOLO_MODEL_PATH=/path/yolo11n.pt` and optionally `DETECTOR=yolo`. Verified on CPU, see TEST_RESULTS. Without it the seeded heuristic stand-in is used and the API reports `detector: "heuristic"`. |
| SAM (optional) | `SamDetector` expects the `mobile_sam` package and `SAM_MODEL_PATH`. MobileSAM weights loaded and segmented on CPU via Ultralytics, but the `SamDetector` class itself was not run, and SAM is class-agnostic so its labels come from box geometry, not recognition. |
| Hosting | Not deployed: no hosting credential was set (checked names `RENDER_API_KEY`, `FLY_API_TOKEN`, `FLY_ACCESS_TOKEN`, `RAILWAY_TOKEN`, `VERCEL_TOKEN`, `HEROKU_API_KEY`, `NETLIFY_AUTH_TOKEN`). You need a Render account connected to the GitHub repo, then follow [DEPLOYMENT.md](DEPLOYMENT.md#shortest-sequence-needs-a-render-account-you-supply-every-value). Values you enter: optionally `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL` (backend, prompted because they are `sync: false`). The backend address (`BACKEND_HOSTPORT`), `PROXY_SHARED_SECRET` and the database credentials are wired by the Blueprint. The backend plan `1c-2g` is paid; check the dashboard for current prices. |
| Browser check | Playwright passed 10/10 on Chrome 151 (SwiftShader) in FEAT-003. Still open: audible sound, pinch zoom on a phone, real GPU, Firefox and Safari, colour contrast. |
| Kiro verification | Open the repo in Kiro IDE and confirm the specs, steering, the three hooks fire, the MCP server in `.kiro/settings/mcp.json` connects, and the `haunting-assets` Power installs. Run the Crew workflow if Kiro Crew is available. None of this could run in the build sandbox (no Kiro IDE, CLI, Web or Crew there). See the audit in [KIROWEEN_SUBMISSION.md](../KIROWEEN_SUBMISSION.md). |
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

Check that `story.provider` is `llm` and `story.fallback` is `false` (`EXPECT_LLM=1 scripts/verify_live.sh <frontend-url>` does this against a deployment), and that the story names the detected labels. The provider must return JSON only: `{"story": ..., "beats": {"<object_id>": "..."}}`. Failures or stories outside 150 to 250 words or missing a label fall back to the template narrative.

The key is read only by the backend (`backend/app/agents/narrative.py`), sent only as the `Authorization` header to `{LLM_BASE_URL}/chat/completions`, and never logged or returned. A production build of the frontend with `LLM_*` set contains none of those names or values (checked by grepping `.next`).
