import type { SceneConfig } from "./types";

export interface ObjectBeat {
  id: string;
  label: string;
  beat: string | null;
  assets: string[];
}

/** Join objects, interactions, and placed assets so every object has one entry. */
export function mapObjectsToBeats(scene: SceneConfig): ObjectBeat[] {
  return scene.objects.map((o) => ({
    id: o.id,
    label: o.label,
    beat: scene.interactions.find((i) => i.target_id === o.id)?.beat ?? null,
    assets: scene.assets.filter((a) => a.object_id === o.id).map((a) => a.name),
  }));
}
