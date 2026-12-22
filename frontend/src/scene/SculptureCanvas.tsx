import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { buildSculptureBuffers } from './sculptureBuffers';

interface SculptureCanvasProps {
  /** Normalized scroll progress across scenes 0..1 */
  progress: number;
  paused: boolean;
  reducedMotion: boolean;
  onWebGLUnavailable?: () => void;
}

const VERTEX_SHADER = /* glsl */ `
  uniform float uProgress;
  uniform float uTime;
  uniform float uPixelRatio;
  uniform vec2 uPointer;

  attribute vec3 aCourt;
  attribute vec3 aLady;
  attribute vec3 aVaidh;

  attribute vec3 aNormAshoka;
  attribute vec3 aNormCourt;
  attribute vec3 aNormLady;
  attribute vec3 aNormVaidh;

  attribute float aToneAshoka;
  attribute float aToneCourt;
  attribute float aToneLady;
  attribute float aToneVaidh;

  attribute vec3 aSeed;

  varying vec3 vColor;
  varying float vAlpha;
  varying float vSpark;

  float easeInOutCubic(float t) {
    return t < 0.5 ? 4.0 * t * t * t : 1.0 - pow(-2.0 * t + 2.0, 3.0) / 2.0;
  }

  vec3 rotateY(vec3 p, float a) {
    float c = cos(a);
    float s = sin(a);
    return vec3(p.x * c - p.z * s, p.y, p.x * s + p.z * c);
  }

  void main() {
    // 3 seamless morph segments across uProgress in [0, 1]
    // 0.00 - 0.16 hold Ashoka, 0.16 - 0.36 morph -> Court
    // 0.36 - 0.50 hold Court,  0.50 - 0.70 morph -> Lady Justice
    // 0.70 - 0.82 hold Lady,   0.82 - 0.96 morph -> VAIDH
    float t1 = easeInOutCubic(clamp((uProgress - 0.14) / 0.22, 0.0, 1.0));
    float t2 = easeInOutCubic(clamp((uProgress - 0.48) / 0.22, 0.0, 1.0));
    float t3 = easeInOutCubic(clamp((uProgress - 0.80) / 0.17, 0.0, 1.0));

    // Blend positions
    vec3 p01 = mix(position, aCourt, t1);
    vec3 p02 = mix(p01, aLady, t2);
    vec3 basePos = mix(p02, aVaidh, t3);

    // Blend normals
    vec3 n01 = mix(aNormAshoka, aNormCourt, t1);
    vec3 n02 = mix(n01, aNormLady, t2);
    vec3 baseNorm = normalize(mix(n02, aNormVaidh, t3) + vec3(0.0001));

    // Blend metallic material tones
    float tn01 = mix(aToneAshoka, aToneCourt, t1);
    float tn02 = mix(tn01, aToneLady, t2);
    float tone = mix(tn02, aToneVaidh, t3);

    // Organic 3D swirl burst peaking at mid-morph (NOT a crossfade!)
    float b1 = sin(t1 * 3.14159265);
    float b2 = sin(t2 * 3.14159265);
    float b3 = sin(t3 * 3.14159265);
    float burst = max(max(b1, b2), b3);

    // Spiral curl displacement unique to each particle seed
    float angle = (aSeed.x * 6.283185 + uTime * 0.35 + basePos.y * 0.6) * burst;
    float radius = (0.65 + aSeed.y * 2.15) * burst * burst;
    vec3 swirl = vec3(
      cos(angle) * radius,
      (aSeed.z - 0.5) * 2.4 * burst + sin(uTime * 0.5 + aSeed.x * 10.0) * 0.08 * burst,
      sin(angle) * radius * 0.85
    );

    // Gentle living micro-shimmer on settled sculptures
    float breathe = sin(uTime * 0.9 + aSeed.x * 18.0 + basePos.y * 1.3) * 0.014 * (1.0 - burst * 0.5);
    vec3 pos = basePos + swirl + baseNorm * breathe;

    // Lift VAIDH wordmark slightly above the centered bottom headline during Scene 04
    pos.y += 0.92 * t3;

    // Gentle monumental rotation during Ashoka/Lady/Court (locked straight on VAIDH reveal)
    float settleRot = mix(sin(uTime * 0.16) * 0.18 + uPointer.x * 0.16, uPointer.x * 0.08, t3);
    pos = rotateY(pos, settleRot + (1.0 - t3) * (b1 * 0.35 - b2 * 0.30));
    baseNorm = rotateY(baseNorm, settleRot);

    // 3-point sculptural lighting (antique gold key + cool steel-blue rim + deep shadow)
    vec3 keyDir = normalize(vec3(0.65, 0.72, 0.55));
    vec3 fillDir = normalize(vec3(-0.7, 0.2, 0.4));
    vec3 rimDir = normalize(vec3(0.0, 0.45, -0.9));

    float keyLight = max(0.0, dot(baseNorm, keyDir));
    float fillLight = max(0.0, dot(baseNorm, fillDir));
    float rimLight = pow(max(0.0, dot(baseNorm, rimDir)), 1.6);

    vec3 shadowBronze = vec3(0.24, 0.19, 0.12);
    vec3 antiqueGold  = vec3(0.78, 0.64, 0.36);
    vec3 brightGold   = vec3(0.95, 0.85, 0.60);
    vec3 coolSilver   = vec3(0.58, 0.67, 0.78);
    vec3 electricBlue = vec3(0.32, 0.55, 0.78);

    vec3 metal = mix(shadowBronze, antiqueGold, clamp(tone * 0.85 + keyLight * 0.45, 0.0, 1.0));
    metal = mix(metal, brightGold, pow(clamp(keyLight * tone, 0.0, 1.0), 1.4) * 0.85);
    metal += coolSilver * fillLight * 0.22;
    metal += electricBlue * (rimLight * 0.38 + burst * 0.55 * aSeed.y);

    // Slight cool marble/ivory tone shift on Supreme Court facade
    float courtMask = smoothstep(0.3, 0.85, t1) * (1.0 - smoothstep(0.2, 0.8, t2));
    vec3 courtStone = mix(vec3(0.45, 0.48, 0.53), vec3(0.92, 0.89, 0.82), clamp(tone * 0.65 + keyLight * 0.5, 0.0, 1.0));
    metal = mix(metal, mix(courtStone, brightGold, tone * 0.35), courtMask * 0.55);

    vColor = metal;
    vSpark = burst * 0.65 + pow(keyLight, 3.0) * 0.35;

    vec4 mvPos = modelViewMatrix * vec4(pos, 1.0);
    gl_Position = projectionMatrix * mvPos;

    float baseSize = (13.8 + tone * 8.6 + burst * 5.0) * (0.76 + aSeed.z * 0.62);
    gl_PointSize = clamp((baseSize * uPixelRatio) / max(1.5, -mvPos.z), 1.4, 12.5);

    float depthFade = smoothstep(-14.5, -3.5, mvPos.z);
    vAlpha = clamp((0.54 + tone * 0.44 + burst * 0.16) * depthFade, 0.2, 0.98);
  }
`;

const FRAGMENT_SHADER = /* glsl */ `
  varying vec3 vColor;
  varying float vAlpha;
  varying float vSpark;

  void main() {
    vec2 uv = gl_PointCoord - vec2(0.5);
    float d = length(uv);
    if (d > 0.5) discard;

    // Crisp metallic core with controlled luminous halo (zero muddy glow)
    float core = smoothstep(0.5, 0.06, d);
    float hot = pow(smoothstep(0.38, 0.0, d), 2.4);
    vec3 col = vColor + vec3(0.98, 0.93, 0.80) * hot * (0.35 + vSpark * 0.35);
    gl_FragColor = vec4(col, core * vAlpha);
  }
`;

export function detectWebGL(): boolean {
  try {
    const c = document.createElement('canvas');
    return !!(window.WebGLRenderingContext && (c.getContext('webgl2') || c.getContext('webgl')));
  } catch {
    return false;
  }
}

export function SculptureCanvas({
  progress,
  paused,
  reducedMotion,
  onWebGLUnavailable,
}: SculptureCanvasProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const progressRef = useRef(progress);
  const pausedRef = useRef(paused);
  const reducedRef = useRef(reducedMotion);
  const [webglOk, setWebglOk] = useState(true);

  progressRef.current = progress;
  pausedRef.current = paused;
  reducedRef.current = reducedMotion;

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    if (!detectWebGL()) {
      setWebglOk(false);
      onWebGLUnavailable?.();
      return;
    }

    const width = container.clientWidth || window.innerWidth;
    const height = container.clientHeight || window.innerHeight;
    const count = width >= 1024 ? 18000 : width >= 640 ? 9500 : 5000;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: true,
        alpha: true,
        powerPreference: 'high-performance',
      });
    } catch {
      setWebglOk(false);
      onWebGLUnavailable?.();
      return;
    }

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    renderer.setPixelRatio(dpr);
    renderer.setSize(width, height);
    renderer.setClearColor(0x000000, 0);
    container.innerHTML = '';
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, width / height, 0.1, 40);
    camera.position.set(0, 0.15, 7.6);

    const buffers = buildSculptureBuffers(count);
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(buffers.ashoka, 3));
    geo.setAttribute('aCourt', new THREE.BufferAttribute(buffers.court, 3));
    geo.setAttribute('aLady', new THREE.BufferAttribute(buffers.lady, 3));
    geo.setAttribute('aVaidh', new THREE.BufferAttribute(buffers.vaidh, 3));

    geo.setAttribute('aNormAshoka', new THREE.BufferAttribute(buffers.ashokaNorm, 3));
    geo.setAttribute('aNormCourt', new THREE.BufferAttribute(buffers.courtNorm, 3));
    geo.setAttribute('aNormLady', new THREE.BufferAttribute(buffers.ladyNorm, 3));
    geo.setAttribute('aNormVaidh', new THREE.BufferAttribute(buffers.vaidhNorm, 3));

    geo.setAttribute('aToneAshoka', new THREE.BufferAttribute(buffers.ashokaTone, 1));
    geo.setAttribute('aToneCourt', new THREE.BufferAttribute(buffers.courtTone, 1));
    geo.setAttribute('aToneLady', new THREE.BufferAttribute(buffers.ladyTone, 1));
    geo.setAttribute('aToneVaidh', new THREE.BufferAttribute(buffers.vaidhTone, 1));

    geo.setAttribute('aSeed', new THREE.BufferAttribute(buffers.randomSeed, 3));

    const uniforms = {
      uProgress: { value: progressRef.current },
      uTime: { value: 0 },
      uPixelRatio: { value: dpr },
      uPointer: { value: new THREE.Vector2(0, 0) },
    };

    const mat = new THREE.ShaderMaterial({
      vertexShader: VERTEX_SHADER,
      fragmentShader: FRAGMENT_SHADER,
      uniforms,
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    });

    const points = new THREE.Points(geo, mat);
    scene.add(points);

    // Subtle atmospheric ambient dust layer
    const dustCount = width >= 1024 ? 520 : 220;
    const dustPos = new Float32Array(dustCount * 3);
    for (let i = 0; i < dustCount; i++) {
      dustPos[i * 3] = (Math.random() - 0.5) * 14;
      dustPos[i * 3 + 1] = (Math.random() - 0.5) * 8.5;
      dustPos[i * 3 + 2] = -1.5 - Math.random() * 8;
    }
    const dustGeo = new THREE.BufferGeometry();
    dustGeo.setAttribute('position', new THREE.BufferAttribute(dustPos, 3));
    const dustMat = new THREE.PointsMaterial({
      color: 0xc8a45d,
      size: 0.032,
      transparent: true,
      opacity: 0.3,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    });
    const dust = new THREE.Points(dustGeo, dustMat);
    scene.add(dust);

    const pointerTarget = { x: 0, y: 0 };
    const onPointer = (e: PointerEvent) => {
      if (reducedRef.current) return;
      pointerTarget.x = (e.clientX / window.innerWidth) * 2 - 1;
      pointerTarget.y = -((e.clientY / window.innerHeight) * 2 - 1);
    };
    window.addEventListener('pointermove', onPointer, { passive: true });

    const onResize = () => {
      if (!container) return;
      const w = container.clientWidth || window.innerWidth;
      const h = container.clientHeight || window.innerHeight;
      const ndpr = Math.min(window.devicePixelRatio || 1, 2);
      renderer.setPixelRatio(ndpr);
      renderer.setSize(w, h);
      uniforms.uPixelRatio.value = ndpr;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    };
    window.addEventListener('resize', onResize);

    let rafId = 0;
    let lastTs = performance.now();
    let smoothedP = progressRef.current;
    let simTime = 0;

    const animate = (ts: number) => {
      rafId = requestAnimationFrame(animate);
      const dt = Math.min(0.05, (ts - lastTs) / 1000);
      lastTs = ts;

      const damp = reducedRef.current ? 0.35 : 0.075;
      smoothedP += (progressRef.current - smoothedP) * damp;
      uniforms.uProgress.value = smoothedP;

      if (!pausedRef.current && !reducedRef.current) {
        simTime += dt;
        uniforms.uTime.value = simTime;
        dust.rotation.y = simTime * 0.015;
      }

      uniforms.uPointer.value.x += (pointerTarget.x - uniforms.uPointer.value.x) * 0.05;
      uniforms.uPointer.value.y += (pointerTarget.y - uniforms.uPointer.value.y) * 0.05;

      // Choreographed camera position per scene
      const isWide = (container.clientWidth || window.innerWidth) >= 960;
      const courtPeek = Math.max(0, 1.0 - Math.abs(smoothedP - 0.42) / 0.24);
      const sideOffset = isWide ? -1.45 * (1.0 - Math.max(0, (smoothedP - 0.72) / 0.24)) : 0;
      const targetCamZ = 7.4 + courtPeek * 1.15 + Math.sin(smoothedP * Math.PI) * 0.35 + (isWide ? 0.2 : 1.55);
      const targetCamY = 0.08 + smoothedP * 0.18 + uniforms.uPointer.value.y * 0.18;
      camera.position.x += (sideOffset + uniforms.uPointer.value.x * 0.32 - camera.position.x) * 0.045;
      camera.position.y += (targetCamY - camera.position.y) * 0.045;
      camera.position.z += (targetCamZ - camera.position.z) * 0.045;
      camera.lookAt(sideOffset * 0.42, 0.02, 0);

      renderer.render(scene, camera);
    };

    rafId = requestAnimationFrame(animate);

    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener('pointermove', onPointer);
      window.removeEventListener('resize', onResize);
      geo.dispose();
      mat.dispose();
      dustGeo.dispose();
      dustMat.dispose();
      renderer.dispose();
      if (container.contains(renderer.domElement)) {
        container.removeChild(renderer.domElement);
      }
    };
  }, [onWebGLUnavailable]);

  if (!webglOk) {
    return (
      <div className="webgl-fallback" aria-label="Decorative judicial heritage illustration">
        <svg viewBox="0 0 600 600" role="img" aria-hidden="true" className="fallback-svg">
          <circle cx="300" cy="300" r="210" fill="none" stroke="rgba(200,164,93,0.18)" strokeWidth="1" />
          <circle cx="300" cy="300" r="150" fill="none" stroke="rgba(77,126,168,0.22)" strokeWidth="1" strokeDasharray="4 6" />
          <path d="M180 390 L420 390 M205 390 L205 290 M245 390 L245 290 M300 390 L300 290 M355 390 L355 290 M395 390 L395 290 M190 290 Q300 175 410 290" fill="none" stroke="#C8A45D" strokeWidth="2.2" />
          <circle cx="300" cy="212" r="6" fill="#E4C98B" />
        </svg>
        <span className="fallback-caption">
          WebGL unavailable — displaying low-overhead architectural fallback
        </span>
      </div>
    );
  }

  return <div ref={containerRef} className="sculpture-canvas" aria-hidden="true" />;
}
