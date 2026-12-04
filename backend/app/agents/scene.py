"""Scene Composition agent: turn objects, placements, and beats into a 3D scene description."""

from __future__ import annotations

from collections.abc import Sequence

from app.schemas import (
    DetectedObject,
    Interaction,
    Narrative,
    Placement,
    SceneAsset,
    SceneConfig,
    SceneObject,
)

ROOM = (8.0, 3.2, 6.0)  # width, height, depth in scene units
CAMERA = (0.0, 1.6, 4.5)
CANDLES: list[tuple[float, float, float]] = [(-3.2, 0.5, -2.2), (3.1, 0.5, -2.0), (0.0, 0.5, -2.6)]


def _to_world(cx: float, cy: float, depth: float) -> tuple[float, float, float]:
    x = (cx - 0.5) * ROOM[0]
    y = (1.0 - cy) * ROOM[1]
    z = -ROOM[2] / 2 + depth
    return round(x, 3), round(y, 3), round(z, 3)


def compose_scene(
    objects: Sequence[DetectedObject],
    placements: Sequence[Placement],
    narrative: Narrative,
    fallback: bool = False,
) -> SceneConfig:
    scene_objects: list[SceneObject] = []
    for i, o in enumerate(objects):
        b = o.bbox
        pos = _to_world(b.x + b.w / 2, b.y + b.h / 2, 0.4 + (i % 3) * 0.3)
        size = (round(b.w * ROOM[0], 3), round(b.h * ROOM[1], 3), round(0.3 + b.w * 1.2, 3))
        scene_objects.append(SceneObject(id=o.id, label=o.label, position=pos, size=size))
    by_id = {o.id: o for o in scene_objects}
    assets: list[SceneAsset] = []
    for p in placements:
        anchor = by_id.get(p.object_id)
        if anchor is None:
            continue
        x, y, z = anchor.position
        assets.append(
            SceneAsset(
                asset_id=p.asset_id,
                object_id=p.object_id,
                name=p.name,
                model=p.model,
                effect=p.effect,
                position=(x, round(y + anchor.size[1] / 2 + 0.2, 3), round(z + 0.2, 3)),
                scale=round(0.5 + p.w * 3, 3),
            )
        )
    interactions = [Interaction(target_id=b.object_id, beat=b.text) for b in narrative.beats if b.object_id in by_id]
    return SceneConfig(
        room=ROOM,
        camera=CAMERA,
        fog_density=0.06,
        candles=list(CANDLES),
        objects=scene_objects,
        assets=assets,
        interactions=interactions,
        fallback=fallback,
    )


def minimal_scene(narrative: Narrative) -> SceneConfig:
    """Last-resort scene with no objects, used if composition itself fails."""
    return SceneConfig(
        room=ROOM,
        camera=CAMERA,
        fog_density=0.06,
        candles=list(CANDLES),
        objects=[],
        assets=[],
        interactions=[],
        fallback=True,
    )
