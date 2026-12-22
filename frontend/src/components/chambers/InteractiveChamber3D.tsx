/**
 * Interactive 3D Point-Cloud Chamber for:
 *   - Supreme Court of India (`kind="court"`)
 *   - Lady Justice (`kind="lady"`)
 *
 * Guarantees:
 *   1. Continuous smooth automatic Y-axis rotation (no jumps, no camera glitches).
 *   2. Instant Pause/Resume control — manual drag/zoom/reset always work anytime,
 *      even while auto-rotation is active (smoothly continuing from dragged angle).
 *   3. FORWARD-ONLY particle formation: particles NEVER scatter, explode, or
 *      disintegrate while exiting or scrolling down! Exit keeps the sculpture
 *      100% intact. Every re-entry (down OR up) replays a fast, crisp forward
 *      formation (~0.92s) once via `replayTick`.
 */

import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import {
  QUALITY_PRESETS,
  QualityTier,
  detectPrefersReducedMotion,
  detectWebGLSupport,
} from '../experience/assetLoader';
import {
  buildLadyJusticeMeshGroup,
  buildSupremeCourtMeshGroup,
} from '../experience/particleGeometry';
import { sampleGroupSurface } from '../experience/particleSampling';

interface InteractiveChamber3DProps {
  kind: 'court' | 'lady';
  quality: QualityTier;
  visible: boolean;
  paused: boolean;
  replayTick: number;
  resetTick: number;
  zoomDelta: { delta: number; tick: number };
}

const VERT_SHADER = /* glsl */ `
  uniform float uTime;
  uniform float uFormation;
  uniform float uPixelRatio;
  uniform float uBaseSize;
  uniform float uReduced;

  attribute vec3 aNorm;
  attribute float aTone;
  attribute float aKind;
  attribute vec3 aSeed;

  varying float vTone;
  varying float vKind;
  varying float vLight;
  varying float vAlpha;

  float easeOutCubic(float t) {
    float x = clamp(t, 0.0, 1.0);
    return 1.0 - pow(1.0 - x, 3.0);
  }

  void main() {
    float raw = clamp(uFormation, 0.0, 1.0);
    float tMot = uReduced > 0.5 ? 0.0 : uTime;

    // Tight, refined forward wave convergence (fast, vivid, zero teleportation)
    float staggered = smoothstep(0.0, 1.0, clamp((raw - aSeed.x * 0.16) / 0.84, 0.0, 1.0));
    float t = easeOutCubic(staggered);

    // Graceful swirling arc origin surrounding the sculpture silhouette
    float ang = aSeed.x * 6.2831853 + (1.0 - t) * 1.45;
    float r = 1.65 + (aSeed.y - 0.5) * 1.45;
    vec3 origin = vec3(
      cos(ang) * r,
      (aSeed.z - 0.5) * 2.45 + sin(ang * 2.0) * 0.36,
      sin(ang) * r * 0.68
    );

    // Smooth curved convergence ribbon peaking mid-formation
    float mid = sin(t * 3.14159265);
    vec3 arc = vec3(
      -sin(ang) * 0.54 * mid,
      cos(ang * 1.5) * 0.30 * mid,
      cos(ang) * 0.42 * mid
    );

    vec3 pos = mix(origin, position, t) + arc;
    if (uReduced < 0.5) {
      pos += aNorm * sin(tMot * 0.9 + aSeed.x * 12.0) * 0.009 * t;
    }

    vec3 keyDir = normalize(vec3(0.55, 0.72, 0.62));
    vec3 rimDir = normalize(vec3(-0.72, 0.35, -0.58));
    vLight = 0.48 + max(dot(aNorm, keyDir), 0.0) * 0.54 + max(dot(aNorm, rimDir), 0.0) * 0.30;
    vTone = aTone;
    vKind = aKind;
    vAlpha = mix(0.74, 0.82 + aTone * 0.18, t);

    vec4 mvPos = modelViewMatrix * vec4(pos, 1.0);
    gl_Position = projectionMatrix * mvPos;
    float depthScale = clamp(10.0 / max(1.8, -mvPos.z), 0.62, 2.35);
    gl_PointSize = uBaseSize * uPixelRatio * depthScale * (0.86 + aSeed.y * 0.34);
  }
`;

const FRAG_SHADER = /* glsl */ `
  varying float vTone;
  varying float vKind;
  varying float vLight;
  varying float vAlpha;

  void main() {
    vec2 uv = gl_PointCoord - vec2(0.5);
    float dist = length(uv);
    if (dist > 0.5) discard;
    float core = smoothstep(0.5, 0.06, dist);
    float halo = pow(core, 1.85);

    vec3 ivory      = vec3(0.97, 0.94, 0.88);
    vec3 champagne  = vec3(0.87, 0.74, 0.49);
    vec3 peacock    = vec3(0.10, 0.56, 0.55);
    vec3 peacockLit = vec3(0.28, 0.83, 0.78);
    vec3 silver     = vec3(0.89, 0.86, 0.79);
    vec3 terracotta = vec3(0.79, 0.49, 0.36);

    vec3 col;
    if (vKind < 0.5) col = mix(champagne, ivory, clamp(vTone * 1.12, 0.0, 1.0));
    else if (vKind < 1.5) col = mix(peacock, peacockLit, clamp(vTone * 1.08, 0.0, 1.0));
    else if (vKind < 2.5) col = mix(silver, ivory, clamp(vTone * 0.72, 0.0, 1.0));
    else col = mix(terracotta, champagne, clamp(vTone * 0.68, 0.0, 1.0));

    gl_FragColor = vec4(col * clamp(vLight, 0.50, 1.38), halo * vAlpha);
  }
`;

export function InteractiveChamber3D({
  kind,
  quality,
  visible,
  paused,
  replayTick,
  resetTick,
  zoomDelta,
}: InteractiveChamber3DProps) {
  const hostRef = useRef<HTMLDivElement | null>(null);
  const [webglOk, setWebglOk] = useState(() => detectWebGLSupport());
  const visibleRef = useRef(visible);
  const pausedRef = useRef(paused);
  visibleRef.current = visible;
  pausedRef.current = paused;

  const baseYaw = kind === 'court' ? 0.14 : -0.10;
  const basePitch = kind === 'court' ? 0.10 : 0.04;
  const targetOrbitRef = useRef({ yaw: baseYaw, pitch: basePitch, zoom: 1 });
  const currentOrbitRef = useRef({ yaw: baseYaw, pitch: basePitch, zoom: 1 });

  // Internal forward-only formation state (NEVER reverses into disintegration!)
  const formationRef = useRef<number>(detectPrefersReducedMotion() ? 1.0 : 0.08);
  const lastReplayRef = useRef<number>(replayTick);

  useEffect(() => {
    if (replayTick !== lastReplayRef.current) {
      lastReplayRef.current = replayTick;
      formationRef.current = detectPrefersReducedMotion() ? 1.0 : 0.08;
    }
  }, [replayTick]);

  // Freeze/resume cleanly at the exact rendered angle (zero drift on Pause, zero back-coast on Resume!)
  useEffect(() => {
    targetOrbitRef.current.yaw = currentOrbitRef.current.yaw;
    targetOrbitRef.current.pitch = currentOrbitRef.current.pitch;
  }, [paused]);

  useEffect(() => {
    targetOrbitRef.current = { yaw: baseYaw, pitch: basePitch, zoom: 1 };
  }, [resetTick, baseYaw, basePitch]);

  useEffect(() => {
    if (zoomDelta.tick === 0) return;
    targetOrbitRef.current.zoom = Math.max(0.72, Math.min(1.42, targetOrbitRef.current.zoom + zoomDelta.delta));
  }, [zoomDelta]);

  useEffect(() => {
    const container = hostRef.current;
    if (!container) return;
    const supported = detectWebGLSupport();
    setWebglOk(supported);
    if (!supported) return;

    const preset = QUALITY_PRESETS[quality];
    const reduced = detectPrefersReducedMotion();

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: false, alpha: true, powerPreference: 'high-performance' });
    } catch {
      setWebglOk(false);
      return;
    }

    const w0 = Math.max(1, container.clientWidth);
    const h0 = Math.max(1, container.clientHeight);
    const pr = Math.min(window.devicePixelRatio || 1, preset.maxPixelRatio);
    renderer.setPixelRatio(pr);
    renderer.setSize(w0, h0);
    renderer.setClearColor(0x000000, 0);
    renderer.domElement.style.display = 'block';
    renderer.domElement.style.width = '100%';
    renderer.domElement.style.height = '100%';
    renderer.domElement.style.touchAction = 'pan-y';
    renderer.domElement.style.cursor = 'grab';
    container.innerHTML = '';
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(38, w0 / h0, 0.1, 60);

    const N = preset.particleCount;
    const group = kind === 'court' ? buildSupremeCourtMeshGroup() : buildLadyJusticeMeshGroup();
    const sampled = sampleGroupSurface(group, N, kind === 'court' ? 1001 : 2002, kind === 'court' ? 3.8 : 4.25);

    const seeds = new Float32Array(N * 3);
    let s = kind === 'court' ? 123456 : 789012;
    const nextR = () => {
      s = (s * 1664525 + 1013904223) >>> 0;
      return s / 4294967296;
    };
    for (let i = 0; i < N * 3; i++) seeds[i] = nextR();

    const geom = new THREE.BufferGeometry();
    geom.setAttribute('position', new THREE.BufferAttribute(sampled.positions, 3));
    geom.setAttribute('aNorm', new THREE.BufferAttribute(sampled.normals, 3));
    geom.setAttribute('aTone', new THREE.BufferAttribute(sampled.tones, 1));
    geom.setAttribute('aKind', new THREE.BufferAttribute(sampled.colorKinds, 1));
    geom.setAttribute('aSeed', new THREE.BufferAttribute(seeds, 3));

    const mat = new THREE.ShaderMaterial({
      uniforms: {
        uTime: { value: 0 },
        uFormation: { value: reduced ? 1.0 : formationRef.current },
        uPixelRatio: { value: pr },
        uBaseSize: { value: preset.pointSize * (kind === 'court' ? 1.0 : 1.02) },
        uReduced: { value: reduced ? 1.0 : 0.0 },
      },
      vertexShader: VERT_SHADER,
      fragmentShader: FRAG_SHADER,
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    });

    const pts = new THREE.Points(geom, mat);
    pts.frustumCulled = false;
    scene.add(pts);

    let dragging = false;
    let lx = 0;
    let ly = 0;
    const cvs = renderer.domElement;

    const onDown = (e: PointerEvent) => {
      dragging = true;
      lx = e.clientX;
      ly = e.clientY;
      cvs.style.cursor = 'grabbing';
      try { cvs.setPointerCapture(e.pointerId); } catch {}
    };
    const onMove = (e: PointerEvent) => {
      if (!dragging) return;
      const dx = e.clientX - lx;
      const dy = e.clientY - ly;
      lx = e.clientX;
      ly = e.clientY;
      targetOrbitRef.current.yaw -= dx * 0.0085;
      targetOrbitRef.current.pitch = Math.max(-0.42, Math.min(0.55, targetOrbitRef.current.pitch + dy * 0.0065));
    };
    const onUp = () => {
      dragging = false;
      cvs.style.cursor = 'grab';
    };

    cvs.addEventListener('pointerdown', onDown);
    window.addEventListener('pointermove', onMove, { passive: true });
    window.addEventListener('pointerup', onUp);
    window.addEventListener('pointercancel', onUp);

    const onResize = () => {
      if (!container) return;
      const w = Math.max(1, container.clientWidth);
      const h = Math.max(1, container.clientHeight);
      const pRatio = Math.min(window.devicePixelRatio || 1, preset.maxPixelRatio);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setPixelRatio(pRatio);
      renderer.setSize(w, h);
      mat.uniforms.uPixelRatio.value = pRatio;
    };
    const ro = new ResizeObserver(onResize);
    ro.observe(container);

    let rafId = 0;
    let clock = 0;
    let lastTs = performance.now();
    // Smooth continuous Y-axis rotation speeds (rad/s) — gentle architectural showcase
    const autoYawSpeed = kind === 'court' ? 0.24 : 0.29;

    const renderOnce = () => {
      const aspect = camera.aspect;
      const baseDist = (kind === 'court' ? 8.8 : 7.6) * (aspect < 0.85 ? 1.48 : 1.0);
      const dist = Math.max(4.4, Math.min(16.0, baseDist * currentOrbitRef.current.zoom));
      const { yaw, pitch } = currentOrbitRef.current;
      const cp = Math.cos(pitch);
      camera.position.set(Math.sin(yaw) * cp * dist, Math.sin(pitch) * dist + 0.15, Math.cos(yaw) * cp * dist);
      camera.lookAt(0, kind === 'court' ? -0.1 : 0.02, 0);
      mat.uniforms.uFormation.value = reduced ? 1.0 : formationRef.current;
      mat.uniforms.uTime.value = clock;
      renderer.render(scene, camera);
    };

    const tick = (ts: number) => {
      rafId = requestAnimationFrame(tick);
      const dt = Math.min(0.05, Math.max(0.001, (ts - lastTs) / 1000));
      lastTs = ts;

      if (!visibleRef.current) return;

      // Fast, crisp forward-only assembly (~0.88s from 0.08 -> 1.00). Never decreases!
      if (!reduced && formationRef.current < 1.0) {
        formationRef.current = Math.min(1.0, formationRef.current + dt * 1.06);
      }

      if (!reduced && !pausedRef.current) {
        clock += dt;
        // Seamless continuous Y-axis orbit integrated directly into targetOrbitRef
        // so manual dragging takes over smoothly from any angle with zero jump!
        if (!dragging) {
          targetOrbitRef.current.yaw += dt * autoYawSpeed;
        }
      }

      const c = currentOrbitRef.current;
      const t = targetOrbitRef.current;
      const damp = dragging ? 0.24 : 0.11;
      c.yaw += (t.yaw - c.yaw) * damp;
      c.pitch += (t.pitch - c.pitch) * damp;
      c.zoom += (t.zoom - c.zoom) * damp;

      renderOnce();
    };

    const wAny = window as unknown as Record<string, unknown>;
    wAny[`__vaidhChamberSnap_${kind}`] = (f: number, yaw?: number, pitch?: number, zoom?: number) => {
      const clamped = Math.max(0, Math.min(1, f));
      formationRef.current = clamped;
      if (yaw !== undefined) {
        targetOrbitRef.current.yaw = yaw;
        currentOrbitRef.current.yaw = yaw;
      }
      if (pitch !== undefined) {
        targetOrbitRef.current.pitch = pitch;
        currentOrbitRef.current.pitch = pitch;
      }
      if (zoom !== undefined) {
        targetOrbitRef.current.zoom = zoom;
        currentOrbitRef.current.zoom = zoom;
      }
      renderOnce();
    };
    wAny[`__vaidhChamberState_${kind}`] = () => ({
      formation: Number(formationRef.current.toFixed(4)),
      yaw: Number(currentOrbitRef.current.yaw.toFixed(4)),
      pitch: Number(currentOrbitRef.current.pitch.toFixed(4)),
      paused: pausedRef.current,
    });

    renderOnce();
    rafId = requestAnimationFrame(tick);

    return () => {
      cancelAnimationFrame(rafId);
      ro.disconnect();
      cvs.removeEventListener('pointerdown', onDown);
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
      window.removeEventListener('pointercancel', onUp);
      geom.dispose();
      mat.dispose();
      renderer.dispose();
      delete wAny[`__vaidhChamberSnap_${kind}`];
      delete wAny[`__vaidhChamberState_${kind}`];
    };
  }, [kind, quality]);

  if (!webglOk) {
    return (
      <img
        src={
          kind === 'court'
            ? '/assets/courts/supreme-court-hero-cropped.webp'
            : '/assets/justice/lady-justice-detail.webp'
        }
        alt={kind === 'court' ? 'Supreme Court of India' : 'Lady Justice sculpture'}
        style={{ width: '100%', height: '100%', objectFit: 'cover', borderRadius: 12, opacity: 0.78 }}
      />
    );
  }

  return (
    <div
      ref={hostRef}
      className="interactive-chamber-host"
      aria-label={
        kind === 'court'
          ? 'Interactive rotating 3D Supreme Court of India point-cloud sculpture — drag to rotate'
          : 'Interactive rotating 3D Lady Justice point-cloud sculpture — drag to rotate'
      }
    />
  );
}
