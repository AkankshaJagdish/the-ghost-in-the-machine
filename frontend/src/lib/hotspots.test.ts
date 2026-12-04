import { result } from "@/test/fixtures";
import { boxToPixels, buildHotspots, effectKind, isGenericMode, toPercentBox } from "./hotspots";

describe("hotspot coordinates", () => {
  it("maps a normalised bbox to percentages of the photo box", () => {
    expect(toPercentBox({ x: 0.1, y: 0.5, w: 0.4, h: 0.3 })).toEqual({ left: 10, top: 50, width: 40, height: 30 });
  });

  it("clamps boxes that spill outside the photo", () => {
    const b = toPercentBox({ x: 0.9, y: -0.1, w: 0.4, h: 2 });
    expect(b.left + b.width).toBeLessThanOrEqual(100);
    expect(b.top).toBe(0);
    expect(b.top + b.height).toBeLessThanOrEqual(100);
  });

  it.each([
    [320, 240],
    [1280, 960],
    [390, 292.5],
  ])("keeps the same relative alignment when the photo renders at %ix%i", (w, h) => {
    const px = boxToPixels(toPercentBox({ x: 0.1, y: 0.5, w: 0.4, h: 0.3 }), w, h);
    expect(px.left / w).toBeCloseTo(0.1);
    expect(px.top / h).toBeCloseTo(0.5);
    expect(px.width / w).toBeCloseTo(0.4);
    expect(px.height / h).toBeCloseTo(0.3);
  });
});

describe("buildHotspots", () => {
  it("joins objects, placements and beats, left to right", () => {
    const hs = buildHotspots(result);
    expect(hs.map((h) => h.id)).toEqual(["o1", "o2"]);
    expect(hs[0]).toMatchObject({ label: "sofa", kind: "sofa", beat: "Someone sat here a moment ago." });
    expect(hs[0]!.placement?.name).toBe("Seated Silhouette");
    expect(hs[1]).toMatchObject({ label: "tv", kind: "tv" });
  });

  it("returns no hotspots when vision fell back, so detections are never invented", () => {
    const fb = { ...result, fallbacks: { ...result.fallbacks, vision: true } };
    expect(isGenericMode(fb)).toBe(true);
    expect(buildHotspots(fb)).toEqual([]);
  });

  it("is generic when nothing was detected", () => {
    expect(buildHotspots({ ...result, objects: [], placements: [] })).toEqual([]);
  });

  it("picks distinct effects per object type", () => {
    expect(["tv", "chair", "sofa", "bed", "table", "lamp"].map(effectKind)).toEqual(["tv", "chair", "sofa", "bed", "table", "generic"]);
  });
});
