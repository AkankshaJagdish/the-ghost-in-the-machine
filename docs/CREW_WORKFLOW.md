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

## What ran
| Item | Status |
|---|---|
| Python orchestrator `backend/app/crew/orchestrator.py` follows this workflow | Ran. Covered by backend tests, fallback and QA repair paths included |
| `.kiro/crew/workflow.yaml` | Exists and parses as YAML. Never loaded by Kiro |
| Kiro Crew executing the workflow | NOT executed. No Kiro IDE, CLI or Web session took place in this build |

Do not describe the Python orchestrator as Kiro Crew. The workflow is defined in Crew format and implemented in Python.

## Owner checklist (Kiro IDE)
1. Open the repo and confirm `.kiro/crew/workflow.yaml` is recognised.
2. Run the workflow if Kiro Crew is available and capture the output of each stage.
3. Record any difference from the Python orchestrator, and update this page with what happened.
