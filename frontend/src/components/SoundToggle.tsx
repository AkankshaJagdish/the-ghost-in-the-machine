"use client";

import { useEffect, useRef, useState } from "react";
import { createAmbience, type Ambience } from "@/lib/sound";

/** Sound is off by default and only starts after the user presses the button. */
export function SoundToggle() {
  const [on, setOn] = useState(false);
  const ambience = useRef<Ambience | null>(null);

  useEffect(() => () => ambience.current?.stop(), []);

  function toggle() {
    const next = !on;
    if (next) {
      ambience.current ??= createAmbience();
      ambience.current?.start();
    } else {
      ambience.current?.stop();
    }
    setOn(next);
  }

  return (
    <button type="button" className="btn btn-ghost" aria-pressed={on} onClick={toggle}>
      <span aria-hidden="true">{on ? "🔊" : "🔇"}</span> {on ? "Sound on. Mute" : "Sound off. Unmute"}
    </button>
  );
}
