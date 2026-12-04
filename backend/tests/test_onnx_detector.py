"""ONNX detector: NMS, decoding and letterbox maths without a model, strict startup, and real inference
on the committed model with the two fixture photos."""

from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.agents import vision
from app.agents.vision import (
    DetectorUnavailableError,
    OnnxYoloDetector,
    build_detector,
    nms,
    run_vision,
)
from app.config import Settings
from app.main import create_app

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models" / "yolo11n.onnx"
FIX = Path(__file__).parent / "fixtures"
ort = pytest.importorskip("onnxruntime")


def _settings(**kw):
    return Settings(database_url="sqlite://", **kw)


# --- NMS -------------------------------------------------------------------------------------------------

def test_nms_suppresses_overlap_same_class_only():
    boxes = np.array([[0, 0, 10, 10], [1, 1, 10, 10], [1, 1, 10, 10], [50, 50, 60, 60]], dtype=np.float32)
    scores = np.array([0.9, 0.8, 0.7, 0.6], dtype=np.float32)
    classes = np.array([1, 1, 2, 1])
    assert nms(boxes, scores, classes, 0.7) == [0, 2, 3]


def test_nms_empty():
    assert nms(np.zeros((0, 4)), np.zeros(0), np.zeros(0, dtype=int), 0.7) == []


# --- decode / letterbox with a stub session ----------------------------------------------------------------

class _Stub(OnnxYoloDetector):
    def __init__(self, min_conf=0.25):  # no model file
        self._min_conf = min_conf
        self._class_ids = {56: "chair", 57: "sofa"}


def _raw(anchors):
    raw = np.zeros((1, 84, 8400), dtype=np.float32)
    for i, (cx, cy, w, h, cls, conf) in enumerate(anchors):
        raw[0, 0:4, i] = (cx, cy, w, h)
        raw[0, 4 + cls, i] = conf
    return raw


def test_decode_maps_letterbox_back_to_image_pixels_and_filters():
    d = _Stub()
    # 1280x640 image -> ratio 0.5, no left pad, top pad 160. Chair box centred at (320, 320) size 100x100.
    raw = _raw([(320, 320, 100, 100, 56, 0.9), (100, 300, 50, 50, 0, 0.99), (500, 500, 40, 40, 57, 0.1)])
    out = d._decode(raw, 0.5, 0, 160, 1280, 640)
    assert len(out) == 1  # person (class 0, unsupported) and low-confidence sofa are dropped
    label, conf, x1, y1, x2, y2 = out[0]
    assert label == "chair" and conf == pytest.approx(0.9)
    assert (x1, x2) == (540.0, 740.0)
    assert y1 == pytest.approx((270 - 160) / 0.5) and y2 == pytest.approx((370 - 160) / 0.5)


def test_decode_clips_to_image():
    d = _Stub()
    out = d._decode(_raw([(5, 5, 100, 100, 56, 0.9)]), 1.0, 0, 0, 640, 640)
    assert out[0][2:] == (0.0, 0.0, 55.0, 55.0)


def test_letterbox_shape_padding_and_ratio():
    d = _Stub()
    tensor, ratio, left, top = d._letterbox(Image.new("RGB", (1280, 640), (255, 0, 0)))
    assert tensor.shape == (1, 3, 640, 640) and tensor.dtype == np.float32
    assert ratio == 0.5 and left == 0 and top == 160
    assert tensor[0, 0, 0, 0] == pytest.approx(114 / 255)  # padding
    assert tensor[0, 0, 320, 320] == pytest.approx(1.0) and tensor[0, 1, 320, 320] == 0.0


# --- strict startup ---------------------------------------------------------------------------------------------

def test_strict_onnx_missing_model_raises(tmp_path):
    with pytest.raises(DetectorUnavailableError):
        build_detector("", "onnx", strict=True, onnx_model_path=str(tmp_path / "missing.onnx"))


def test_strict_onnx_corrupt_model_raises(tmp_path):
    bad = tmp_path / "bad.onnx"
    bad.write_bytes(b"not an onnx model")
    with pytest.raises(DetectorUnavailableError):
        build_detector("", "onnx", strict=True, onnx_model_path=str(bad))


def test_non_strict_onnx_missing_warns_and_uses_heuristic(tmp_path, caplog):
    with caplog.at_level("WARNING"):
        det = build_detector("", "onnx", onnx_model_path=str(tmp_path / "missing.onnx"))
    assert det.name == "heuristic" and "unavailable" in caplog.text


def test_create_app_strict_missing_onnx_exits_startup(tmp_path):
    cfg = _settings(detector="onnx", onnx_model_path=str(tmp_path / "missing.onnx"), detector_strict=True)
    with pytest.raises(DetectorUnavailableError):
        create_app(cfg)


def test_onnx_env_settings(monkeypatch):
    monkeypatch.setenv("ONNX_MODEL_PATH", "/x/y.onnx")
    monkeypatch.setenv("DETECTOR", "onnx")
    cfg = Settings.from_env()
    assert cfg.onnx_model_path == "/x/y.onnx" and cfg.detector == "onnx"


def test_runtime_does_not_import_torch_or_ultralytics():

    src = Path(vision.__file__).read_text()
    onnx_part = src[src.index("class OnnxYoloDetector") : src.index("def _label_from_geometry")]
    assert "import torch" not in onnx_part and "import ultralytics" not in onnx_part
    assert "from ultralytics" not in onnx_part and "from torch" not in onnx_part


# --- real model ---------------------------------------------------------------------------------------------------

needs_model = pytest.mark.skipif(not MODEL.is_file(), reason="models/yolo11n.onnx not present")


@pytest.fixture(scope="module")
def det():
    return OnnxYoloDetector(str(MODEL))


@needs_model
def test_real_model_depends_on_image_content(det):
    dining = run_vision(Image.open(FIX / "dining_room.jpg").convert("RGB"), det)
    kitchen = run_vision(Image.open(FIX / "kitchen.jpg").convert("RGB"), det)
    assert dining.detector == "onnx" and dining.fallback is False
    labels = {o.label for o in dining.objects}
    assert labels <= {"sofa", "chair", "tv", "bed", "table"} and {"table", "chair"} <= labels
    for o in dining.objects:
        assert 0 <= o.bbox.x and o.bbox.x + o.bbox.w <= 1.0
        assert 0 <= o.bbox.y and o.bbox.y + o.bbox.h <= 1.0
    # No supported COCO class in the kitchen photo: flagged default room, never a seeded guess.
    assert kitchen.fallback is True and kitchen.detector == "default" and kitchen.reason == "no_objects"


@needs_model
def test_real_model_blank_image_gives_no_objects(det):
    assert det.detect(Image.new("RGB", (320, 240), (90, 80, 70))) == []


@needs_model
def test_ready_reports_onnx_loaded_via_proxy_token_only():
    cfg = _settings(detector="onnx", onnx_model_path=str(MODEL), detector_strict=True, proxy_shared_secret="s3cret")
    with TestClient(create_app(cfg)) as c:
        anon = c.get("/api/ready").json()
        full = c.get("/api/ready", headers={"x-ghost-proxy-token": "s3cret"}).json()
    assert anon == {"status": "ready"}
    assert full["detector"] == "onnx" and full["detector_loaded"] is True and full["strict"] is True
