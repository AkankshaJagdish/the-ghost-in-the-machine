"use client";

import { useId, useState } from "react";

/** Reveal slider. The range input gives keyboard and touch support for free. */
export function BeforeAfter({ photoUrl }: { photoUrl: string | null }) {
  const id = useId();
  const [pct, setPct] = useState(50);
  const bg = photoUrl ? { backgroundImage: `url(${photoUrl})` } : undefined;

  return (
    <section className="panel" aria-labelledby={`${id}-t`}>
      <h2 id={`${id}-t`}>Before and after</h2>
      <div className="ba" style={{ ["--pct" as string]: `${pct}%` }}>
        <div className={`ba-layer ba-before${photoUrl ? "" : " ba-plain"}`} style={bg} role="img" aria-label="Your room, before">
          {!photoUrl && <span className="ba-caption">An ordinary room</span>}
        </div>
        <div className={`ba-layer ba-after${photoUrl ? "" : " ba-plain"}`} style={bg} role="img" aria-label="Your room, haunted">
          <div className="fog fog-a" aria-hidden="true" />
          <div className="ghost small" aria-hidden="true">
            <div className="ghost-eyes" />
          </div>
          <span className="ba-caption">Haunted</span>
        </div>
        <div className="ba-handle" aria-hidden="true" />
      </div>
      <label htmlFor={id} className="sr-label">
        Reveal the haunting
      </label>
      <input
        id={id}
        className="slider"
        type="range"
        min={0}
        max={100}
        value={pct}
        aria-valuetext={`${pct} percent haunted`}
        onChange={(e) => setPct(Number(e.target.value))}
      />
    </section>
  );
}
