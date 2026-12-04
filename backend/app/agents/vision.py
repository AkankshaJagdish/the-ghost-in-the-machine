"""Vision agent: detector interface, heuristic and optional SAM detectors, default room fallback."""

from __future__ import annotations

import hashlib
import logging
import os
import random
import threading
from typing import Protocol

from PIL import Image

from app.schemas import SUPPORTED_LABELS, BBox, DetectedObject, VisionResult

log = logging.getLogger(__name__)


def _pos(cx: float) -> str:
    return "left" if cx < 1 / 3 else ("right" if cx > 2 / 3 else "center")


def _obj(i: int, label: str, conf: float, x: float, y: float, w: float, h: float) -> DetectedObject:
    x, y = round(min(max(x, 0.0), 1.0 - w), 4), round(min(max(y, 0.0), 1.0 - h), 4)
    x, y = min(x, 1.0 - w), min(y, 1.0 - h)
    return DetectedObject(
        id=f"obj-{i}",
        label=label,
        confidence=round(conf, 3),
        bbox=BBox(x=x, y=y, w=w, h=h),
        position=_pos(x + w / 2),  # type: ignore[arg-type]
    )


DEFAULT_ROOM: tuple[DetectedObject, ...] = (
    _obj(0, "sofa", 0.5, 0.10, 0.55, 0.35, 0.25),
    _obj(1, "window", 0.5, 0.60, 0.10, 0.28, 0.35),
    _obj(2, "mirror", 0.5, 0.50, 0.45, 0.10, 0.30),
    _obj(3, "lamp", 0.5, 0.88, 0.40, 0.08, 0.25),
    _obj(4, "painting", 0.5, 0.15, 0.12, 0.22, 0.20),
)


class Detector(Protocol):
    name: str

    def detect(self, image: Image.Image) -> list[DetectedObject]: ...


class DetectorUnavailableError(RuntimeError):
    pass


class HeuristicDetector:
    """Deterministic stand-in detector seeded from image content. It does not understand pixels
    beyond a content seed, so labels are plausible but not real detections."""

    name = "heuristic"

    def detect(self, image: Image.Image) -> list[DetectedObject]:
        small = image.convert("RGB").resize((8, 8))
        seed = int.from_bytes(small.tobytes()[:64], "big") % (2**32)
        rng = random.Random(seed)
        count = rng.randint(3, 6)
        labels = rng.sample(SUPPORTED_LABELS, count)
        # Lay objects out in a grid of cells so boxes are spread across the frame.
        cells = [(c, r) for r in range(2) for c in range(3)]
        rng.shuffle(cells)
        out: list[DetectedObject] = []
        for i, label in enumerate(labels):
            c, r = cells[i]
            w, h = rng.uniform(0.15, 0.28), rng.uniform(0.2, 0.38)
            x = c / 3 + rng.uniform(0.0, 0.33 - w + 0.05)
            y = 0.05 + r * 0.45 + rng.uniform(0.0, 0.05)
            out.append(_obj(i, label, rng.uniform(0.55, 0.95), x, y, w, h))
        return out


class SamDetector:
    """Optional lightweight SAM (MobileSAM) detector. Requires torch and mobile_sam installed
    and a checkpoint at SAM_MODEL_PATH. SAM yields class-agnostic masks, so labels are assigned
    from region geometry. UNTESTED in CI: no weights or GPU are available there."""

    name = "sam"

    def __init__(self, checkpoint: str) -> None:
        try:
            import torch  # type: ignore[import-not-found]
            from mobile_sam import (  # type: ignore[import-not-found]
                SamAutomaticMaskGenerator,
                sam_model_registry,
            )
        except ImportError as exc:
            raise DetectorUnavailableError("torch or mobile_sam not installed") from exc
        try:
            model = sam_model_registry["vit_t"](checkpoint=checkpoint)
            model.to("cuda" if torch.cuda.is_available() else "cpu").eval()
            self._gen = SamAutomaticMaskGenerator(model, points_per_side=16)
        except Exception as exc:  # weights missing or corrupt
            raise DetectorUnavailableError("could not load SAM checkpoint") from exc

    def detect(self, image: Image.Image) -> list[DetectedObject]:
        import numpy as np  # type: ignore[import-not-found]

        arr = np.array(image.convert("RGB"))
        height, width = arr.shape[:2]
        masks = sorted(self._gen.generate(arr), key=lambda m: -m["area"])[:6]
        out: list[DetectedObject] = []
        for i, m in enumerate(masks):
            bx, by, bw, bh = m["bbox"]
            w, h = min(bw / width, 1.0), min(bh / height, 1.0)
            if w * h < 0.01 or w * h > 0.7:
                continue
            x, y = bx / width, by / height
            out.append(_obj(len(out), _label_from_geometry(x, y, w, h), float(m.get("predicted_iou", 0.5)), x, y, w, h))
            if i >= 5:
                break
        return out


# COCO class names mapped onto the supported label set. COCO has no window, door, mirror, lamp,
# painting or bookshelf class, so those labels are never produced by this detector.
COCO_TO_LABEL: dict[str, str] = {
    "couch": "sofa",
    "chair": "chair",
    "tv": "tv",
    "bed": "bed",
    "dining table": "table",
}


class YoloDetector:
    """Real CPU object detector (Ultralytics YOLO, COCO classes) mapped to the Vision Agent
    contract. Needs the optional deps in backend/requirements-vision.txt and a local weights file.
    Weights are never downloaded at runtime."""

    name = "yolo"

    def __init__(self, weights: str, min_conf: float = 0.25) -> None:
        if not weights or not os.path.isfile(weights):
            raise DetectorUnavailableError("YOLO weights file not found")
        try:
            from ultralytics import YOLO  # type: ignore[import-not-found]
        except ImportError as exc:
            raise DetectorUnavailableError("ultralytics not installed") from exc
        try:
            self._model = YOLO(weights)
        except Exception as exc:
            raise DetectorUnavailableError("could not load YOLO weights") from exc
        self._min_conf = min_conf
        self.weights_path = weights
        # One inference at a time bounds peak memory when requests arrive concurrently.
        self._lock = threading.Lock()

    def detect(self, image: Image.Image) -> list[DetectedObject]:
        with self._lock:
            result = self._model.predict(image.convert("RGB"), conf=self._min_conf, device="cpu", verbose=False)[0]
        width, height = image.size
        names = result.names
        out: list[DetectedObject] = []
        for box in result.boxes:
            label = COCO_TO_LABEL.get(names[int(box.cls)])
            if label is None:
                continue
            x1, y1, x2, y2 = (float(v) for v in box.xyxy[0])
            w, h = min((x2 - x1) / width, 1.0), min((y2 - y1) / height, 1.0)
            if w <= 0 or h <= 0:
                continue
            out.append(_obj(len(out), label, float(box.conf), x1 / width, y1 / height, w, h))
        return sorted(out, key=lambda o: -o.confidence)[:12]


class OnnxYoloDetector:
    """CPU YOLO11n through ONNX Runtime, with no torch or ultralytics at runtime. Same COCO subset, same
    confidence default and the same normalised bbox contract as YoloDetector. The model file is produced
    once by scripts/export_onnx.py from the sha256-pinned yolo11n.pt and is never downloaded at runtime.

    Preprocessing follows Ultralytics' letterbox (scale to fit 640x640, grey 114 padding, centred).
    Output is the YOLO11 [1, 84, 8400] tensor: cx, cy, w, h, then 80 COCO class scores per anchor."""

    name = "onnx"
    INPUT = 640
    PAD_VALUE = 114
    IOU = 0.7  # Ultralytics predict default

    def __init__(self, model_path: str, min_conf: float = 0.25) -> None:
        if not model_path or not os.path.isfile(model_path):
            raise DetectorUnavailableError("ONNX model file not found")
        try:
            import numpy  # type: ignore[import-not-found]  # noqa: F401
            import onnxruntime as ort  # type: ignore[import-not-found]
        except ImportError as exc:
            raise DetectorUnavailableError("onnxruntime or numpy not installed") from exc
        try:
            opts = ort.SessionOptions()
            # Keep memory and CPU low for small hosts: one thread, no arena, no memory pattern planning.
            opts.intra_op_num_threads = 1
            opts.inter_op_num_threads = 1
            opts.enable_cpu_mem_arena = False
            opts.enable_mem_pattern = False
            self._session = ort.InferenceSession(model_path, sess_options=opts, providers=["CPUExecutionProvider"])
            meta = self._session.get_modelmeta().custom_metadata_map
            self._class_ids = self._supported_class_ids(meta.get("names", ""))
            inp = self._session.get_inputs()[0]
            self._input_name = inp.name
            out_shape = self._session.get_outputs()[0].shape
            if list(inp.shape[1:]) != [3, self.INPUT, self.INPUT] or list(out_shape[1:]) != [84, 8400]:
                raise ValueError("unexpected ONNX input/output shape")
        except DetectorUnavailableError:
            raise
        except Exception as exc:
            raise DetectorUnavailableError("could not load ONNX model") from exc
        self._min_conf = min_conf
        self.weights_path = model_path
        self._lock = threading.Lock()

    @staticmethod
    def _supported_class_ids(names_meta: str) -> dict[int, str]:
        """Class id -> Vision Agent label, read from the model's own metadata so a wrong model cannot be
        silently mapped by hard-coded ids."""
        import ast

        try:
            names = ast.literal_eval(names_meta)
        except (ValueError, SyntaxError) as exc:
            raise DetectorUnavailableError("ONNX model has no class names metadata") from exc
        if not isinstance(names, dict) or len(names) != 80:
            raise DetectorUnavailableError("ONNX model is not an 80-class COCO model")
        ids = {int(i): COCO_TO_LABEL[n] for i, n in names.items() if n in COCO_TO_LABEL}
        if len(ids) != len(COCO_TO_LABEL):
            raise DetectorUnavailableError("ONNX model lacks the expected COCO class names")
        return ids

    def _letterbox(self, image: Image.Image):  # type: ignore[no-untyped-def]
        import numpy as np  # type: ignore[import-not-found]

        width, height = image.size
        ratio = min(self.INPUT / height, self.INPUT / width)
        new_w, new_h = round(width * ratio), round(height * ratio)
        dw, dh = (self.INPUT - new_w) / 2, (self.INPUT - new_h) / 2
        left, top = round(dw - 0.1), round(dh - 0.1)
        # Resize straight from the decoded image so a large upload is never copied at full size again.
        resized = image.convert("RGB").resize((new_w, new_h), Image.Resampling.BILINEAR)
        canvas = np.full((self.INPUT, self.INPUT, 3), self.PAD_VALUE, dtype=np.uint8)
        canvas[top : top + new_h, left : left + new_w] = np.asarray(resized)
        tensor = canvas.transpose(2, 0, 1)[None].astype(np.float32) / 255.0
        return np.ascontiguousarray(tensor), ratio, left, top

    def _decode(self, raw, ratio: float, left: int, top: int, width: int, height: int):  # type: ignore[no-untyped-def]
        """raw: [1, 84, 8400]. Returns (label, conf, x1, y1, x2, y2) in original-image pixels, after
        the best-class-per-anchor choice, confidence threshold and class-aware NMS."""
        import numpy as np  # type: ignore[import-not-found]

        pred = raw[0].T  # [8400, 84]
        scores = pred[:, 4:]
        cls = scores.argmax(axis=1)
        conf = scores[np.arange(scores.shape[0]), cls]
        keep = conf >= self._min_conf
        keep &= np.isin(cls, list(self._class_ids))
        if not keep.any():
            return []
        pred, cls, conf = pred[keep], cls[keep], conf[keep]
        cx, cy, bw, bh = pred[:, 0], pred[:, 1], pred[:, 2], pred[:, 3]
        boxes = np.stack([cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2], axis=1)
        picked = nms(boxes, conf, cls, self.IOU)
        out = []
        for i in picked:
            x1, y1, x2, y2 = boxes[i]
            x1, x2 = (x1 - left) / ratio, (x2 - left) / ratio
            y1, y2 = (y1 - top) / ratio, (y2 - top) / ratio
            x1, x2 = min(max(x1, 0.0), width), min(max(x2, 0.0), width)
            y1, y2 = min(max(y1, 0.0), height), min(max(y2, 0.0), height)
            out.append((self._class_ids[int(cls[i])], float(conf[i]), float(x1), float(y1), float(x2), float(y2)))
        return out

    def detect(self, image: Image.Image) -> list[DetectedObject]:
        width, height = image.size
        tensor, ratio, left, top = self._letterbox(image)
        with self._lock:
            raw = self._session.run(None, {self._input_name: tensor})[0]
        out: list[DetectedObject] = []
        for label, conf, x1, y1, x2, y2 in self._decode(raw, ratio, left, top, width, height):
            w, h = min((x2 - x1) / width, 1.0), min((y2 - y1) / height, 1.0)
            if w <= 0 or h <= 0:
                continue
            out.append(_obj(len(out), label, conf, x1 / width, y1 / height, w, h))
        return sorted(out, key=lambda o: -o.confidence)[:12]


def nms(boxes, scores, classes, iou_thres: float) -> list[int]:  # type: ignore[no-untyped-def]
    """Class-aware greedy NMS. boxes are xyxy. Returns kept indices, highest score first."""
    import numpy as np  # type: ignore[import-not-found]

    order = np.argsort(-scores)
    kept: list[int] = []
    areas = (boxes[:, 2] - boxes[:, 0]).clip(0) * (boxes[:, 3] - boxes[:, 1]).clip(0)
    while order.size:
        i = int(order[0])
        kept.append(i)
        rest = order[1:]
        if not rest.size:
            break
        xx1 = np.maximum(boxes[i, 0], boxes[rest, 0])
        yy1 = np.maximum(boxes[i, 1], boxes[rest, 1])
        xx2 = np.minimum(boxes[i, 2], boxes[rest, 2])
        yy2 = np.minimum(boxes[i, 3], boxes[rest, 3])
        inter = (xx2 - xx1).clip(0) * (yy2 - yy1).clip(0)
        iou = inter / (areas[i] + areas[rest] - inter + 1e-9)
        suppress = (iou > iou_thres) & (classes[rest] == classes[i])
        order = rest[~suppress]
    return kept


def _label_from_geometry(x: float, y: float, w: float, h: float) -> str:
    aspect = w / h
    if y < 0.3 and aspect > 1.1:
        return "painting"
    if y < 0.3:
        return "window"
    if h > 0.45 and aspect < 0.6:
        return "door" if y > 0.2 else "bookshelf"
    if aspect > 1.6 and y > 0.5:
        return "sofa"
    if aspect > 1.2:
        return "table"
    if h > 0.3:
        return "mirror"
    return "lamp"


def build_detector(
    sam_model_path: str = "",
    kind: str = "auto",
    yolo_model_path: str = "",
    strict: bool = False,
    onnx_model_path: str = "",
) -> Detector:
    """kind: auto (SAM if a path is set, else YOLO if a path is set, else heuristic), sam, yolo, onnx, heuristic.
    Unavailable detectors fall back to the heuristic stand-in with a warning. With strict and kind
    yolo, onnx or sam, they raise DetectorUnavailableError instead so a deploy fails visibly."""
    if kind not in ("auto", "sam", "yolo", "onnx", "heuristic"):
        log.warning("unknown DETECTOR %r (expected auto, sam, yolo, onnx or heuristic), using heuristic stand-in", kind)
        return HeuristicDetector()
    try:
        if kind == "onnx":
            return OnnxYoloDetector(onnx_model_path)
        if kind == "yolo" or (kind == "auto" and yolo_model_path and not sam_model_path):
            return YoloDetector(yolo_model_path)
        if kind == "sam" or (kind == "auto" and sam_model_path):
            return SamDetector(sam_model_path)
    except DetectorUnavailableError as exc:
        if strict and kind in ("yolo", "onnx", "sam"):
            raise
        log.warning("%s detector unavailable, using heuristic stand-in: %s", kind, exc)
    return HeuristicDetector()


def describe_detector(det: Detector) -> str:
    """One line naming the detector and, when it has a weights file, its size and sha256 prefix."""
    path = getattr(det, "weights_path", "")
    if not path:
        return f"detector loaded: {det.name}"
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return (
        f"detector loaded: {det.name} weights={os.path.basename(path)} "
        f"bytes={os.path.getsize(path)} sha256={digest.hexdigest()[:12]}"
    )


def warm_up(det: Detector, strict: bool = False) -> bool:
    """Run one inference on a small synthetic image so load errors surface at boot and the first
    request is not cold. Raises DetectorUnavailableError when strict, else logs and returns False."""
    try:
        det.detect(Image.new("RGB", (320, 240), (90, 80, 70)))
    except Exception as exc:
        if strict:
            raise DetectorUnavailableError(f"warm-up inference failed: {type(exc).__name__}") from exc
        log.warning("detector warm-up failed: %s", type(exc).__name__)
        return False
    return True


def default_room(reason: str) -> VisionResult:
    return VisionResult(objects=list(DEFAULT_ROOM), fallback=True, detector="default", reason=reason)


def run_vision(image: Image.Image | None, detector: Detector) -> VisionResult:
    """Never raises. Any failure or empty detection yields the default haunted room."""
    if image is None:
        return default_room("no_image")
    try:
        objects = detector.detect(image)
    except Exception:
        log.exception("vision detector failed")
        return default_room("detector_error")
    objects = [o for o in objects if o.label in SUPPORTED_LABELS]
    if not objects:
        return default_room("no_objects")
    return VisionResult(objects=objects, fallback=False, detector=detector.name)
