# Vision Spec: Requirements

Detects room objects and approximate positions from an uploaded photo.

## User story
As a user, I upload a photo of my room so the haunting can reference the furniture that is really there.

## Requirements (EARS)
1. WHEN a user uploads a file, THE Upload Validator SHALL accept only JPEG, PNG, or WebP, verified by magic bytes and by decoding, up to `MAX_UPLOAD_MB`.
2. IF the file fails validation, THEN THE API SHALL return HTTP 400 or 413 with a safe message and no stack trace.
3. WHEN a valid image is received, THE Vision Agent SHALL return a list of objects with `label`, `confidence` (0..1), and a normalized `bbox` (x, y, w, h in 0..1).
4. THE Vision Agent SHALL restrict labels to the supported set: sofa, window, mirror, lamp, painting, bed, table, chair, door, bookshelf, tv.
5. WHERE a SAM weights path is configured, THE Vision Agent SHALL use the lightweight SAM variant to refine regions.
6. WHERE no weights are configured, THE Vision Agent SHALL use a deterministic heuristic detector.
7. IF detection raises an error or returns no objects, THEN THE system SHALL offer the default haunted room and a generic story, flagged `fallback: true`.
8. THE Vision Agent SHALL derive a coarse position (left/center/right, upper/middle/lower) from each bbox for narrative use.
