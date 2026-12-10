export function PrismArtwork({ className }: { className?: string }) {
  return (
    <div className={className} aria-hidden="true">
      <svg
        viewBox="0 0 640 680"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="h-full w-full"
        preserveAspectRatio="xMidYMid meet"
      >
        <defs>
          {/* Theme-adaptive optical prism glass faces */}
          <linearGradient id="face-top" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="var(--surface-3)" stopOpacity="0.96" />
            <stop offset="50%" stopColor="var(--surface-2)" stopOpacity="0.96" />
            <stop offset="100%" stopColor="var(--surface-1)" stopOpacity="0.98" />
          </linearGradient>
          <linearGradient id="face-left" x1="100%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="var(--surface-2)" stopOpacity="0.92" />
            <stop offset="65%" stopColor="var(--surface-1)" stopOpacity="0.98" />
            <stop offset="100%" stopColor="var(--background)" stopOpacity="1" />
          </linearGradient>
          <linearGradient id="face-right" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="var(--surface-3)" stopOpacity="0.72" />
            <stop offset="100%" stopColor="var(--surface-2)" stopOpacity="0.95" />
          </linearGradient>

          {/* Electric blue & cyan edge refraction */}
          <linearGradient id="edge-blue" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="var(--primary)" stopOpacity="0" />
            <stop offset="30%" stopColor="var(--primary)" stopOpacity="0.9" />
            <stop offset="70%" stopColor="var(--brand-cyan)" stopOpacity="0.75" />
            <stop offset="100%" stopColor="var(--primary)" stopOpacity="0" />
          </linearGradient>
          <linearGradient id="edge-cyan" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="var(--brand-cyan)" stopOpacity="0" />
            <stop offset="45%" stopColor="var(--brand-cyan)" stopOpacity="0.8" />
            <stop offset="100%" stopColor="var(--brand-cyan)" stopOpacity="0" />
          </linearGradient>

          {/* Optical beam dispersion */}
          <linearGradient id="beam-main" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="var(--primary)" stopOpacity="0" />
            <stop offset="25%" stopColor="var(--primary)" stopOpacity="0.55" />
            <stop offset="65%" stopColor="var(--brand-cyan)" stopOpacity="0.32" />
            <stop offset="100%" stopColor="var(--brand-cyan)" stopOpacity="0.06" />
          </linearGradient>
          <linearGradient id="beam-cyan" x1="0%" y1="0%" x2="100%" y2="80%">
            <stop offset="0%" stopColor="var(--brand-cyan)" stopOpacity="0.45" />
            <stop offset="100%" stopColor="var(--brand-cyan)" stopOpacity="0" />
          </linearGradient>
          <linearGradient id="beam-violet" x1="0%" y1="0%" x2="80%" y2="100%">
            <stop offset="0%" stopColor="var(--brand-violet)" stopOpacity="0.32" />
            <stop offset="100%" stopColor="var(--brand-violet)" stopOpacity="0" />
          </linearGradient>

          {/* Specular plane reflection */}
          <linearGradient id="specular-top" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="var(--primary)" stopOpacity="0" />
            <stop offset="35%" stopColor="var(--primary)" stopOpacity="0.08" />
            <stop offset="50%" stopColor="var(--brand-cyan)" stopOpacity="0.16" />
            <stop offset="65%" stopColor="var(--primary)" stopOpacity="0.08" />
            <stop offset="100%" stopColor="var(--primary)" stopOpacity="0" />
          </linearGradient>

          {/* Floor reflection */}
          <linearGradient id="floor-reflect" x1="50%" y1="0%" x2="50%" y2="100%">
            <stop offset="0%" stopColor="var(--primary)" stopOpacity="0.14" />
            <stop offset="100%" stopColor="var(--primary)" stopOpacity="0" />
          </linearGradient>

          <filter id="ambient-glow" x="-60%" y="-60%" width="220%" height="220%">
            <feGaussianBlur stdDeviation="20" />
          </filter>
          <filter id="soft-glow" x="-40%" y="-40%" width="180%" height="180%">
            <feGaussianBlur stdDeviation="6" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* Atmospheric ambient pool behind prism */}
        <ellipse
          cx="310"
          cy="370"
          rx="190"
          ry="110"
          fill="var(--primary)"
          opacity="0.12"
          filter="url(#ambient-glow)"
        />
        <ellipse
          cx="385"
          cy="315"
          rx="95"
          ry="55"
          fill="var(--brand-cyan)"
          opacity="0.08"
          filter="url(#ambient-glow)"
        />

        {/* Incoming collimated beam */}
        <polygon
          points="75,115 170,220 148,228"
          fill="url(#beam-main)"
          className="optical-prism-sweep"
        />
        <line
          x1="75"
          y1="115"
          x2="168"
          y2="222"
          stroke="var(--primary)"
          strokeWidth="1"
          strokeOpacity="0.55"
        />

        {/* Top glass face */}
        <polygon points="168,222 390,170 440,260 220,318" fill="url(#face-top)" />
        <polygon points="168,222 390,170 440,260 220,318" fill="url(#specular-top)" />

        {/* Left glass face */}
        <polygon points="168,222 220,318 220,490 168,400" fill="url(#face-left)" />

        {/* Right glass face */}
        <polygon points="220,318 440,260 440,435 220,490" fill="url(#face-right)" />

        {/* Architectural edge hairlines */}
        <line
          x1="168"
          y1="222"
          x2="390"
          y2="170"
          stroke="url(#edge-blue)"
          strokeWidth="1.5"
        />
        <line
          x1="390"
          y1="170"
          x2="440"
          y2="260"
          stroke="var(--primary)"
          strokeWidth="1"
          strokeOpacity="0.65"
        />
        <line
          x1="440"
          y1="260"
          x2="220"
          y2="318"
          stroke="var(--primary)"
          strokeWidth="1"
          strokeOpacity="0.45"
        />
        <line
          x1="168"
          y1="222"
          x2="220"
          y2="318"
          stroke="var(--primary)"
          strokeWidth="1"
          strokeOpacity="0.55"
        />
        <line
          x1="168"
          y1="222"
          x2="168"
          y2="400"
          stroke="url(#edge-blue)"
          strokeWidth="1"
          strokeOpacity="0.6"
        />
        <line
          x1="220"
          y1="318"
          x2="220"
          y2="490"
          stroke="var(--primary)"
          strokeWidth="0.9"
          strokeOpacity="0.5"
        />
        <line
          x1="440"
          y1="260"
          x2="440"
          y2="435"
          stroke="var(--primary)"
          strokeWidth="1"
          strokeOpacity="0.5"
        />
        <line
          x1="168"
          y1="400"
          x2="220"
          y2="490"
          stroke="url(#edge-cyan)"
          strokeWidth="1.2"
        />
        <line
          x1="220"
          y1="490"
          x2="440"
          y2="435"
          stroke="url(#edge-cyan)"
          strokeWidth="1.2"
        />
        <line
          x1="440"
          y1="435"
          x2="168"
          y2="400"
          stroke="var(--brand-cyan)"
          strokeWidth="0.8"
          strokeOpacity="0.35"
        />

        {/* Apex specular optical node */}
        <circle
          cx="390"
          cy="170"
          r="3"
          fill="var(--primary)"
          opacity="0.85"
          filter="url(#soft-glow)"
        />
        <circle cx="390" cy="170" r="1.2" fill="var(--brand-cyan)" opacity="0.95" />

        {/* Dispersed refraction beams */}
        <polygon
          points="220,490 215,580 242,590"
          fill="url(#beam-main)"
          className="optical-prism-sweep"
        />
        <polygon
          points="300,470 342,562 310,576"
          fill="url(#beam-cyan)"
          className="optical-prism-sweep"
        />
        <polygon
          points="380,450 440,532 410,545"
          fill="url(#beam-violet)"
          className="optical-prism-sweep"
        />

        <line
          x1="220"
          y1="490"
          x2="225"
          y2="590"
          stroke="var(--primary)"
          strokeWidth="0.8"
          strokeOpacity="0.55"
        />
        <line
          x1="300"
          y1="475"
          x2="320"
          y2="572"
          stroke="var(--brand-cyan)"
          strokeWidth="0.8"
          strokeOpacity="0.5"
        />
        <line
          x1="390"
          y1="455"
          x2="425"
          y2="542"
          stroke="var(--brand-violet)"
          strokeWidth="0.7"
          strokeOpacity="0.45"
        />

        {/* Floor reflection */}
        <ellipse cx="310" cy="502" rx="180" ry="18" fill="url(#floor-reflect)" />

        {/* Architectural drafting reticle */}
        <line
          x1="80"
          y1="600"
          x2="460"
          y2="600"
          stroke="var(--border-strong)"
          strokeOpacity="0.45"
          strokeWidth="0.7"
        />
        <line
          x1="80"
          y1="140"
          x2="80"
          y2="600"
          stroke="var(--border-strong)"
          strokeOpacity="0.35"
          strokeWidth="0.7"
        />
        <line
          x1="460"
          y1="140"
          x2="460"
          y2="600"
          stroke="var(--border-strong)"
          strokeOpacity="0.35"
          strokeWidth="0.7"
        />

        {[500, 520, 540, 560, 580].map((x) =>
          [160, 180, 200, 220, 240].map((y) => (
            <circle
              key={`${x}-${y}`}
              cx={x}
              cy={y}
              r="0.9"
              fill="var(--muted-foreground)"
              fillOpacity="0.28"
            />
          ))
        )}

        {[90, 110, 130].map((x) =>
          [480, 500, 520, 540].map((y) => (
            <circle
              key={`bl-${x}-${y}`}
              cx={x}
              cy={y}
              r="0.9"
              fill="var(--muted-foreground)"
              fillOpacity="0.22"
            />
          ))
        )}
      </svg>
    </div>
  );
}
