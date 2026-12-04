# Vision Spec: Design

- Module: `backend/app/agents/vision.py`, validation in `backend/app/validation.py`.
- Interface `Detector.detect(image) -> list[DetectedObject]` with two implementations: `SamDetector` (optional, loaded only if `SAM_MODEL_PATH` is set) and `HeuristicDetector` (deterministic, seeded from image hash).
- `DetectedObject` is a Pydantic model: `id`, `label`, `confidence`, `bbox`, `position`.
- Validation pipeline: size check, magic-byte sniff, Pillow decode and verify, dimension cap, re-encode to strip metadata.
- Failure path: any exception or empty result yields `DEFAULT_ROOM` (fixed object list) and `fallback=True`.
- Testing: unit tests for validation edge cases; property tests that bboxes stay in [0,1] and labels are in the supported set.
