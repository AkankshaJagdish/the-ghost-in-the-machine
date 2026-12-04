# Narrative Spec: Requirements

## User story
As a user, I read an eerie, personalized story that mentions the objects in my room.

## Requirements (EARS)
1. WHEN given detected objects and placed assets, THE Narrative Agent SHALL produce a story of 180 to 220 words.
2. THE story SHALL mention every object that has a placed ghost asset, by its label.
3. THE story SHALL be eerie and SHALL NOT contain gore, graphic violence, or self-harm content.
4. THE Narrative Agent SHALL emit one story beat per placed asset, each referencing an `object_id`, so clicks map to beats.
5. WHERE `LLM_API_KEY` is set, THE agent SHALL call the LLM server-side only; the key SHALL never be sent to the client or logged.
6. IF the LLM call fails, times out, or returns content that fails the content or length check, THEN THE agent SHALL return a template-based fallback narrative that satisfies requirements 1 to 4.
7. IF no objects are available, THEN THE agent SHALL return the generic story.
