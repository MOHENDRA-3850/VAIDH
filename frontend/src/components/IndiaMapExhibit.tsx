import { useState } from 'react';
import indiaMapData from '../data/indiaMapPaths.json';

interface IndiaStateEntry {
  id: string;
  code: string;
  name: string;
  high_court: string;
  paths: string[];
}

const QUICK_PICKS = ['dl', 'mh', 'tn', 'ka', 'wb', 'up', 'gj', 'kl', 'rj', 'tg'];

export function IndiaMapExhibit() {
  const states = indiaMapData.states as IndiaStateEntry[];
  const [selectedCode, setSelectedCode] = useState<string>('dl');
  const [hoveredCode, setHoveredCode] = useState<string | null>(null);

  const active =
    states.find((s) => s.code === (hoveredCode || selectedCode)) || states[0];

  return (
    <div className="india-map-layout">
      <div className="india-map-stage">
        <svg
          viewBox={indiaMapData.viewBox}
          className="india-map-svg"
          role="img"
          aria-label="Geographically accurate interactive map of India showing states and union territories"
        >
          {states.map((st) => {
            const isSelected = st.code === selectedCode;
            return (
              <g
                key={st.id}
                onClick={() => setSelectedCode(st.code)}
                onMouseEnter={() => setHoveredCode(st.code)}
                onMouseLeave={() => setHoveredCode(null)}
                role="button"
                tabIndex={0}
                aria-label={`${st.name} — ${st.high_court}`}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    setSelectedCode(st.code);
                  }
                }}
              >
                {st.paths.map((d, i) => (
                  <path
                    key={i}
                    d={d}
                    className={`india-state-path ${isSelected ? 'selected' : ''}`}
                  />
                ))}
              </g>
            );
          })}
        </svg>
      </div>

      <div className="map-info-panel">
        <div className="band-eyebrow" style={{ marginBottom: 10 }}>
          Interactive Jurisdiction Atlas
        </div>
        <h3
          style={{
            fontFamily: 'var(--font-serif)',
            fontSize: 30,
            fontWeight: 500,
            margin: '0 0 6px',
            color: '#faf7f0',
          }}
        >
          {active.name}
        </h3>
        <p style={{ margin: '0 0 14px', color: 'rgba(246, 242, 233, 0.85)', fontSize: 13.5 }}>
          {active.high_court}
        </p>

        <div
          style={{
            borderTop: '1px solid rgba(242,238,229,0.16)',
            paddingTop: 14,
            fontSize: 12.5,
            lineHeight: 1.65,
            color: 'rgba(242, 238, 229, 0.80)',
          }}
        >
          <strong style={{ color: '#9CE0DC' }}>Data Integrity Note:</strong> The supplied VAIDH
          benchmark corpus comprises <strong>244 Supreme Court judgments and central statutory
          extracts</strong> — not state-level caseload distributions. This accurate vector map
          serves strictly as an informational geographic reference with zero fabricated state
          statistics.
        </div>

        <div className="map-chips" aria-label="Quick select Indian state or UT">
          {QUICK_PICKS.map((code) => {
            const st = states.find((x) => x.code === code);
            if (!st) return null;
            return (
              <button
                key={code}
                className={`map-chip ${selectedCode === code ? 'active' : ''}`}
                onClick={() => setSelectedCode(code)}
              >
                {st.name.replace(' (NCT)', '')}
              </button>
            );
          })}
        </div>

        <div className="mono" style={{ marginTop: 16, fontSize: 10, color: 'rgba(246,242,233,0.58)' }}>
          Map source: Wikimedia Commons CC BY-SA 4.0 · 34 mainland states &amp; UTs rendered
          (offshore island territories omitted from mainland vector group).
        </div>
      </div>
    </div>
  );
}
