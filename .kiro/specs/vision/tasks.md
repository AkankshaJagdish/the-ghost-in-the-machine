# Vision Spec: Tasks

- [x] Pydantic models for DetectedObject and BBox
- [x] Upload validator (type, size, decode, strip metadata)
- [x] HeuristicDetector (deterministic)
- [ ] SamDetector adapter behind optional dependency (implemented, untested: no torch, weights, or GPU here)
- [x] Default room fallback
- [ ] Position derivation from bbox
- [x] Unit and property tests (bbox validity property test added)
