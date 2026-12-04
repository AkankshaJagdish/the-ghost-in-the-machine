import { mapObjectsToBeats } from "@/lib/beats";
import type { HauntResponse } from "@/lib/types";

export function StoryPanel({
  result,
  selectedId,
  onSelect,
}: {
  result: HauntResponse;
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  const items = mapObjectsToBeats(result.scene);
  const selected = items.find((i) => i.id === selectedId);
  return (
    <section className="panel" aria-labelledby="story-title">
      <h2 id="story-title">The story</h2>
      {result.story.fallback && <p className="muted">A generic tale, told because the machine could not read your room.</p>}
      <p className="story">{result.story.text}</p>
      <h3>Explore the room</h3>
      <div className="row" role="group" aria-label="Objects in the room">
        {items.map((o) => (
          <button
            key={o.id}
            type="button"
            className="btn btn-ghost"
            aria-pressed={selectedId === o.id}
            onClick={() => onSelect(o.id)}
          >
            {o.label}
          </button>
        ))}
      </div>
      <div className="beat-box" aria-live="polite">
        {selected ? <p className="beat">{selected.beat ?? "This object is quiet. For now."}</p> : <p className="muted">Select an object to hear what it saw.</p>}
      </div>
    </section>
  );
}
