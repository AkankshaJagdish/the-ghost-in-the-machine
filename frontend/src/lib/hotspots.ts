import type { BBox, HauntResponse, Placement } from "./types";

export type EffectKind = "tv" | "chair" | "sofa" | "bed" | "table" | "generic";

export interface PercentBox {
  left: number;
  top: number;
  width: number;
  height: number;
}

export interface Hotspot {
  id: string;
  label: string;
  box: PercentBox;
  beat: string | null;
  placement: Placement | null;
  kind: EffectKind;
}

const clamp01 = (n: number) => Math.min(1, Math.max(0, Number.isFinite(n) ? n : 0));

/** Normalised box to percentages of the photo box. Clamped so a hotspot never leaves the photo. */
export function toPercentBox(b: BBox): PercentBox {
  const x = clamp01(b.x);
  const y = clamp01(b.y);
  return { left: x * 100, top: y * 100, width: Math.min(clamp01(b.w), 1 - x) * 100, height: Math.min(clamp01(b.h), 1 - y) * 100 };
}

/** Where a percent box lands in pixels for a given rendered photo size. */
export function boxToPixels(box: PercentBox, width: number, height: number) {
  return {
    left: (box.left / 100) * width,
    top: (box.top / 100) * height,
    width: (box.width / 100) * width,
    height: (box.height / 100) * height,
  };
}

export function effectKind(label: string): EffectKind {
  switch (label) {
    case "tv":
    case "chair":
    case "sofa":
    case "bed":
    case "table":
      return label;
    default:
      return "generic";
  }
}

/** The vision stage failed, so nothing in `objects` can be trusted to describe the photo. */
export function isGenericMode(r: Pick<HauntResponse, "fallbacks" | "objects">): boolean {
  return r.fallbacks.vision || r.objects.length === 0;
}

/** Join detected objects, placements, and story beats. Ordered left to right for keyboard navigation. */
export function buildHotspots(r: HauntResponse): Hotspot[] {
  if (isGenericMode(r)) return [];
  return r.objects
    .map((o) => ({
      id: o.id,
      label: o.label,
      box: toPercentBox(o.bbox),
      beat:
        r.story.beats.find((b) => b.object_id === o.id)?.text ??
        r.scene.interactions.find((i) => i.target_id === o.id)?.beat ??
        null,
      placement: r.placements.find((p) => p.object_id === o.id) ?? null,
      kind: effectKind(o.label),
    }))
    .sort((a, b) => a.box.left + a.box.width / 2 - (b.box.left + b.box.width / 2));
}
