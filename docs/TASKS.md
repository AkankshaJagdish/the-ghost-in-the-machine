# Development Task List

Status key: [x] done and tested, [ ] not done.

- [x] FEAT-001 Repository scaffold, Kiro specs, steering, hooks, MCP, Power, crew docs, secret scanner (scanner and MCP handler unit tested)
- [x] FEAT-002 Backend: models, validation, Vision (heuristic), Haunting Engine (Hypothesis tests), Narrative (template + mocked LLM), Scene, QA, orchestrator, DB, API. 54 backend tests pass. SamDetector and live LLM calls are implemented but untested.
- [x] FEAT-003 Backend: Scene, QA, orchestrator, DB, API (delivered within FEAT-002)
- [x] FEAT-004a Frontend app (Next.js strict TS): landing, upload validation, before/after, Three.js scene code, text fallback scene, sound toggle, reduced-motion CSS, server-side API proxy. Verified by lint, tsc, 16 vitest tests, next build, and a curl smoke test through the proxy. NOT verified: real browser/WebGL rendering, touch gestures, real audio output, visual contrast audit.
- [ ] FEAT-004b Docs: README "How Kiro Was Used", KIROWEEN_SUBMISSION.md, TEST_RESULTS.md, Docker build of frontend

Per-spec tasks: `.kiro/specs/*/tasks.md`.
