export const DEFAULT_SOURCE_URL = "https://github.com/AkankshaJagdish/the-ghost-in-the-machine";

/** Footer with the AGPL-3.0 section 13 source offer: network users can reach the Corresponding Source. */
export function SiteFooter() {
  const sourceUrl = process.env.NEXT_PUBLIC_SOURCE_URL || DEFAULT_SOURCE_URL;
  return (
    <footer className="footer">
      <p>Built for Kiroween 2026. No real ghosts were harmed.</p>
      <p>
        <a href={sourceUrl} rel="noopener noreferrer">
          Source code
        </a>
        {" · "}
        Object detection uses an Ultralytics YOLO11 model (AGPL-3.0) run through ONNX Runtime on the server. See THIRD_PARTY_NOTICES.md.
      </p>
    </footer>
  );
}
