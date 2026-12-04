"use client";

import { useId, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { buildHotspots, isGenericMode } from "@/lib/hotspots";
import { playReveal } from "@/lib/sound";
import type { HauntResponse } from "@/lib/types";
import { useReducedMotion } from "@/lib/useReducedMotion";
import { GenericApparition, ObjectEffect } from "./HauntEffects";

const MAX_VH = 78;

/** "Explore Your Haunted Room": the uploaded photo, graded and haunted, with clickable hotspots. */
export function HauntedPhoto({ result, photoUrl }: { result: HauntResponse; photoUrl: string | null }) {
  const id = useId();
  const reduced = useReducedMotion();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [ratio, setRatio] = useState(4 / 3);
  const [chime, setChime] = useState(false);
  const stageRef = useRef<HTMLDivElement>(null);

  const generic = isGenericMode(result);
  const hotspots = useMemo(() => buildHotspots(result), [result]);
  const selected = hotspots.find((h) => h.id === selectedId) ?? null;
  const objectCount = result.objects.length;

  function select(next: string | null) {
    setSelectedId(next);
    if (next && chime && !reduced) playReveal();
  }

  function onKeyDown(e: KeyboardEvent<HTMLDivElement>) {
    if (e.key === "Escape") {
      setSelectedId(null);
      return;
    }
    const step = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 0;
    if (!step) return;
    const buttons = Array.from(stageRef.current?.querySelectorAll<HTMLButtonElement>("button.hotspot") ?? []);
    const at = buttons.indexOf(document.activeElement as HTMLButtonElement);
    if (at < 0 || buttons.length === 0) return;
    e.preventDefault();
    buttons[(at + step + buttons.length) % buttons.length]?.focus();
  }

  return (
    <>
      <section className="panel haunt" aria-labelledby={`${id}-t`} data-testid="haunted-photo" data-mode={generic ? "generic" : "detected"}>
        <h2 id={`${id}-t`}>Explore Your Haunted Room</h2>
        {generic ? (
          <p className="notice" role="note" data-testid="generic-notice">
            <strong>Generic haunted experience.</strong> The machine could not recognise objects in this photo, so the
            haunting below is not tied to your furniture.
          </p>
        ) : (
          <p className="muted">
            {objectCount} {objectCount === 1 ? "object" : "objects"} found. Tap or click a glowing marker to hear what it saw.
          </p>
        )}
        <div
          ref={stageRef}
          className={`stage${selected ? " has-selection" : ""}`}
          style={{ aspectRatio: String(ratio), width: `min(100%, ${MAX_VH * ratio}vh)` }}
          role="group"
          aria-label="Your haunted room. Use arrow keys to move between markers."
          onKeyDown={onKeyDown}
          data-testid="stage"
          data-ratio={ratio.toFixed(4)}
        >
          {photoUrl ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              className="stage-img"
              src={photoUrl}
              alt="Your uploaded room, haunted"
              onLoad={(e) => {
                const { naturalWidth: w, naturalHeight: h } = e.currentTarget;
                if (w > 0 && h > 0) setRatio(w / h);
              }}
            />
          ) : (
            <div className="stage-img stage-plain" role="img" aria-label="A dim, empty room, haunted" />
          )}
          <div className="stage-grade" aria-hidden="true" />
          <div className="fog fog-a" aria-hidden="true" />
          <div className="fog fog-b" aria-hidden="true" />
          {generic && <GenericApparition />}
          {hotspots.map((h) => (
            <ObjectEffect key={h.id} h={h} />
          ))}
          <div className="stage-vignette" aria-hidden="true" />
          {hotspots.map((h) => (
            <button
              key={h.id}
              type="button"
              className={`hotspot${selectedId === h.id ? " is-selected" : ""}`}
              style={{ left: `${h.box.left}%`, top: `${h.box.top}%`, width: `${h.box.width}%`, height: `${h.box.height}%` }}
              aria-label={`${h.label}: reveal its story`}
              aria-pressed={selectedId === h.id}
              data-object-id={h.id}
              onClick={() => select(selectedId === h.id ? null : h.id)}
            >
              <span className="hotspot-tag" aria-hidden="true">
                {h.label}
              </span>
            </button>
          ))}
        </div>

        {hotspots.length > 0 && (
          <div className="row" role="group" aria-label="Objects in the room">
            {hotspots.map((h) => (
              <button
                key={h.id}
                type="button"
                className="btn btn-ghost"
                aria-pressed={selectedId === h.id}
                onClick={() => select(selectedId === h.id ? null : h.id)}
              >
                {h.label}
              </button>
            ))}
          </div>
        )}

        <div className="beat-box" aria-live="polite">
          {selected ? (
            <article className="beat-card" data-testid="beat-card">
              <p className="beat-kicker">{selected.placement ? selected.placement.name : "A quiet presence"}</p>
              <h3>{selected.label}</h3>
              <p className="beat">{selected.beat ?? "This object is quiet. For now."}</p>
              <button type="button" className="btn btn-ghost" onClick={() => setSelectedId(null)}>
                Close
              </button>
            </article>
          ) : (
            <p className="muted">{generic ? "Nothing here points at a specific object." : "Select an object to hear what it saw."}</p>
          )}
        </div>

        {!reduced && hotspots.length > 0 && (
          <label className="chime">
            <input type="checkbox" checked={chime} onChange={(e) => setChime(e.target.checked)} /> Play a short chime when a story appears
          </label>
        )}
      </section>

      <section className="panel" aria-labelledby={`${id}-s`}>
        <h2 id={`${id}-s`}>The story</h2>
        {result.story.fallback && <p className="muted">A generic tale, told because the machine could not read your room.</p>}
        <p className="story">{result.story.text}</p>
      </section>
    </>
  );
}
