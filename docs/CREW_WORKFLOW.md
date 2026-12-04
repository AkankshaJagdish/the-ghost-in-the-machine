# Kiro Crew Workflow

The pipeline is defined in `.kiro/crew/workflow.yaml` and run at request time by `backend/app/crew/orchestrator.py`. Each stage is a separate agent governed by `.kiro/steering/agent-behavior.md` and its spec.

| Stage | Agent | Input | Output | On failure |
|---|---|---|---|---|
| 1 | Vision Agent | validated image | detected objects | default room |
| 2 | Haunting Engine | detected objects | placements | default room |
| 3 | Narrative Agent | objects, placements | story and beats | template narrative |
| 4 | Scene Composition Agent | all above | scene JSON | default room |
| 5 | QA Agent | all above | QA report | repair once, then default room |

QA checks: every placement targets a detected object, every beat references a placement, the story mentions each placed object. One automatic repair is attempted before falling back.

Status: the Python orchestrator implements this workflow and is covered by backend tests, fallback paths included. It has not been run by a Kiro IDE Crew feature.
