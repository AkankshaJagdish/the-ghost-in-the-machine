# Narrative Spec: Design

- Module: `backend/app/agents/narrative.py`.
- `NarrativeProvider` interface: `LLMProvider` (env-key) and `TemplateProvider` (deterministic, uses templates from the haunting-assets Power).
- Output: `Narrative { text, beats: [{object_id, text}], fallback }`.
- Post-check: word count range, banned-term filter (gore list), coverage of placed labels. Failing output triggers the template provider.
- Prompt includes only labels and positions, never raw image data.
- Testing: provider mocked to fail; assert fallback is valid. Property test on template output length and coverage.
