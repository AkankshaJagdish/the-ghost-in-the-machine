"""Haunting Engine: place compatible ghostly assets onto detected objects.

Rules: asset must list the anchor label as compatible, one placement per object, an asset is
used at most MAX_ASSET_USES times, placement rects lie inside [0, 1] and never overlap.
Deterministic for a given seed. Tolerates malformed detections by skipping them.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence

from app.schemas import Asset, DetectedObject, Placement

MAX_ASSET_USES = 2
MIN_SIZE = 0.03
MAX_SIZE = 0.25


def _valid(obj: DetectedObject) -> bool:
    try:
        b = obj.bbox
        vals = (b.x, b.y, b.w, b.h)
        return (
            all(math.isfinite(v) for v in vals)
            and b.w > 0
            and b.h > 0
            and b.x >= 0
            and b.y >= 0
            and b.x + b.w <= 1 + 1e-9
            and b.y + b.h <= 1 + 1e-9
            and isinstance(obj.id, str)
            and bool(obj.id)
        )
    except AttributeError:
        return False


def _rect(obj: DetectedObject) -> tuple[float, float, float, float]:
    b = obj.bbox
    size = min(MAX_SIZE, max(MIN_SIZE, 0.7 * min(b.w, b.h)))
    cx, cy = b.x + b.w / 2, b.y + b.h / 2
    x = min(max(cx - size / 2, 0.0), 1.0 - size)
    y = min(max(cy - size / 2, 0.0), 1.0 - size)
    return x, y, size, size


def _overlaps(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    eps = 1e-9
    return (
        a[0] < b[0] + b[2] - eps and b[0] < a[0] + a[2] - eps and a[1] < b[1] + b[3] - eps and b[1] < a[1] + a[3] - eps
    )


def place_assets(objects: Sequence[DetectedObject], library: Sequence[Asset], seed: int = 0) -> list[Placement]:
    rng = random.Random(seed)
    uses: dict[str, int] = {}
    seen_ids: set[str] = set()
    placements: list[Placement] = []
    rects: list[tuple[float, float, float, float]] = []
    candidates = [o for o in objects if _valid(o)]
    # Highest confidence first, id as tiebreak, so input order never matters.
    candidates.sort(key=lambda o: (-o.confidence, o.id))
    for obj in candidates:
        if obj.id in seen_ids:
            continue
        options = sorted(
            (a for a in library if obj.label in a.compatible_labels and uses.get(a.id, 0) < MAX_ASSET_USES),
            key=lambda a: a.id,
        )
        if not options:
            continue
        rect = _rect(obj)
        if any(_overlaps(rect, r) for r in rects):
            continue
        asset = rng.choice(options)
        seen_ids.add(obj.id)
        uses[asset.id] = uses.get(asset.id, 0) + 1
        rects.append(rect)
        placements.append(
            Placement(
                asset_id=asset.id,
                object_id=obj.id,
                name=asset.name,
                effect=asset.effect,
                model=asset.model,
                x=rect[0],
                y=rect[1],
                w=rect[2],
                h=rect[3],
            )
        )
    return placements
