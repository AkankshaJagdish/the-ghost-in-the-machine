"""Strict startup, readiness detector field and warm-up."""

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.agents import vision
from app.agents.vision import DetectorUnavailableError, build_detector, describe_detector, warm_up
from app.config import Settings
from app.main import create_app


def _settings(**kw):
    return Settings(database_url="sqlite://", **kw)


def test_strict_yolo_missing_weights_raises(tmp_path):
    with pytest.raises(DetectorUnavailableError):
        build_detector("", "yolo", str(tmp_path / "missing.pt"), strict=True)


def test_strict_sam_unavailable_raises():
    with pytest.raises(DetectorUnavailableError):
        build_detector("/nope.pt", "sam", strict=True)


def test_strict_does_not_affect_heuristic_or_auto(tmp_path):
    assert build_detector("", "heuristic", strict=True).name == "heuristic"
    assert build_detector("", "auto", strict=True).name == "heuristic"


def test_non_strict_missing_weights_warns_and_uses_heuristic(tmp_path, caplog):
    with caplog.at_level("WARNING"):
        det = build_detector("", "yolo", str(tmp_path / "missing.pt"))
    assert det.name == "heuristic" and "unavailable" in caplog.text


def test_create_app_strict_missing_weights_exits_startup(tmp_path):
    cfg = _settings(detector="yolo", yolo_model_path=str(tmp_path / "missing.pt"), detector_strict=True)
    with pytest.raises(DetectorUnavailableError):
        create_app(cfg)


def test_create_app_non_strict_falls_back_and_ready_shows_it(tmp_path):
    cfg = _settings(detector="yolo", yolo_model_path=str(tmp_path / "missing.pt"))
    with TestClient(create_app(cfg)) as c:
        body = c.get("/api/ready").json()
    assert body["detector"] == "heuristic" and body["detector_loaded"] is False and body["strict"] is False


def test_settings_detector_strict_from_env(monkeypatch):
    monkeypatch.setenv("DETECTOR_STRICT", "true")
    assert Settings.from_env().detector_strict is True
    monkeypatch.delenv("DETECTOR_STRICT")
    assert Settings.from_env().detector_strict is False


class _FakeYolo:
    name = "yolo"

    def __init__(self, fail=False):
        self.calls = 0
        self.fail = fail
        self.weights_path = ""

    def detect(self, image: Image.Image):
        self.calls += 1
        if self.fail:
            raise RuntimeError("boom")
        return []


def test_warm_up_runs_one_inference():
    det = _FakeYolo()
    assert warm_up(det) is True and det.calls == 1


def test_warm_up_failure_strict_raises_non_strict_returns_false():
    with pytest.raises(DetectorUnavailableError):
        warm_up(_FakeYolo(fail=True), strict=True)
    assert warm_up(_FakeYolo(fail=True)) is False


def test_create_app_warms_up_built_real_detector(monkeypatch):
    fake = _FakeYolo()
    monkeypatch.setattr("app.main.build_detector", lambda *a, **k: fake)
    cfg = _settings(detector="yolo", detector_strict=True)
    with TestClient(create_app(cfg)) as c:
        body = c.get("/api/ready").json()
    assert fake.calls == 1
    assert body == {"status": "ready", "detector": "yolo", "detector_loaded": True, "strict": True}


def test_create_app_strict_warmup_failure_exits_startup(monkeypatch):
    monkeypatch.setattr("app.main.build_detector", lambda *a, **k: _FakeYolo(fail=True))
    with pytest.raises(DetectorUnavailableError):
        create_app(_settings(detector="yolo", detector_strict=True))


def test_describe_detector_names_weights(tmp_path):
    w = tmp_path / "w.pt"
    w.write_bytes(b"abc")
    det = _FakeYolo()
    det.weights_path = str(w)
    line = describe_detector(det)
    assert "yolo" in line and "bytes=3" in line and "sha256=ba7816bf8f01" in line
    assert describe_detector(vision.HeuristicDetector()) == "detector loaded: heuristic"
