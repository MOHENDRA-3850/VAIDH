/**
 * Refined Ashoka Stambh (Sarnath Lion Capital) corner heritage insignia.
 *
 * Uses the verified clean Public Domain Wikimedia Commons point cloud
 * (`/assets/data/ashoka_2d_points.bin` — motto and government wording excluded)
 * rendered onto a crisp HiDPI canvas in brushed ivory & subtle champagne tones
 * inside a restrained architectural medallion. Browser-cached with Chamber 1 so
 * zero extra network payload is downloaded.
 */

import { useEffect, useRef, useState } from 'react';

export function AshokaCornerEmblem() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let alive = true;
    const canvas = canvasRef.current;
    if (!canvas) return;

    fetch('/assets/data/ashoka_2d_points.bin')
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.arrayBuffer();
      })
      .then((buf) => {
        if (!alive || !canvasRef.current) return;
        const c = canvasRef.current;
        const ctx = c.getContext('2d', { alpha: true });
        if (!ctx) return;

        const w = 44;
        const h = 58;
        const dpr = Math.min(window.devicePixelRatio || 1, 2.5);
        c.width = Math.round(w * dpr);
        c.height = Math.round(h * dpr);
        c.style.width = `${w}px`;
        c.style.height = `${h}px`;
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.clearRect(0, 0, w, h);

        const pts = new Float32Array(buf);
        const total = Math.floor(pts.length / 4);
        const scale = (h * 0.88) / 4.15;
        const cx = w * 0.5;
        const cy = h * 0.51;

        // Sample cleanly at step=3 (~15.3k points) for crisp medallion density
        for (let i = 0; i < total; i += 3) {
          const b = i * 4;
          const wx = pts[b];
          const wy = pts[b + 1];
          const tone = pts[b + 2];
          const kind = pts[b + 3];

          const px = cx + wx * scale;
          const py = cy - wy * scale;
          const alpha = Math.min(1, 0.58 + tone * 0.42);

          if (kind > 1.5) {
            ctx.fillStyle = `rgba(248, 241, 224, ${alpha.toFixed(3)})`; // Bright Ivory Chakra
          } else if (kind > 0.5 || tone > 0.62) {
            ctx.fillStyle = `rgba(224, 194, 132, ${alpha.toFixed(3)})`; // Brushed Champagne highlight
          } else {
            ctx.fillStyle = `rgba(244, 236, 218, ${(alpha * 0.92).toFixed(3)})`; // Warm Ivory core
          }

          const sz = 0.62 + tone * 0.28;
          ctx.fillRect(px - sz * 0.5, py - sz * 0.5, sz, sz);
        }
      })
      .catch(() => {
        if (alive) setFailed(true);
      });

    return () => {
      alive = false;
    };
  }, []);

  return (
    <div
      className="ashoka-corner-insignia"
      role="img"
      aria-label="Ashoka Lion Capital heritage insignia"
      title="Sarnath Lion Capital · Heritage Insignia"
    >
      <div className="ashoka-corner-frame">
        {failed ? (
          <img
            src="/assets/heritage/ashoka-lion-capital-framed.webp"
            alt="Sarnath Lion Capital"
            className="ashoka-corner-fallback"
          />
        ) : (
          <canvas ref={canvasRef} className="ashoka-corner-canvas" aria-hidden="true" />
        )}
      </div>
    </div>
  );
}
