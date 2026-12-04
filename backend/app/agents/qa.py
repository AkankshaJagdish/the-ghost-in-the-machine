"""QA agent: consistency checks across detected objects, placed assets, narrative, and scene."""

from __future__ import annotations

from collections.abc import Sequence

from app.agents.narrative import check_narrative
from app.schemas import Asset, DetectedObject, Narrative, Placement, QAIssue, QAReport, SceneConfig


def run_qa(
    objects: Sequence[DetectedObject],
    placements: Sequence[Placement],
    narrative: Narrative,
    scene: SceneConfig,
    library: Sequence[Asset],
) -> QAReport:
    issues: list[QAIssue] = []
    checks = 0

    def check(ok: bool, code: str, message: str) -> None:
        nonlocal checks
        checks += 1
        if not ok:
            issues.append(QAIssue(code=code, message=message))

    objs = {o.id: o for o in objects}
    assets = {a.id: a for a in library}
    for p in placements:
        o = objs.get(p.object_id)
        check(o is not None, "placement_missing_object", f"{p.asset_id} anchors unknown object {p.object_id}")
        check(p.asset_id in assets, "placement_unknown_asset", f"unknown asset {p.asset_id}")
        if o is not None and p.asset_id in assets:
            check(
                o.label in assets[p.asset_id].compatible_labels,
                "placement_incompatible",
                f"{p.asset_id} is not compatible with {o.label}",
            )
    for b in narrative.beats:
        check(b.object_id in objs, "beat_unknown_object", f"beat references unknown object {b.object_id}")
    for problem in check_narrative(narrative, objects, placements):
        # The generic fallback story has no anchors, so label coverage only applies with placements.
        check(False, "narrative_" + problem.split(":")[0], f"narrative check failed: {problem}")
    checks += 1  # narrative checks executed as one group
    scene_obj_ids = {o.id for o in scene.objects}
    scene_asset_ids = {(a.asset_id, a.object_id) for a in scene.assets}
    for o in objects:
        check(o.id in scene_obj_ids, "scene_missing_object", f"scene lacks object {o.id}")
    for p in placements:
        check((p.asset_id, p.object_id) in scene_asset_ids, "scene_missing_asset", f"scene lacks asset {p.asset_id}")
    beat_ids = {b.object_id for b in narrative.beats}
    for i in scene.interactions:
        check(i.target_id in beat_ids, "interaction_without_beat", f"interaction {i.target_id} has no beat")
    return QAReport(passed=not issues, issues=issues, checks_run=checks)
