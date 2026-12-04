import { SoundToggle } from "./SoundToggle";

export function Hero({ onStart }: { onStart: () => void }) {
  return (
    <header className="hero">
      <div className="fog fog-a" aria-hidden="true" />
      <div className="fog fog-b" aria-hidden="true" />
      <div className="hero-bar">
        <SoundToggle />
      </div>
      <div className="hero-body">
        <div className="ghost" aria-hidden="true">
          <div className="ghost-eyes" />
        </div>
        <h1>The Ghost in the Machine</h1>
        <p className="lede">
          Upload a photo of your room. Our agents find what lives in it, then haunt it with a story only your room can
          tell.
        </p>
        <button type="button" className="btn btn-primary" onClick={onStart}>
          Haunt Your Room
        </button>
      </div>
      <div className="candles" aria-hidden="true">
        <span className="candle" />
        <span className="candle c2" />
        <span className="candle c3" />
      </div>
    </header>
  );
}
