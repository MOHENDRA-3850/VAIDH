/**
 * VAIDH Signature Brand Identity System — "The Architectural Keystone"
 *
 * Original geometric V-based institutional emblem uniting:
 *   - Two angled architectural column blades (symmetry & legal authority)
 *   - Central recessed keystone wedge (muted sandstone/stone precision)
 *   - Fine inner negative-space axis fissure (open codex / verification axis)
 *   - Grounded diamond fulcrum node (evidence-based conclusion)
 *
 * Works crisply across 16x16 favicon, navigation, stacked hero, dark/light,
 * and monochrome print contexts.
 */

export type BrandVariant = 'emblem' | 'horizontal' | 'stacked';
export type BrandTone = 'dark' | 'light' | 'mono-dark' | 'mono-light';

interface VaidhMarkProps {
  size?: number;
  variant?: BrandVariant;
  tone?: BrandTone;
  subtitle?: string;
  animate?: boolean;
  className?: string;
}

const PALETTES: Record<
  BrandTone,
  {
    leftBlade: string;
    rightBlade: string;
    keystone: string;
    axis: string;
    fulcrum: string;
    wordmark: string;
    rule: string;
    sub: string;
  }
> = {
  dark: {
    leftBlade: '#F2EEE5',
    rightBlade: '#9CE0DC',
    keystone: '#C5A27A',
    axis: '#F2EEE5',
    fulcrum: '#C5A27A',
    wordmark: '#F2EEE5',
    rule: '#2C9E9E',
    sub: 'rgba(156, 224, 220, 0.85)',
  },
  light: {
    leftBlade: '#176B6B',
    rightBlade: '#105653',
    keystone: '#C5A27A',
    axis: '#176B6B',
    fulcrum: '#17283E',
    wordmark: '#17283E',
    rule: '#176B6B',
    sub: '#525B66',
  },
  'mono-dark': {
    leftBlade: '#17283E',
    rightBlade: '#17283E',
    keystone: '#17283E',
    axis: '#17283E',
    fulcrum: '#17283E',
    wordmark: '#17283E',
    rule: '#17283E',
    sub: '#454A50',
  },
  'mono-light': {
    leftBlade: '#F2EEE5',
    rightBlade: '#F2EEE5',
    keystone: '#F2EEE5',
    axis: '#F2EEE5',
    fulcrum: '#F2EEE5',
    wordmark: '#F2EEE5',
    rule: '#F2EEE5',
    sub: 'rgba(242, 238, 229, 0.78)',
  },
};

export function VaidhMark({
  size = 30,
  variant = 'emblem',
  tone = 'dark',
  subtitle,
  animate = false,
  className = '',
}: VaidhMarkProps) {
  const pal = PALETTES[tone];

  const emblemSvg = (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      aria-hidden="true"
      className={`vaidh-emblem-svg ${animate ? 'vaidh-emblem-reveal' : ''}`}
      style={{ flexShrink: 0 }}
    >
      {/* Left fluted architectural blade */}
      <path d="M11 11 H22.5 L30.8 39.5 L26.5 44 L14.5 16 H11 Z" fill={pal.leftBlade} />
      {/* Right fluted architectural blade */}
      <path d="M53 11 H41.5 L33.2 39.5 L37.5 44 L49.5 16 H53 Z" fill={pal.rightBlade} />
      {/* Recessed central keystone wedge */}
      <path d="M26.5 11 H37.5 L32 28.5 Z" fill={pal.keystone} />
      {/* Precision inner verification axis */}
      <rect x="31.1" y="30" width="1.8" height="12.5" fill={pal.axis} />
      {/* Grounded diamond fulcrum node */}
      <path d="M32 45.5 L36.2 50.2 L32 55 L27.8 50.2 Z" fill={pal.fulcrum} />
    </svg>
  );

  if (variant === 'emblem') {
    return emblemSvg;
  }

  if (variant === 'stacked') {
    return (
      <div
        className={`vaidh-brand-stacked ${animate ? 'vaidh-brand-reveal' : ''} ${className}`}
        style={{ display: 'inline-flex', flexDirection: 'column', alignItems: 'center', gap: 10 }}
      >
        {emblemSvg}
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 5 }}>
          <span
            className="vaidh-wordmark-text"
            style={{
              color: pal.wordmark,
              fontSize: Math.round(size * 0.48),
              letterSpacing: '0.28em',
              lineHeight: 1,
            }}
          >
            VAIDH
          </span>
          <span
            aria-hidden="true"
            style={{
              width: Math.round(size * 1.45),
              height: 1.5,
              background: pal.rule,
              display: 'block',
            }}
          />
          {subtitle && (
            <span
              className="mono"
              style={{ color: pal.sub, fontSize: 10, letterSpacing: '0.18em', textTransform: 'uppercase' }}
            >
              {subtitle}
            </span>
          )}
        </div>
      </div>
    );
  }

  return (
    <span
      className={`vaidh-brand-horizontal ${animate ? 'vaidh-brand-reveal' : ''} ${className}`}
      style={{ display: 'inline-flex', alignItems: 'center', gap: Math.max(8, Math.round(size * 0.34)) }}
    >
      {emblemSvg}
      <span style={{ display: 'inline-flex', flexDirection: 'column', lineHeight: 1 }}>
        <span
          className="vaidh-wordmark-text"
          style={{
            color: pal.wordmark,
            fontSize: Math.max(15, Math.round(size * 0.68)),
            letterSpacing: '0.22em',
          }}
        >
          VAIDH
        </span>
        {subtitle && (
          <span
            className="mono"
            style={{ color: pal.sub, fontSize: 9, letterSpacing: '0.14em', marginTop: 3 }}
          >
            {subtitle}
          </span>
        )}
      </span>
    </span>
  );
}
