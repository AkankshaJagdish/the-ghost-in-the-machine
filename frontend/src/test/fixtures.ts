import type { HauntResponse } from "@/lib/types";

export const result: HauntResponse = {
  scene_id: "abc",
  story: { text: "The sofa remembers.", beats: [], fallback: false, provider: "template" },
  scene: {
    room: [8, 3.2, 6],
    camera: [0, 1.6, 4.5],
    fog_density: 0.06,
    candles: [[0, 0.5, -2]],
    objects: [
      { id: "o1", label: "sofa", position: [0, 1, -1], size: [2, 1, 1] },
      { id: "o2", label: "mirror", position: [1, 1, -1], size: [1, 1, 0.2] },
    ],
    assets: [{ asset_id: "a1", object_id: "o1", name: "Seated Silhouette", model: "ghost", effect: "ghost", position: [0, 2, -1], scale: 1 }],
    interactions: [{ target_id: "o1", beat: "Someone sat here a moment ago." }],
    fallback: false,
  },
  qa: { passed: true, issues: [], checks_run: 5 },
  fallbacks: { vision: false, narrative: false, scene: false, haunting: false },
};
