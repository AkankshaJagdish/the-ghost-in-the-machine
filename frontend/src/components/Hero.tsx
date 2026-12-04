export function Hero({ onStart }: { onStart: () => void }) {
  return (
    <header className="hero">
      <div className="fog fog-a" aria-hidden="true" />
      <div className="fog fog-b" aria-hidden="true" />
      <svg className="web web-l" viewBox="0 0 100 100" aria-hidden="true" focusable="false">
        <g fill="none" stroke="currentColor" strokeWidth="0.8" strokeLinecap="round">
          <path d="M0 0 L100 0 M0 0 L0 100 M0 0 L82 62 M0 0 L62 82 M0 0 L96 28 M0 0 L28 96" />
          <path d="M20 0 Q18 18 0 20 M42 0 Q36 36 0 42 M66 0 Q54 54 0 66 M88 0 Q70 70 0 88" />
        </g>
      </svg>
      <svg className="web web-r" viewBox="0 0 100 100" aria-hidden="true" focusable="false">
        <g fill="none" stroke="currentColor" strokeWidth="0.8" strokeLinecap="round">
          <path d="M0 0 L100 0 M0 0 L0 100 M0 0 L82 62 M0 0 L62 82 M0 0 L96 28 M0 0 L28 96" />
          <path d="M20 0 Q18 18 0 20 M42 0 Q36 36 0 42 M66 0 Q54 54 0 66 M88 0 Q70 70 0 88" />
        </g>
      </svg>
      <div className="moon" aria-hidden="true" />
      <div className="hero-body">
        <div className="ghost" aria-hidden="true">
          <div className="ghost-eyes" />
          <div className="ghost-mouth" />
          <div className="ghost-cheek ghost-cheek-l" />
          <div className="ghost-cheek ghost-cheek-r" />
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
        <span className="candle c1" />
        <span className="candle c2" />
        <span className="candle c3" />
      </div>
    </header>
  );
}
