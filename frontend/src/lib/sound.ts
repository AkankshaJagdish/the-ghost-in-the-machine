/** Generated ambient drone via WebAudio. No audio files, no autoplay: start() must follow a user gesture. */
export interface Ambience {
  start(): void;
  stop(): void;
}

export function createAmbience(): Ambience | null {
  const Ctor: typeof AudioContext | undefined =
    typeof window === "undefined"
      ? undefined
      : (window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext);
  if (!Ctor) return null;
  let ctx: AudioContext | null = null;
  let gain: GainNode | null = null;

  return {
    start() {
      if (ctx) {
        void ctx.resume();
        gain?.gain.setTargetAtTime(0.05, ctx.currentTime, 0.4);
        return;
      }
      ctx = new Ctor();
      gain = ctx.createGain();
      gain.gain.value = 0;
      gain.connect(ctx.destination);
      [55, 82.4, 110.7].forEach((freq, i) => {
        const osc = ctx!.createOscillator();
        osc.type = i === 2 ? "triangle" : "sine";
        osc.frequency.value = freq;
        osc.connect(gain!);
        osc.start();
      });
      gain.gain.setTargetAtTime(0.05, ctx.currentTime, 0.4);
    },
    stop() {
      if (!ctx || !gain) return;
      gain.gain.setTargetAtTime(0, ctx.currentTime, 0.2);
      const c = ctx;
      window.setTimeout(() => void c.suspend(), 600);
    },
  };
}
