"""Vision agent: detector interface, heuristic and optional SAM detectors, default room fallback."""

from __future__ import annotations

import logging
import random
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


def build_detector(sam_model_path: str = "") -> Detector:
    if sam_model_path:
        try:
            return SamDetector(sam_model_path)
        except DetectorUnavailableError as exc:
            log.warning("SAM unavailable, using heuristic detector: %s", exc)
    return HeuristicDetector()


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
