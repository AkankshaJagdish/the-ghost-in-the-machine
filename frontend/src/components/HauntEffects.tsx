import type { CSSProperties } from "react";
import type { Hotspot } from "@/lib/hotspots";

const pct = (n: number) => `${n}%`;

function boxStyle(h: Hotspot): CSSProperties {
  return { left: pct(h.box.left), top: pct(h.box.top), width: pct(h.box.width), height: pct(h.box.height) };
}

/** Placement rect (normalised) as a percent box, used to anchor apparitions. */
function anchorStyle(h: Hotspot, grow: number): CSSProperties {
  const p = h.placement;
  if (!p) return boxStyle(h);
  const w = Math.max(p.w * grow, 0.12);
  const ht = Math.max(p.h * grow, 0.12);
  return {
    left: pct((p.x + p.w / 2 - w / 2) * 100),
    top: pct((p.y + p.h / 2 - ht / 2) * 100),
    width: pct(w * 100),
    height: pct(ht * 100),
  };
}

function GhostSvg() {
  return (
    <svg viewBox="0 0 100 130" className="fx-svg" aria-hidden="true" focusable="false">
      <path
        d="M10 128V50C10 22 28 6 50 6s40 16 40 44v78l-13-12-13 12-14-12-14 12-13-12z"
        fill="currentColor"
      />
      <ellipse cx="36" cy="54" rx="7" ry="10" fill="#05060a" />
      <ellipse cx="64" cy="54" rx="7" ry="10" fill="#05060a" />
      <ellipse cx="50" cy="80" rx="6" ry="9" fill="#05060a" opacity="0.8" />
    </svg>
  );
}

function ChairSvg() {
  return (
    <svg viewBox="0 0 100 120" className="fx-svg" aria-hidden="true" focusable="false">
      <g fill="none" stroke="currentColor" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M24 8v66M76 8v66M24 18h52M24 34h52M24 74h52l6 8H18z" />
        <path d="M24 82l-4 32M76 82l4 32M34 82v28M66 82v28" />
      </g>
    </svg>
  );
}

/** One supernatural effect per detected object, placed from the response's coordinates. */
export function ObjectEffect({ h }: { h: Hotspot }) {
  if (!h.placement && h.kind === "generic") return null;
  switch (h.kind) {
    case "tv":
      return (
        <div className="fx fx-tv" style={boxStyle(h)} data-effect="tv" aria-hidden="true">
          <span className="fx-tv-bar" />
        </div>
      );
    case "chair":
      return (
        <div className="fx fx-chair" style={boxStyle(h)} data-effect="chair" aria-hidden="true">
          <ChairSvg />
        </div>
      );
    case "sofa":
      return (
        <div className="fx fx-sofa" style={boxStyle(h)} data-effect="sofa" aria-hidden="true">
          <span className="fx-sofa-shadow" />
          <span className="fx-sofa-dent" />
        </div>
      );
    case "bed":
      return (
        <div className="fx fx-bed" style={boxStyle(h)} data-effect="bed" aria-hidden="true">
          <span className="fx-bed-mist" />
        </div>
      );
    case "table":
      return (
        <div className="fx fx-table" style={anchorStyle(h, 2.2)} data-effect="table" aria-hidden="true">
          <GhostSvg />
        </div>
      );
    default:
      return (
        <div className="fx fx-wisp" style={anchorStyle(h, 2)} data-effect="wisp" aria-hidden="true">
          <GhostSvg />
        </div>
      );
  }
}

/** Large generic apparition for when no objects are known. It does not point at anything in the photo. */
export function GenericApparition() {
  return (
    <div className="fx fx-generic" data-effect="generic" aria-hidden="true">
      <GhostSvg />
    </div>
  );
}
