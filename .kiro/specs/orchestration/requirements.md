# Orchestration Spec: Requirements

## User story
As a user, one upload runs the full pipeline and returns an explorable haunted scene.

## Requirements (EARS)
1. WHEN a validated image is submitted, THE Orchestrator SHALL run Vision, Haunting Engine, Narrative, Scene Composition, and QA in that order, per the Kiro Crew workflow.
2. THE Haunting Engine SHALL place only assets whose `compatible_labels` include the target object, and SHALL NOT place overlapping assets on one object.
3. THE Scene Composition Agent SHALL output scene JSON (room, objects, assets, beats, lighting) consumable by the Three.js frontend.
4. THE QA Agent SHALL verify that every placed asset targets a detected object, every beat references a placed asset, and the narrative mentions each placed object.
5. IF QA finds issues, THEN THE Orchestrator SHALL attempt one automatic repair (drop orphan assets, regenerate beats), then fall back to the default room.
6. THE Orchestrator SHALL persist each run (status, scene, narrative, QA report) in PostgreSQL.
7. WHEN any stage throws, THE Orchestrator SHALL record the error and return a fallback result rather than an HTTP 500.
8. THE Haunting Engine SHALL be covered by property-based tests (Hypothesis).
