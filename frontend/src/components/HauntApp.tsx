"use client";

import { useEffect, useRef, useState } from "react";
import { hauntDefault, hauntPhoto } from "@/lib/api";
import type { HauntResponse } from "@/lib/types";
import { BeforeAfter } from "./BeforeAfter";
import { Hero } from "./Hero";
import { SceneView } from "./SceneView";
import { Upload } from "./Upload";

export function HauntApp() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<HauntResponse | null>(null);
  const [photoUrl, setPhotoUrl] = useState<string | null>(null);
  const uploadRef = useRef<HTMLDivElement>(null);

  useEffect(() => () => { if (photoUrl) URL.revokeObjectURL(photoUrl); }, [photoUrl]);

  async function run(job: () => Promise<HauntResponse>, photo: File | null) {
    setBusy(true);
    setError(null);
    try {
      const res = await job();
      setPhotoUrl(photo ? URL.createObjectURL(photo) : null);
      setResult(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  function start() {
    uploadRef.current?.scrollIntoView({ behavior: "smooth" });
    uploadRef.current?.querySelector<HTMLElement>("input")?.focus({ preventScroll: true });
  }

  return (
    <>
      <Hero onStart={start} />
      <main id="main">
        <div ref={uploadRef}>
          <Upload
            busy={busy}
            error={error}
            onSubmit={(f) => void run(() => hauntPhoto(f), f)}
            onUseDefault={() => void run(hauntDefault, null)}
          />
        </div>
        {result && (
          <>
            <BeforeAfter photoUrl={photoUrl} />
            <SceneView result={result} />
          </>
        )}
      </main>
      <footer className="footer">Built for Kiroween 2026. No real ghosts were harmed.</footer>
    </>
  );
}
