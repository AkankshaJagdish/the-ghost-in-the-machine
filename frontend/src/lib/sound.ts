/**
 * One short, browser-generated sound for a story reveal (about 0.7 s). No audio files, no loop,
 * no ambient bed. Callers must invoke it from a user gesture and only when the user opted in.
 */
export function playReveal(): void {
  if (typeof window === "undefined") return;
  const Ctor: typeof AudioContext | undefined =
    window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!Ctor) return;
  try {
    const ctx = new Ctor();
    const t = ctx.currentTime;
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.0001, t);
    gain.gain.exponentialRampToValueAtTime(0.06, t + 0.15);
    gain.gain.exponentialRampToValueAtTime(0.0001, t + 0.7);
    gain.connect(ctx.destination);
    [392, 587.3].forEach((freq, i) => {
      const osc = ctx.createOscillator();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, t);
      osc.frequency.exponentialRampToValueAtTime(freq * (i ? 0.8 : 0.9), t + 0.7);
      osc.connect(gain);
      osc.start(t);
      osc.stop(t + 0.75);
    });
    window.setTimeout(() => void ctx.close(), 1000);
  } catch {
    // Audio is optional. Ignore failures.
  }
}
