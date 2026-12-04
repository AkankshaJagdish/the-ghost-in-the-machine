import json

import httpx
import pytest
from PIL import Image

from app.agents.narrative import (
    LLMProvider,
    TemplateProvider,
    check_narrative,
    run_narrative,
    word_count,
)
from app.agents.qa import run_qa
from app.agents.scene import compose_scene, minimal_scene
from app.agents.vision import DEFAULT_ROOM, HeuristicDetector, build_detector, run_vision
from app.config import Settings
from app.crew.orchestrator import run_crew
from app.haunting.assets import default_library, load_templates
from app.haunting.engine import place_assets
from app.schemas import SUPPORTED_LABELS, BBox, DetectedObject, Narrative
from conftest import make_image

LIB = list(default_library())


def img(color=(10, 20, 30)):
    return Image.new("RGB", (200, 150), color)


def obj(i, label, x=0.1, y=0.1, w=0.2, h=0.2, pos="left"):
    return DetectedObject(id=i, label=label, confidence=0.9, bbox=BBox(x=x, y=y, w=w, h=h), position=pos)


# Vision
def test_heuristic_is_deterministic_valid_and_supported():
    a = HeuristicDetector().detect(img())
    assert a == HeuristicDetector().detect(img())
    assert 3 <= len(a) <= 6
    for o in a:
        assert o.label in SUPPORTED_LABELS
        assert 0 <= o.bbox.x and o.bbox.x + o.bbox.w <= 1 + 1e-9


def test_heuristic_varies_with_image():
    assert HeuristicDetector().detect(img((1, 1, 1))) != HeuristicDetector().detect(img((250, 90, 3)))


class Boom:
    name = "boom"

    def detect(self, image):
        raise RuntimeError("model exploded")


class Empty:
    name = "empty"

    def detect(self, image):
        return []


def test_vision_failure_returns_default_room():
    r = run_vision(img(), Boom())
    assert r.fallback and r.reason == "detector_error" and r.objects == list(DEFAULT_ROOM)


def test_vision_empty_returns_default_room():
    assert run_vision(img(), Empty()).reason == "no_objects"
    assert run_vision(None, Empty()).reason == "no_image"


def test_build_detector_without_sam_falls_back_to_heuristic(tmp_path):
    assert build_detector("").name == "heuristic"
    assert build_detector(str(tmp_path / "missing.pt")).name == "heuristic"


# Narrative
@pytest.mark.parametrize("labels", [[], ["sofa"], ["tv"], list(SUPPORTED_LABELS)])
def test_template_story_length_and_coverage(labels):
    objs = [obj(f"o{i}", lab, x=(i % 5) * 0.2, y=(i // 5) * 0.3) for i, lab in enumerate(labels)]
    ps = place_assets(objs, LIB, 3)
    n = TemplateProvider().generate(objs, ps)
    assert 150 <= word_count(n.text) <= 250, word_count(n.text)
    assert check_narrative(n, objs, ps) == []
    assert {b.object_id for b in n.beats} == {p.object_id for p in ps}


def test_templates_have_no_banned_terms():
    from app.agents.narrative import BANNED

    assert not BANNED.search(json.dumps(load_templates()))


def test_banned_terms_detected():
    objs = [obj("a", "sofa")]
    ps = place_assets(objs, LIB, 0)
    bad = Narrative(text="sofa " + "word " * 180 + "blood", beats=[])
    assert "banned_term" in check_narrative(bad, objs, ps)


class FailingProvider:
    name = "failing"

    def generate(self, objects, placements):
        raise TimeoutError("llm down")


class ShortProvider:
    name = "short"

    def generate(self, objects, placements):
        return Narrative(text="Too short.", beats=[], provider="short")


def test_narrative_failure_returns_coherent_fallback():
    objs = [obj("a", "sofa"), obj("b", "window", x=0.5)]
    ps = place_assets(objs, LIB, 0)
    for prov in (FailingProvider(), ShortProvider()):
        n = run_narrative(objs, ps, prov)
        assert n.fallback and n.provider == "template"
        assert check_narrative(n, objs, ps) == []


def _llm_transport(story: str, beats: dict, key_check: list):
    def handler(req: httpx.Request) -> httpx.Response:
        key_check.append(req.headers.get("authorization"))
        content = json.dumps({"story": story, "beats": beats})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    return httpx.MockTransport(handler)


def test_llm_provider_with_mock_transport():
    objs = [obj("a", "sofa")]
    ps = place_assets(objs, LIB, 0)
    story = "The sofa sighs. " + "Quiet air settles slowly. " * 40
    seen: list = []
    cfg = Settings(llm_api_key="sk-test-not-real")
    prov = LLMProvider(cfg, httpx_transport := _llm_transport(story, {"a": "The sofa sinks."}, seen))
    assert httpx_transport is not None
    n = run_narrative(objs, ps, prov)
    assert not n.fallback and n.provider == "llm"
    assert seen == ["Bearer sk-test-not-real"]
    assert "sk-test" not in n.model_dump_json()


def test_llm_provider_bad_json_falls_back():
    objs = [obj("a", "sofa")]
    ps = place_assets(objs, LIB, 0)
    t = httpx.MockTransport(lambda r: httpx.Response(200, json={"choices": [{"message": {"content": "not json"}}]}))
    n = run_narrative(objs, ps, LLMProvider(Settings(llm_api_key="k"), t))
    assert n.fallback


def _llm_failure_case(transport, caplog):
    objs = [obj("a", "sofa")]
    ps = place_assets(objs, LIB, 0)
    with caplog.at_level("DEBUG"):
        n = run_narrative(objs, ps, LLMProvider(Settings(llm_api_key="sk-canary-123"), transport))
    assert n.fallback and n.provider == "template"
    assert check_narrative(n, objs, ps) == []
    assert "sk-canary-123" not in caplog.text
    assert "sk-canary-123" not in n.model_dump_json()


def test_llm_http_500_falls_back(caplog):
    _llm_failure_case(httpx.MockTransport(lambda r: httpx.Response(500, text="boom")), caplog)


def test_llm_timeout_falls_back(caplog):
    def handler(req):
        raise httpx.ReadTimeout("slow", request=req)

    _llm_failure_case(httpx.MockTransport(handler), caplog)


def test_llm_malformed_envelope_falls_back(caplog):
    _llm_failure_case(httpx.MockTransport(lambda r: httpx.Response(200, json={"unexpected": 1})), caplog)


def test_llm_posts_chat_completions_under_base_url():
    seen: list = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append((req.method, str(req.url), json.loads(req.content)["model"]))
        return httpx.Response(500)

    objs = [obj("a", "sofa")]
    ps = place_assets(objs, LIB, 0)
    cfg = Settings(llm_api_key="k", llm_base_url="https://llm.example/v1/", llm_model="m-1")
    run_narrative(objs, ps, LLMProvider(cfg, httpx.MockTransport(handler)))
    assert seen == [("POST", "https://llm.example/v1/chat/completions", "m-1")]


def test_llm_provider_requires_key():
    with pytest.raises(ValueError):
        LLMProvider(Settings())


# Scene and QA
def _pipeline():
    objs = list(DEFAULT_ROOM)
    ps = place_assets(objs, LIB, 5)
    n = TemplateProvider().generate(objs, ps)
    return objs, ps, n, compose_scene(objs, ps, n)


def test_scene_contains_everything():
    objs, ps, n, scene = _pipeline()
    assert {o.id for o in scene.objects} == {o.id for o in objs}
    assert len(scene.assets) == len(ps)
    assert {i.target_id for i in scene.interactions} == {b.object_id for b in n.beats}


def test_qa_passes_consistent_run():
    objs, ps, n, scene = _pipeline()
    r = run_qa(objs, ps, n, scene, LIB)
    assert r.passed and r.checks_run > 5


def test_qa_catches_inconsistencies():
    objs, ps, n, scene = _pipeline()
    bad = ps[0].model_copy(update={"asset_id": "lamp-flicker", "object_id": objs[0].id})  # lamp on a sofa
    r = run_qa(objs, [bad], n, scene, LIB)
    codes = {i.code for i in r.issues}
    assert not r.passed and "placement_incompatible" in codes
    r2 = run_qa(objs, ps, n.model_copy(update={"text": "short"}), scene, LIB)
    assert "narrative_word_count" in {i.code for i in r2.issues}
    r3 = run_qa(objs, ps, n, minimal_scene(n), LIB)
    assert "scene_missing_object" in {i.code for i in r3.issues}
    ghost = ps[0].model_copy(update={"object_id": "nope"})
    assert "placement_missing_object" in {i.code for i in run_qa(objs, [ghost], n, scene, LIB).issues}


# Orchestrator
def test_crew_happy_path():
    r = run_crew(Image.open(__import__("io").BytesIO(make_image())), "ab" * 32)
    assert r.qa.passed and not r.fallbacks.vision and r.placements


def test_crew_survives_all_failures(monkeypatch):
    import app.crew.orchestrator as orch

    def boom(*a, **k):
        raise RuntimeError("x")

    monkeypatch.setattr(orch, "compose_scene", boom)
    r = run_crew(img(), "cd" * 32, Boom(), FailingProvider())
    assert r.fallbacks.vision and r.fallbacks.narrative and r.fallbacks.scene
    assert r.story.text


def test_crew_qa_failure_reported(monkeypatch):
    import app.crew.orchestrator as orch

    monkeypatch.setattr(orch, "run_qa", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
    r = run_crew(None)
    assert not r.qa.passed and r.qa.issues[0].code == "qa_unavailable"


def test_crew_repairs_bad_llm_story():
    class Gory:
        name = "gory"

        def generate(self, objects, placements):
            return Narrative(text="", beats=[], provider="llm")

    r = run_crew(None, None, None, Gory())
    assert r.story.fallback and r.qa.passed


def test_library_copy_matches_power():
    from pathlib import Path

    from app.config import DATA_DIR

    power = Path(__file__).resolve().parents[2] / ".kiro/powers/haunting-assets"
    if not power.exists():
        pytest.skip("Power directory not present")
    assert json.loads((DATA_DIR / "library.json").read_text()) == json.loads(
        (power / "assets/library.json").read_text()
    )
    assert json.loads((DATA_DIR / "narrative.json").read_text()) == json.loads(
        (power / "templates/narrative.json").read_text()
    )


def test_build_detector_yolo_missing_weights_falls_back(tmp_path):
    assert build_detector("", "yolo", str(tmp_path / "missing.pt")).name == "heuristic"
    assert build_detector("", "heuristic").name == "heuristic"


def test_yolo_live_two_images_differ():
    """LIVE, opt-in: needs ultralytics, YOLO_MODEL_PATH and two images in VISION_TEST_IMAGES (comma separated)."""
    import os

    pytest.importorskip("ultralytics")
    weights = os.environ.get("YOLO_MODEL_PATH", "")
    paths = [p for p in os.environ.get("VISION_TEST_IMAGES", "").split(",") if p]
    if not weights or len(paths) < 2:
        pytest.skip("set YOLO_MODEL_PATH and VISION_TEST_IMAGES=a.jpg,b.jpg to run")
    from PIL import Image

    det = build_detector("", "yolo", weights)
    assert det.name == "yolo"
    results = []
    for p in paths:
        with Image.open(p) as im:
            r = run_vision(im.convert("RGB"), det)
        assert r.detector == "yolo" and not r.fallback
        results.append(sorted((o.label, o.bbox.x, o.bbox.y) for o in r.objects))
    assert results[0] != results[1]


def test_build_detector_unknown_kind_warns_and_falls_back(caplog):
    with caplog.at_level("WARNING"):
        assert build_detector("", kind="yol0").name == "heuristic"
    assert "unknown DETECTOR" in caplog.text
