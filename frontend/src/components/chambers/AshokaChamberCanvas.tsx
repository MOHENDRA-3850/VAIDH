/**
 * Chamber 1 — Exact 2D Dot-Art Ashoka Lion Capital (HiDPI Canvas2D).
 *
 * CRITICAL HERITAGE RULES:
 *   - Loads clean Public Domain Wikimedia Commons point cloud (ashoka_2d_points.bin),
 *     strictly excluding "Satyameva Jayate", "Government of India" text, and watermarks.
 *   - NEVER crumbles, explodes, disintegrates, or morphs into another object.
 *   - Begins from a calm, intentional soft emergence (zero random scattered field)
 *     and remains 100% intact once formed.
 *   - Respects prefers-reduced-motion & pauses subtle shimmer when scrolled off-screen.
 */

import { useEffect, useRef, useState } from 'react';
import { detectPrefersReducedMotion } from '../experience/assetLoader';

interface AshokaChamberCanvasProps {
  visible: boolean;
  paused: boolean;
  lowPower?: boolean;
  onLoaded?: () => void;
}

export function AshokaChamberCanvas({
  visible,
  paused,
  lowPower = false,
  onLoaded,
}: AshokaChamberCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const dataRef = useRef<Float32Array | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [err, setErr] = useState(false);
  const visibleRef = useRef(visible);
  const pausedRef = useRef(paused);
  visibleRef.current = visible;
  pausedRef.current = paused;

  useEffect(() => {
    let alive = true;
    fetch('/assets/data/ashoka_2d_points.bin')
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.arrayBuffer();
      })
      .then((buf) => {
        if (!alive) return;
        dataRef.current = new Float32Array(buf);
        setLoaded(true);
        (window as unknown as Record<string, unknown>).__vaidhAshokaChamberLoaded = true;
        onLoaded?.();
      })
      .catch(() => {
        if (alive) setErr(true);
      });
    return () => {
      alive = false;
    };
  }, [onLoaded]);

  useEffect(() => {
    if (!loaded || !canvasRef.current || !dataRef.current) return;
    const canvas = canvasRef.current;
    const ctx = canvas.getContext('2d', { alpha: true });
    if (!ctx) return;

    const pts = dataRef.current;
    const totalPts = Math.floor(pts.length / 4);
    const step = lowPower ? 2 : 1; // 23k on mobile/low-power, full 46k on desktop!
    const reduced = detectPrefersReducedMotion();

    // Respectful calm emergence progress (0 -> 1 ONCE; never reverses into disintegration!)
    let reveal = reduced ? 1.0 : 0.0;
    let clock = 0;
    let lastTs = performance.now();
    let rafId = 0;

    const resize = () => {
      const parent = canvas.parentElement;
      if (!parent) return;
      const dpr = Math.min(window.devicePixelRatio || 1, lowPower ? 1.5 : 2);
      const w = Math.max(1, parent.clientWidth);
      const h = Math.max(1, parent.clientHeight);
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      canvas.style.width = `${w}px`;
      canvas.style.height = `${h}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();
    const ro = new ResizeObserver(resize);
    if (canvas.parentElement) ro.observe(canvas.parentElement);

    const draw = (t: number, r: number) => {
      const w = canvas.clientWidth;
      const h = canvas.clientHeight;
      if (w < 2 || h < 2) return;
      ctx.clearRect(0, 0, w, h);

      // Fit full Lion Capital crisply inside container with breathing margin
      const drawHeight = Math.min(h * 0.88, w * 1.18);
      const scale = drawHeight / 4.15;
      const cx = w * 0.5;
      const cy = h * 0.5;
      const dotBase = Math.max(0.75, Math.min(1.55, drawHeight / 430));

      // Calm top-to-bottom soft emergence wave — ZERO random explosion or scattering!
      const easedReveal = 1 - Math.pow(1 - Math.min(1, r), 3);

      for (let i = 0; i < totalPts; i += step) {
        const b = i * 4;
        const wx = pts[b];
        const wy = pts[b + 1];
        const tone = pts[b + 2];
        const kind = pts[b + 3];

        // Gentle deterministic vertical illumination arrival (coordinates NEVER scatter!)
        const normY = (wy + 2.08) / 4.16; // 0 bottom -> 1 top
        const localAlpha =
          easedReveal >= 0.999
            ? 1.0
            : Math.max(0, Math.min(1, (easedReveal * 1.35 - (1 - normY) * 0.35)));
        if (localAlpha < 0.02) continue;

        const px = cx + wx * scale;
        const py = cy - wy * scale;

        // Subtle serene luminance breath without moving any emblem dot
        const glint = reduced || pausedRef.current ? 1.0 : 0.9 + 0.1 * Math.sin(t * 0.9 + wx * 1.6 + wy * 0.8);
        const alpha = localAlpha * Math.min(1, (0.58 + tone * 0.36) * glint);

        if (kind < 0.5) {
          // Warm Ivory blended with subtle Champagne luminance on sculpted highlights
          if (tone > 0.72) {
            ctx.fillStyle = `rgba(232, 204, 146, ${alpha.toFixed(3)})`; // Subtle Champagne Crest
          } else {
            ctx.fillStyle = `rgba(246, 241, 229, ${alpha.toFixed(3)})`; // Warm Ivory
          }
        } else if (kind < 1.5) {
          ctx.fillStyle = `rgba(70, 198, 190, ${alpha.toFixed(3)})`; // Luminous Peacock Teal
        } else {
          ctx.fillStyle = `rgba(238, 224, 192, ${alpha.toFixed(3)})`; // Brushed Ivory-Champagne Chakra
        }

        const sz = dotBase * (0.85 + tone * 0.38);
        ctx.fillRect(px - sz * 0.5, py - sz * 0.5, sz, sz);
      }
    };

    const tick = (ts: number) => {
      rafId = requestAnimationFrame(tick);
      const dt = Math.min(0.05, Math.max(0.001, (ts - lastTs) / 1000));
      lastTs = ts;

      if (reveal < 1.0) {
        reveal = Math.min(1.0, reveal + dt * 0.85);
      }

      if (!visibleRef.current && reveal >= 1.0) return; // idle GPU/CPU when covered by next chamber!
      if (!pausedRef.current && !reduced) clock += dt;
      draw(clock, reveal);
    };

    // Deterministic QA snap hook (keeps emblem intact at 100% reveal)
    (window as unknown as Record<string, unknown>).__vaidhSnapAshokaChamber = (r = 1.0) => {
      reveal = Math.max(0, Math.min(1, r));
      draw(0, reveal);
    };

    draw(0, reveal);
    rafId = requestAnimationFrame(tick);

    return () => {
      cancelAnimationFrame(rafId);
      ro.disconnect();
      delete (window as unknown as Record<string, unknown>).__vaidhSnapAshokaChamber;
    };
  }, [loaded, lowPower]);

  if (err) {
    return (
      <img
        src="/assets/heritage/ashoka-lion-capital-framed.webp"
        alt="Sarnath Lion Capital of Ashoka"
        style={{ width: '100%', height: '100%', objectFit: 'contain' }}
      />
    );
  }

  return (
    <canvas
      ref={canvasRef}
      className="ashoka-chamber-canvas"
      role="img"
      aria-label="Detailed 2D point-cloud heritage illustration of the Sarnath Lion Capital of Ashoka"
    />
  );
}
