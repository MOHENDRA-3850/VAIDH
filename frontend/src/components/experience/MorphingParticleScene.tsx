/**
 * Persistent single-canvas GPU particle experience featuring:
 *   - Clean deliberate architectural initial ring (zero stray corner dots)
 *   - Glitch-free spatially coherent single-pass morphing
 *   - Interactive damped mouse-drag & touch-drag orbit on Supreme Court & Lady Justice
 *   - Exact un-rotated 2D dot-art Ashoka Lion Capital loaded from clean PD SVG sample
 *   - Seamless reset when scrolling away so user drag & scroll never conflict
 */

import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import {
  QUALITY_PRESETS,
  QualityTier,
  detectPrefersReducedMotion,
  detectWebGLSupport,
} from './assetLoader';
import {
  buildLadyJusticeMeshGroup,
  buildSupremeCourtMeshGroup,
  buildVaidhIdentityMeshGroup,
} from './particleGeometry';
import {
  loadAshoka2DPoints,
  sampleGroupSurface,
} from './particleSampling';
import {
  PARTICLE_FRAGMENT_SHADER,
  PARTICLE_VERTEX_SHADER,
} from './particleMorphShader';
import {
  OrbitState,
  computeCameraState,
  isInteractiveOrbitStage,
} from './cameraController';

interface MorphingParticleSceneProps {
  progressRef: React.MutableRefObject<number>;
  quality: QualityTier;
  paused: boolean;
  orbitResetTick: number;
  orbitZoomDelta: { delta: number; tick: number };
  onInteractiveChange?: (interactive: boolean) => void;
  onWebGLFallback?: (isFallback: boolean) => void;
}

export function MorphingParticleScene({
  progressRef,
  quality,
  paused,
  orbitResetTick,
  orbitZoomDelta,
  onInteractiveChange,
  onWebGLFallback,
}: MorphingParticleSceneProps) {
  const hostRef = useRef<HTMLDivElement | null>(null);
  const [webglOk, setWebglOk] = useState<boolean>(() => detectWebGLSupport());
  const pausedRef = useRef(paused);
  pausedRef.current = paused;

  const targetOrbitRef = useRef<OrbitState>({ yaw: 0, pitch: 0, zoom: 1 });
  const currentOrbitRef = useRef<OrbitState>({ yaw: 0, pitch: 0, zoom: 1 });

  useEffect(() => {
    targetOrbitRef.current = { yaw: 0, pitch: 0, zoom: 1 };
  }, [orbitResetTick]);

  useEffect(() => {
    if (orbitZoomDelta.tick === 0) return;
    targetOrbitRef.current.zoom = Math.max(
      0.72,
      Math.min(1.42, targetOrbitRef.current.zoom + orbitZoomDelta.delta)
    );
  }, [orbitZoomDelta]);

  useEffect(() => {
    const container = hostRef.current;
    if (!container) return;

    const supported = detectWebGLSupport();
    setWebglOk(supported);
    onWebGLFallback?.(!supported);
    if (!supported) return;

    const preset = QUALITY_PRESETS[quality];
    const reducedMotion = detectPrefersReducedMotion();

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: false,
        alpha: true,
        powerPreference: 'high-performance',
      });
    } catch {
      setWebglOk(false);
      onWebGLFallback?.(true);
      return;
    }

    const width = Math.max(1, container.clientWidth);
    const height = Math.max(1, container.clientHeight);
    const pixelRatio = Math.min(window.devicePixelRatio || 1, preset.maxPixelRatio);
    renderer.setPixelRatio(pixelRatio);
    renderer.setSize(width, height);
    renderer.setClearColor(0x000000, 0);
    renderer.domElement.setAttribute('aria-hidden', 'true');
    renderer.domElement.style.display = 'block';
    renderer.domElement.style.width = '100%';
    renderer.domElement.style.height = '100%';
    renderer.domElement.style.touchAction = 'pan-y'; // preserve normal mobile page scrolling!
    container.innerHTML = '';
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(40, width / height, 0.1, 80);

    const N = preset.particleCount;
    const courtData = sampleGroupSurface(buildSupremeCourtMeshGroup(), N, 1001, 3.85);
    const ladyData = sampleGroupSurface(buildLadyJusticeMeshGroup(), N, 2002, 4.15);
    const vaidhData = sampleGroupSurface(buildVaidhIdentityMeshGroup(), N, 4004, 3.65);

    // Initialize Ashoka buffer cleanly with flat VAIDH-scaled fallback while async binary loads
    const ashokaPosArr = new Float32Array(vaidhData.positions);
    const ashokaNormArr = new Float32Array(N * 3);
    for (let i = 0; i < N; i++) ashokaNormArr[i * 3 + 2] = 1;

    const packedTones = new Float32Array(N * 4);
    const packedKinds = new Float32Array(N * 4);
    for (let i = 0; i < N; i++) {
      const i4 = i * 4;
      packedTones[i4] = courtData.tones[i];
      packedTones[i4 + 1] = ladyData.tones[i];
      packedTones[i4 + 2] = 0.8;
      packedTones[i4 + 3] = vaidhData.tones[i];
      packedKinds[i4] = courtData.colorKinds[i];
      packedKinds[i4 + 1] = ladyData.colorKinds[i];
      packedKinds[i4 + 2] = 1.0;
      packedKinds[i4 + 3] = vaidhData.colorKinds[i];
    }

    const seeds = new Float32Array(N * 3);
    let s = 424242;
    const nextRand = () => {
      s = (s * 1664525 + 1013904223) >>> 0;
      return s / 4294967296;
    };
    for (let i = 0; i < N * 3; i++) seeds[i] = nextRand();

    const geom = new THREE.BufferGeometry();
    geom.setAttribute('position', new THREE.BufferAttribute(courtData.positions, 3));
    geom.setAttribute('aLadyPos', new THREE.BufferAttribute(ladyData.positions, 3));
    const ashokaPosAttr = new THREE.BufferAttribute(ashokaPosArr, 3);
    geom.setAttribute('aAshokaPos', ashokaPosAttr);
    geom.setAttribute('aVaidhPos', new THREE.BufferAttribute(vaidhData.positions, 3));

    geom.setAttribute('aCourtNorm', new THREE.BufferAttribute(courtData.normals, 3));
    geom.setAttribute('aLadyNorm', new THREE.BufferAttribute(ladyData.normals, 3));
    geom.setAttribute('aAshokaNorm', new THREE.BufferAttribute(ashokaNormArr, 3));
    geom.setAttribute('aVaidhNorm', new THREE.BufferAttribute(vaidhData.normals, 3));

    const tonesAttr = new THREE.BufferAttribute(packedTones, 4);
    const kindsAttr = new THREE.BufferAttribute(packedKinds, 4);
    geom.setAttribute('aTones', tonesAttr);
    geom.setAttribute('aKinds', kindsAttr);
    geom.setAttribute('aSeed', new THREE.BufferAttribute(seeds, 3));

    let cancelled = false;
    loadAshoka2DPoints(N)
      .then((ashoka2D) => {
        if (cancelled) return;
        ashokaPosArr.set(ashoka2D.positions);
        ashokaPosAttr.needsUpdate = true;
        for (let i = 0; i < N; i++) {
          packedTones[i * 4 + 2] = ashoka2D.tones[i];
          packedKinds[i * 4 + 2] = ashoka2D.colorKinds[i];
        }
        tonesAttr.needsUpdate = true;
        kindsAttr.needsUpdate = true;
        (window as unknown as Record<string, unknown>).__vaidhAshokaLoaded = true;
      })
      .catch((err) => {
        console.warn('Could not load ashoka_2d_points.bin:', err);
      });

    const mat = new THREE.ShaderMaterial({
      uniforms: {
        uTime: { value: 0 },
        uProgress: { value: progressRef.current },
        uPixelRatio: { value: pixelRatio },
        uBaseSize: { value: preset.pointSize },
        uReducedMotion: { value: reducedMotion ? 1.0 : 0.0 },
        uMobile: { value: width < 640 ? 1.0 : 0.0 },
      },
      vertexShader: PARTICLE_VERTEX_SHADER,
      fragmentShader: PARTICLE_FRAGMENT_SHADER,
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    });

    const points = new THREE.Points(geom, mat);
    points.frustumCulled = false;
    scene.add(points);

    // Interactive orbit pointer drag (enabled ONLY during Supreme Court & Lady Justice holds!)
    let dragging = false;
    let lastX = 0;
    let lastY = 0;
    let lastInteractive = false;

    const onPointerDown = (e: PointerEvent) => {
      if (!isInteractiveOrbitStage(progressRef.current)) return;
      dragging = true;
      lastX = e.clientX;
      lastY = e.clientY;
      renderer.domElement.style.cursor = 'grabbing';
      try { renderer.domElement.setPointerCapture(e.pointerId); } catch {}
    };

    const onPointerMove = (e: PointerEvent) => {
      if (!dragging) return;
      if (!isInteractiveOrbitStage(progressRef.current)) {
        dragging = false;
        return;
      }
      const dx = e.clientX - lastX;
      const dy = e.clientY - lastY;
      lastX = e.clientX;
      lastY = e.clientY;
      targetOrbitRef.current.yaw -= dx * 0.0085;
      targetOrbitRef.current.pitch = Math.max(
        -0.46,
        Math.min(0.58, targetOrbitRef.current.pitch + dy * 0.0065)
      );
    };

    const onPointerUp = () => {
      dragging = false;
      renderer.domElement.style.cursor = isInteractiveOrbitStage(progressRef.current) ? 'grab' : 'default';
    };

    const cvs = renderer.domElement;
    cvs.addEventListener('pointerdown', onPointerDown);
    window.addEventListener('pointermove', onPointerMove, { passive: true });
    window.addEventListener('pointerup', onPointerUp);
    window.addEventListener('pointercancel', onPointerUp);

    const onResize = () => {
      if (!container) return;
      const w = Math.max(1, container.clientWidth);
      const h = Math.max(1, container.clientHeight);
      const pr = Math.min(window.devicePixelRatio || 1, preset.maxPixelRatio);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setPixelRatio(pr);
      renderer.setSize(w, h);
      mat.uniforms.uPixelRatio.value = pr;
      mat.uniforms.uMobile.value = w < 640 ? 1.0 : 0.0;
    };
    const ro = new ResizeObserver(onResize);
    ro.observe(container);

    let rafId = 0;
    let clockTime = 0;
    let lastTs = performance.now();
    let smoothedP = progressRef.current;

    const renderFrame = (ts: number) => {
      rafId = requestAnimationFrame(renderFrame);
      const dt = Math.min(0.05, Math.max(0.001, (ts - lastTs) / 1000));
      lastTs = ts;

      if (!pausedRef.current && !reducedMotion) {
        clockTime += dt;
      }

      const targetP = progressRef.current;
      smoothedP = reducedMotion ? targetP : smoothedP + (targetP - smoothedP) * 0.16;

      const interactive = isInteractiveOrbitStage(smoothedP);
      if (interactive !== lastInteractive) {
        lastInteractive = interactive;
        onInteractiveChange?.(interactive);
        cvs.style.cursor = interactive ? 'grab' : 'default';
        if (!interactive) {
          // Smoothly return camera to neutral framing when leaving interactive hold!
          targetOrbitRef.current = { yaw: 0, pitch: 0, zoom: 1 };
        }
      }

      // Damped inertia orbit smoothing
      const cur = currentOrbitRef.current;
      const tgt = targetOrbitRef.current;
      cur.yaw += (tgt.yaw - cur.yaw) * 0.12;
      cur.pitch += (tgt.pitch - cur.pitch) * 0.12;
      cur.zoom += (tgt.zoom - cur.zoom) * 0.12;

      mat.uniforms.uTime.value = clockTime;
      mat.uniforms.uProgress.value = smoothedP;

      const camState = computeCameraState(smoothedP, camera.aspect, cur);
      camera.position.copy(camState.position);
      camera.lookAt(camState.lookAt);

      renderer.render(scene, camera);
    };

    // Deterministic QA hooks
    const wAny = window as unknown as Record<string, unknown>;
    wAny.__vaidhSnapParticles = (p: number) => {
      const clamped = Math.min(1, Math.max(0, p));
      progressRef.current = clamped;
      smoothedP = clamped;
      mat.uniforms.uProgress.value = clamped;
      const interactive = isInteractiveOrbitStage(clamped);
      if (interactive !== lastInteractive) {
        lastInteractive = interactive;
        onInteractiveChange?.(interactive);
      }
      if (!interactive) {
        targetOrbitRef.current = { yaw: 0, pitch: 0, zoom: 1 };
        currentOrbitRef.current = { yaw: 0, pitch: 0, zoom: 1 };
      }
      const camState = computeCameraState(clamped, camera.aspect, currentOrbitRef.current);
      camera.position.copy(camState.position);
      camera.lookAt(camState.lookAt);
      renderer.render(scene, camera);
    };

    wAny.__vaidhSetOrbit = (yaw: number, pitch = 0, zoom = 1) => {
      targetOrbitRef.current = { yaw, pitch, zoom };
      currentOrbitRef.current = { yaw, pitch, zoom };
      const camState = computeCameraState(smoothedP, camera.aspect, currentOrbitRef.current);
      camera.position.copy(camState.position);
      camera.lookAt(camState.lookAt);
      renderer.render(scene, camera);
    };

    rafId = requestAnimationFrame(renderFrame);

    return () => {
      cancelled = true;
      cancelAnimationFrame(rafId);
      ro.disconnect();
      cvs.removeEventListener('pointerdown', onPointerDown);
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerup', onPointerUp);
      window.removeEventListener('pointercancel', onPointerUp);
      geom.dispose();
      mat.dispose();
      renderer.dispose();
      delete wAny.__vaidhSnapParticles;
      delete wAny.__vaidhSetOrbit;
    };
  }, [quality, progressRef, onInteractiveChange, onWebGLFallback]);

  if (!webglOk) {
    return (
      <div className="cinema-fallback-bg" aria-hidden="true">
        <img
          src="/assets/courts/supreme-court-hero-cropped.webp"
          alt=""
          className="cinema-fallback-img"
        />
      </div>
    );
  }

  return (
    <div
      ref={hostRef}
      className="cinema-canvas-host"
      style={{ pointerEvents: 'auto' }}
    />
  );
}
