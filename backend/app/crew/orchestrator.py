"""Kiro Crew runtime. Stage order and fallbacks mirror .kiro/crew/workflow.yaml.

vision -> haunting -> narrative -> scene -> qa. Each stage is isolated: a failure degrades to a
fallback and is reported in `fallbacks`; the pipeline itself never raises.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from PIL import Image

from app.agents.narrative import NarrativeProvider, TemplateProvider, run_narrative
from app.agents.qa import run_qa
from app.agents.scene import compose_scene, minimal_scene
from app.agents.vision import DEFAULT_ROOM, Detector, HeuristicDetector, run_vision
from app.haunting.assets import default_library
from app.haunting.engine import place_assets
from app.schemas import (
    Asset,
    DetectedObject,
    Fallbacks,
    Narrative,
    Placement,
    QAIssue,
    QAReport,
    SceneConfig,
)

log = logging.getLogger(__name__)


@dataclass
class CrewResult:
    objects: list[DetectedObject]
    placements: list[Placement]
    story: Narrative
    scene: SceneConfig
    qa: QAReport
    fallbacks: Fallbacks


def seed_from_hash(sha256: str | None) -> int:
    return int(sha256[:8], 16) if sha256 else 0


def run_crew(
    image: Image.Image | None,
    sha256: str | None = None,
    detector: Detector | None = None,
    provider: NarrativeProvider | None = None,
    library: list[Asset] | None = None,
) -> CrewResult:
    fb = Fallbacks()
    lib = library if library is not None else list(default_library())
    seed = seed_from_hash(sha256)

    vision = run_vision(image, detector or HeuristicDetector())
    objects = vision.objects
    fb.vision = vision.fallback

    try:
        placements = place_assets(objects, lib, seed)
    except Exception:
        log.exception("haunting engine failed")
        fb.haunting = True
        objects = list(DEFAULT_ROOM)
        fb.vision = True
        try:
            placements = place_assets(objects, lib, seed)
        except Exception:
            placements = []

    story = run_narrative(objects, placements, provider)
    fb.narrative = story.fallback

    try:
        scene = compose_scene(objects, placements, story)
    except Exception:
        log.exception("scene composition failed")
        scene = minimal_scene(story)
        fb.scene = True

    qa = _qa(objects, placements, story, scene, lib)
    if not qa.passed and story.provider != "template":
        # One repair attempt: regenerate the story from templates and recompose.
        story = run_narrative(objects, placements, TemplateProvider())
        fb.narrative = True
        try:
            scene = compose_scene(objects, placements, story)
            fb.scene = False
        except Exception:
            scene = minimal_scene(story)
            fb.scene = True
        qa = _qa(objects, placements, story, scene, lib)
    return CrewResult(objects, placements, story, scene, qa, fb)


def _qa(
    objects: list[DetectedObject],
    placements: list[Placement],
    story: Narrative,
    scene: SceneConfig,
    lib: list[Asset],
) -> QAReport:
    try:
        return run_qa(objects, placements, story, scene, lib)
    except Exception:
        log.exception("qa agent failed")
        return QAReport(passed=False, issues=[QAIssue(code="qa_unavailable", message="QA could not run")], checks_run=0)
