export function PrismArtwork({ className }: { className?: string }) {
  return (
    <div className={className} aria-hidden="true">
      <svg
        viewBox="0 0 640 680"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="w-full h-full"
        preserveAspectRatio="xMidYMid meet"
      >
        <defs>
          {/* Obsidian glass gradient for prism faces */}
          <linearGradient id="face-top" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#1e293b" stopOpacity="0.95" />
            <stop offset="40%" stopColor="#0f172a" stopOpacity="0.98" />
            <stop offset="100%" stopColor="#060d1a" stopOpacity="1" />
          </linearGradient>
          <linearGradient id="face-left" x1="100%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#0f1d35" stopOpacity="0.9" />
            <stop offset="60%" stopColor="#07111f" stopOpacity="0.98" />
            <stop offset="100%" stopColor="#030810" stopOpacity="1" />
          </linearGradient>
          <linearGradient id="face-right" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#172035" stopOpacity="0.85" />
            <stop offset="100%" stopColor="#050d1a" stopOpacity="0.95" />
          </linearGradient>

          {/* Electric blue edge highlights */}
          <linearGradient id="edge-blue" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#3b82f6" stopOpacity="0" />
            <stop offset="30%" stopColor="#3b82f6" stopOpacity="0.9" />
            <stop offset="70%" stopColor="#60a5fa" stopOpacity="0.7" />
            <stop offset="100%" stopColor="#3b82f6" stopOpacity="0" />
          </linearGradient>
          <linearGradient id="edge-cyan" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#22d3ee" stopOpacity="0" />
            <stop offset="40%" stopColor="#22d3ee" stopOpacity="0.75" />
            <stop offset="100%" stopColor="#22d3ee" stopOpacity="0" />
          </linearGradient>

          {/* Beam/refraction gradient */}
          <linearGradient id="beam-main" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#3b82f6" stopOpacity="0" />
            <stop offset="20%" stopColor="#3b82f6" stopOpacity="0.6" />
            <stop offset="50%" stopColor="#60a5fa" stopOpacity="0.4" />
            <stop offset="100%" stopColor="#22d3ee" stopOpacity="0.1" />
          </linearGradient>
          <linearGradient id="beam-cyan" x1="0%" y1="0%" x2="100%" y2="80%">
            <stop offset="0%" stopColor="#22d3ee" stopOpacity="0.5" />
            <stop offset="100%" stopColor="#22d3ee" stopOpacity="0" />
          </linearGradient>
          <linearGradient id="beam-violet" x1="0%" y1="0%" x2="80%" y2="100%">
            <stop offset="0%" stopColor="#8b5cf6" stopOpacity="0.3" />
            <stop offset="100%" stopColor="#8b5cf6" stopOpacity="0" />
          </linearGradient>

          {/* Specular highlight on glass edge */}
          <linearGradient id="specular-top" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="white" stopOpacity="0" />
            <stop offset="25%" stopColor="white" stopOpacity="0.04" />
            <stop offset="45%" stopColor="white" stopOpacity="0.14" />
            <stop offset="55%" stopColor="white" stopOpacity="0.14" />
            <stop offset="75%" stopColor="white" stopOpacity="0.04" />
            <stop offset="100%" stopColor="white" stopOpacity="0" />
          </linearGradient>

          {/* Floor reflection */}
          <linearGradient id="floor-reflect" x1="50%" y1="0%" x2="50%" y2="100%">
            <stop offset="0%" stopColor="#3b82f6" stopOpacity="0.12" />
            <stop offset="100%" stopColor="#3b82f6" stopOpacity="0" />
          </linearGradient>

          <filter id="soft-glow" x="-40%" y="-40%" width="180%" height="180%">
            <feGaussianBlur stdDeviation="8" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
          <filter id="ambient-glow" x="-60%" y="-60%" width="220%" height="220%">
            <feGaussianBlur stdDeviation="18" />
          </filter>
          <filter id="edge-glow" x="-20%" y="-20%" width="140%" height="140%">
            <feGaussianBlur stdDeviation="2.5" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* ── Atmospheric ambient light behind prism ── */}
        <ellipse cx="310" cy="380" rx="200" ry="120" fill="#1e3a5f" opacity="0.18" filter="url(#ambient-glow)" />
        <ellipse cx="380" cy="320" rx="100" ry="60" fill="#3b82f6" opacity="0.07" filter="url(#ambient-glow)" />

        {/* ── Incoming beam (upper left → prism apex) ── */}
        <polygon
          points="80,120 170,220 150,228"
          fill="url(#beam-main)"
          className="animate-prism-pulse"
        />
        <line x1="80" y1="120" x2="168" y2="222" stroke="#3b82f6" strokeWidth="0.8" strokeOpacity="0.5" />

        {/* ── PRISM BODY — triangular prism, orthographic perspective ── */}
        {/* Top face (lit surface) */}
        <polygon
          points="168,222 390,170 440,260 220,318"
          fill="url(#face-top)"
          stroke="none"
        />
        {/* Top face specular shimmer */}
        <polygon
          points="168,222 390,170 440,260 220,318"
          fill="url(#specular-top)"
        />

        {/* Left face (darkest — shadow side) */}
        <polygon
          points="168,222 220,318 220,490 168,400"
          fill="url(#face-left)"
        />

        {/* Right face (angled — receives some fill light) */}
        <polygon
          points="220,318 440,260 440,435 220,490"
          fill="url(#face-right)"
        />

        {/* ── Prism edges — electric blue hairlines ── */}
        {/* Top leading edge */}
        <line x1="168" y1="222" x2="390" y2="170" stroke="url(#edge-blue)" strokeWidth="1.2" filter="url(#edge-glow)" />
        {/* Top right edge */}
        <line x1="390" y1="170" x2="440" y2="260" stroke="#3b82f6" strokeWidth="0.9" strokeOpacity="0.6" />
        {/* Top front edge */}
        <line x1="440" y1="260" x2="220" y2="318" stroke="#3b82f6" strokeWidth="0.8" strokeOpacity="0.4" />
        {/* Top back-left edge */}
        <line x1="168" y1="222" x2="220" y2="318" stroke="#3b82f6" strokeWidth="0.9" strokeOpacity="0.5" />
        {/* Vertical back-left */}
        <line x1="168" y1="222" x2="168" y2="400" stroke="url(#edge-blue)" strokeWidth="0.8" strokeOpacity="0.5" />
        {/* Vertical front-left */}
        <line x1="220" y1="318" x2="220" y2="490" stroke="#3b82f6" strokeWidth="0.7" strokeOpacity="0.4" />
        {/* Vertical front-right */}
        <line x1="440" y1="260" x2="440" y2="435" stroke="#3b82f6" strokeWidth="0.8" strokeOpacity="0.45" />
        {/* Bottom edges */}
        <line x1="168" y1="400" x2="220" y2="490" stroke="url(#edge-cyan)" strokeWidth="1.0" />
        <line x1="220" y1="490" x2="440" y2="435" stroke="url(#edge-cyan)" strokeWidth="1.0" />
        <line x1="440" y1="435" x2="168" y2="400" stroke="#22d3ee" strokeWidth="0.7" strokeOpacity="0.3" />

        {/* ── Apex specular point ── */}
        <circle cx="390" cy="170" r="2.5" fill="#60a5fa" opacity="0.9" filter="url(#soft-glow)" />
        <circle cx="390" cy="170" r="1" fill="white" opacity="0.8" />

        {/* ── Refracted beams emerging from bottom ── */}
        {/* Blue primary beam */}
        <polygon
          points="220,490 215,580 240,590"
          fill="url(#beam-main)"
          className="animate-prism-pulse"
        />
        {/* Cyan secondary */}
        <polygon
          points="300,470 340,560 310,575"
          fill="url(#beam-cyan)"
          opacity="0.7"
          className="animate-prism-pulse"
        />
        {/* Violet tertiary */}
        <polygon
          points="380,450 440,530 410,545"
          fill="url(#beam-violet)"
          opacity="0.6"
          className="animate-prism-pulse"
        />

        {/* Beam hairlines */}
        <line x1="220" y1="490" x2="225" y2="590" stroke="#3b82f6" strokeWidth="0.6" strokeOpacity="0.5" />
        <line x1="300" y1="475" x2="320" y2="572" stroke="#22d3ee" strokeWidth="0.6" strokeOpacity="0.4" />
        <line x1="390" y1="455" x2="425" y2="542" stroke="#8b5cf6" strokeWidth="0.5" strokeOpacity="0.35" />

        {/* ── Floor reflection ── */}
        <ellipse cx="310" cy="500" rx="180" ry="18" fill="url(#floor-reflect)" />

        {/* ── Fine measurement guides (editorial detail) ── */}
        <line x1="80" y1="600" x2="460" y2="600" stroke="rgba(148,163,184,0.1)" strokeWidth="0.5" />
        <line x1="80" y1="140" x2="80" y2="600" stroke="rgba(148,163,184,0.08)" strokeWidth="0.5" />
        <line x1="460" y1="140" x2="460" y2="600" stroke="rgba(148,163,184,0.08)" strokeWidth="0.5" />

        {/* ── Top-right fine dot grid ── */}
        {[500, 520, 540, 560, 580].map(x =>
          [160, 180, 200, 220, 240].map(y => (
            <circle key={`${x}-${y}`} cx={x} cy={y} r="0.8" fill="rgba(148,163,184,0.18)" />
          ))
        )}

        {/* ── Bottom-left fine dot grid ── */}
        {[90, 110, 130].map(x =>
          [480, 500, 520, 540].map(y => (
            <circle key={`bl-${x}-${y}`} cx={x} cy={y} r="0.8" fill="rgba(148,163,184,0.12)" />
          ))
        )}
      </svg>
    </div>
  );
}
