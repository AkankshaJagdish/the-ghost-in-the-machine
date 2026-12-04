"use client";

import { useEffect, useState } from "react";
import { isWebGLAvailable } from "@/lib/webgl";
import { useReducedMotion } from "@/lib/useReducedMotion";
import type { HauntResponse } from "@/lib/types";
import { FallbackScene } from "./FallbackScene";
import { HauntedScene } from "./HauntedScene";
import { StoryPanel } from "./StoryPanel";

export function SceneView({ result }: { result: HauntResponse }) {
  const [selected, setSelected] = useState<string | null>(null);
  const [webgl, setWebgl] = useState<boolean | null>(null);
  const reduced = useReducedMotion();

  useEffect(() => setWebgl(isWebGLAvailable()), []);

  return (
    <>
      {webgl === null ? null : webgl ? (
        <HauntedScene
          scene={result.scene}
          selectedId={selected}
          onSelect={setSelected}
          reducedMotion={reduced}
          onFail={() => setWebgl(false)}
        />
      ) : (
        <FallbackScene scene={result.scene} selectedId={selected} onSelect={setSelected} />
      )}
      <StoryPanel result={result} selectedId={selected} onSelect={setSelected} />
    </>
  );
}
