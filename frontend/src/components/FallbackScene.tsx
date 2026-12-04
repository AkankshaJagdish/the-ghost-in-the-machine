import { mapObjectsToBeats } from "@/lib/beats";
import type { SceneConfig } from "@/lib/types";

/** Text-only equivalent of the 3D room. Used when WebGL is missing or fails. */
export function FallbackScene({
  scene,
  selectedId,
  onSelect,
}: {
  scene: SceneConfig;
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  const items = mapObjectsToBeats(scene);
  return (
    <section className="panel" aria-labelledby="fallback-title" data-testid="fallback-scene">
      <h2 id="fallback-title">Your haunted room (text view)</h2>
      <p>The 3D view is unavailable on this device, so here is the room as a list.</p>
      <ul className="fallback-list">
        {items.map((o) => (
          <li key={o.id}>
            <button
              type="button"
              className="btn btn-ghost"
              aria-pressed={selectedId === o.id}
              onClick={() => onSelect(o.id)}
            >
              {o.label}
            </button>
            {o.assets.length > 0 && <span className="muted"> Haunted by: {o.assets.join(", ")}.</span>}
            {selectedId === o.id && o.beat && <p className="beat">{o.beat}</p>}
          </li>
        ))}
      </ul>
    </section>
  );
}
