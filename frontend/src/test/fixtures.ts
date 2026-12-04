import type { HauntResponse } from "@/lib/types";

export const result: HauntResponse = {
  scene_id: "abc",
  objects: [
    { id: "o1", label: "sofa", confidence: 0.9, bbox: { x: 0.1, y: 0.5, w: 0.4, h: 0.3 }, position: "left" },
    { id: "o2", label: "tv", confidence: 0.8, bbox: { x: 0.6, y: 0.2, w: 0.2, h: 0.15 }, position: "right" },
  ],
  placements: [
    { asset_id: "a1", object_id: "o1", name: "Seated Silhouette", effect: "ghost", model: "ghost", x: 0.2, y: 0.55, w: 0.2, h: 0.2 },
    { asset_id: "a2", object_id: "o2", name: "Watching Eyes", effect: "glow", model: "eyes", x: 0.62, y: 0.2, w: 0.15, h: 0.15 },
  ],
  story: { text: "The sofa remembers.", beats: [
      { object_id: "o1", text: "Someone sat here a moment ago." },
      { object_id: "o2", text: "The screen hums to itself." },
    ], fallback: false, provider: "template" },
  scene: {
    room: [8, 3.2, 6],
    camera: [0, 1.6, 4.5],
    fog_density: 0.06,
    candles: [[0, 0.5, -2]],
    objects: [
      { id: "o1", label: "sofa", position: [0, 1, -1], size: [2, 1, 1] },
      { id: "o2", label: "tv", position: [1, 1, -1], size: [1, 1, 0.2] },
    ],
    assets: [{ asset_id: "a1", object_id: "o1", name: "Seated Silhouette", model: "ghost", effect: "ghost", position: [0, 2, -1], scale: 1 }],
    interactions: [{ target_id: "o1", beat: "Someone sat here a moment ago." }],
    fallback: false,
  },
  qa: { passed: true, issues: [], checks_run: 5 },
  fallbacks: { vision: false, narrative: false, scene: false, haunting: false },
};
