/**
 * Tasteful miniature crossed Indian national flags (Tiranga) with accurate
 * Saffron (#FF9933), White (#FFFFFF), India Green (#138808), and 24-spoke
 * Navy Ashoka Chakra (#000080), rendered with a subtle, smooth waving animation.
 * Respects prefers-reduced-motion automatically.
 */

function AshokaChakraMini({ cx, cy, r }: { cx: number; cy: number; r: number }) {
  const spokes = Array.from({ length: 12 }, (_, i) => (i * Math.PI) / 12);
  return (
    <g>
      <circle cx={cx} cy={cy} r={r} fill="none" stroke="#000080" strokeWidth="0.65" />
      <circle cx={cx} cy={cy} r={r * 0.22} fill="#000080" />
      {spokes.map((ang, i) => (
        <line
          key={i}
          x1={cx - Math.cos(ang) * r}
          y1={cy - Math.sin(ang) * r}
          x2={cx + Math.cos(ang) * r}
          y2={cy + Math.sin(ang) * r}
          stroke="#000080"
          strokeWidth="0.32"
        />
      ))}
    </g>
  );
}

export function CrossedIndiaFlags() {
  return (
    <div
      className="crossed-flags-badge"
      role="img"
      aria-label="Two small crossed Indian national flags"
      title="India"
    >
      <svg viewBox="0 0 88 54" width="66" height="40" aria-hidden="true">
        {/* Right-leaning flagpole (behind) */}
        <line x1="28" y1="49" x2="58" y2="9" stroke="#C5A27A" strokeWidth="1.9" strokeLinecap="round" />
        <circle cx="58.6" cy="8.2" r="1.7" fill="#E3C7A1" />

        {/* Right flag waving gently */}
        <g className="flag-cloth-right">
          <g transform="translate(56, 11) rotate(36)">
            <rect x="0" y="0" width="24" height="5.3" fill="#FF9933" rx="0.3" />
            <rect x="0" y="5.3" width="24" height="5.4" fill="#FFFFFF" />
            <rect x="0" y="10.7" width="24" height="5.3" fill="#138808" rx="0.3" />
            <AshokaChakraMini cx={12} cy={8} r={2.25} />
          </g>
        </g>

        {/* Left-leaning flagpole (front) */}
        <line x1="60" y1="49" x2="30" y2="9" stroke="#C5A27A" strokeWidth="1.9" strokeLinecap="round" />
        <circle cx="29.4" cy="8.2" r="1.7" fill="#E3C7A1" />

        {/* Left flag waving gently */}
        <g className="flag-cloth-left">
          <g transform="translate(32, 11) rotate(-36) scale(-1, 1)">
            <rect x="0" y="0" width="24" height="5.3" fill="#FF9933" rx="0.3" />
            <rect x="0" y="5.3" width="24" height="5.4" fill="#FFFFFF" />
            <rect x="0" y="10.7" width="24" height="5.3" fill="#138808" rx="0.3" />
            <AshokaChakraMini cx={12} cy={8} r={2.25} />
          </g>
        </g>

        {/* Subtle brass cross clasp */}
        <circle cx="44" cy="28" r="2.2" fill="#C5A27A" stroke="#111C2D" strokeWidth="0.6" />
      </svg>
    </div>
  );
}
