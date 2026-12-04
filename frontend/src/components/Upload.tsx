"use client";

import { useId, useState } from "react";
import { validateImageFile } from "@/lib/validation";

interface Props {
  busy: boolean;
  error: string | null;
  onSubmit: (file: File) => void;
  onUseDefault: () => void;
}

export function Upload({ busy, error, onSubmit, onUseDefault }: Props) {
  const inputId = useId();
  const [file, setFile] = useState<File | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);

  function choose(f: File | undefined) {
    if (!f) return;
    const result = validateImageFile(f);
    if (!result.ok) {
      setFile(null);
      setLocalError(result.message);
      return;
    }
    setLocalError(null);
    setFile(f);
  }

  const shownError = localError ?? error;

  return (
    <section id="upload" className="panel dossier" aria-labelledby="upload-title">
      <p className="dossier-tag" aria-hidden="true">
        <span>Case file No. 031</span>
        <span className="dossier-stamp">Unexplained</span>
      </p>
      <h2 id="upload-title">Show us your room</h2>
      <p className="dossier-note">JPEG, PNG, or WebP. Large phone photos are resized in your browser first. Your photo is checked, then discarded after analysis.</p>
      <label htmlFor={inputId} className="drop">
        {file ? `Selected: ${file.name}` : "Choose a photo, or drop one here"}
      </label>
      <input
        id={inputId}
        className="file-input"
        type="file"
        accept="image/jpeg,image/png,image/webp"
        disabled={busy}
        onChange={(e) => choose(e.target.files?.[0])}
      />
      {shownError && (
        <p role="alert" className="error">
          {shownError}
        </p>
      )}
      <div className="row">
        <button type="button" className="btn btn-primary" disabled={!file || busy} onClick={() => file && onSubmit(file)}>
          {busy ? "Summoning..." : "Haunt it"}
        </button>
        {(error || localError) && (
          <button type="button" className="btn btn-ghost" disabled={busy} onClick={onUseDefault}>
            Use the default haunted room
          </button>
        )}
      </div>
    </section>
  );
}
