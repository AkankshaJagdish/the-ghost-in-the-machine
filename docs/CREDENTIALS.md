# Items Needing Your Intervention

| Item | What to do |
|---|---|
| LLM API key | Set `LLM_API_KEY`, and `LLM_MODEL` / `LLM_BASE_URL` for any OpenAI-compatible provider. Without it the template narrative is used. Live calls are untested. |
| PostgreSQL | Provide a `DATABASE_URL` (or use compose `db`). Run and verify the Alembic migration on Postgres. |
| SAM weights | Install torch and mobile_sam, download a MobileSAM checkpoint, set `SAM_MODEL_PATH`. Untested; without it the heuristic stand-in is used. |
| Hosting | Choose a host for the frontend and backend containers and a managed Postgres. Verify `docker compose up --build`. |
| Browser check | Open the app in a real browser to verify WebGL scene, touch, audio and contrast. |
| Kiro IDE verification | Open the repo in Kiro and confirm the specs, steering, the three hooks, the MCP server in `.kiro/settings/mcp.json`, and the `haunting-assets` Power load and work. Then run the crew workflow if Kiro Crew is available. |
| Pull request | Push the branch and open the PR (not done by this agent). |
