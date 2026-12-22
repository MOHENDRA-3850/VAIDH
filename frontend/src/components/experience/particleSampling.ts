/**
 * Deterministic triangle-area weighted surface sampling over real Three.js Mesh groups
 * using Three.js's official MeshSurfaceSampler.
 *
 * Normalizes every target sculpture cleanly into a shared coordinate volume while
 * preserving surface normals, semantic part color groups, and lighting tone weights.
 */

import * as THREE from 'three';
import { MeshSurfaceSampler } from 'three/examples/jsm/math/MeshSurfaceSampler.js';

export interface SampledSculpture {
  positions: Float32Array;
  normals: Float32Array;
  tones: Float32Array;      // 0..1 surface shading / highlight emphasis
  colorKinds: Float32Array; // 0 = ivory/sandstone, 1 = peacock green, 2 = soft silver, 3 = terracotta
}

interface MeshEntry {
  mesh: THREE.Mesh;
  area: number;
  tone: number;
  colorKind: number;
}

/** Deterministic Mulberry32 PRNG for reproducible particle layouts every load. */
export function makeSeededRng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function computeTriangleSurfaceArea(geom: THREE.BufferGeometry, worldMatrix: THREE.Matrix4): number {
  const pos = geom.getAttribute('position');
  if (!pos) return 0;

  const index = geom.getIndex();
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  const c = new THREE.Vector3();
  const ab = new THREE.Vector3();
  const ac = new THREE.Vector3();
  const cross = new THREE.Vector3();
  let total = 0;

  if (index) {
    const arr = index.array;
    for (let i = 0; i < arr.length; i += 3) {
      a.fromBufferAttribute(pos, arr[i]).applyMatrix4(worldMatrix);
      b.fromBufferAttribute(pos, arr[i + 1]).applyMatrix4(worldMatrix);
      c.fromBufferAttribute(pos, arr[i + 2]).applyMatrix4(worldMatrix);
      ab.subVectors(b, a);
      ac.subVectors(c, a);
      cross.crossVectors(ab, ac);
      total += 0.5 * cross.length();
    }
  } else {
    for (let i = 0; i < pos.count; i += 3) {
      a.fromBufferAttribute(pos, i).applyMatrix4(worldMatrix);
      b.fromBufferAttribute(pos, i + 1).applyMatrix4(worldMatrix);
      c.fromBufferAttribute(pos, i + 2).applyMatrix4(worldMatrix);
      ab.subVectors(b, a);
      ac.subVectors(c, a);
      cross.crossVectors(ab, ac);
      total += 0.5 * cross.length();
    }
  }
  return total;
}

/** Sample `targetCount` particles across all Mesh children in `group`, weighted by area. */
export function sampleGroupSurface(
  group: THREE.Group,
  targetCount: number,
  seed: number,
  normalizeHeight = 4.2,
  disposeAfter = true
): SampledSculpture {
  group.updateMatrixWorld(true);
  const rng = makeSeededRng(seed);

  const entries: MeshEntry[] = [];
  let totalArea = 0;

  group.traverse((obj) => {
    if (!(obj instanceof THREE.Mesh)) return;
    const geom = obj.geometry;
    if (!geom || !geom.getAttribute('position')) return;

    const area = Math.max(
      0.0001,
      computeTriangleSurfaceArea(geom, obj.matrixWorld) * Number(obj.userData.weight ?? 1)
    );
    entries.push({
      mesh: obj,
      area,
      tone: Number(obj.userData.tone ?? 0.65),
      colorKind: Number(obj.userData.colorKind ?? 0),
    });
    totalArea += area;
  });

  const positions = new Float32Array(targetCount * 3);
  const normals = new Float32Array(targetCount * 3);
  const tones = new Float32Array(targetCount);
  const colorKinds = new Float32Array(targetCount);

  if (entries.length === 0 || totalArea <= 0) {
    return { positions, normals, tones, colorKinds };
  }

  // Largest-remainder proportional allocation so sum strictly equals targetCount
  const rawCounts = entries.map((e) => (e.area / totalArea) * targetCount);
  const counts = rawCounts.map((v) => Math.floor(v));
  let remainder = targetCount - counts.reduce((acc, v) => acc + v, 0);
  const order = rawCounts
    .map((v, i) => ({ i, frac: v - counts[i] }))
    .sort((a, b) => b.frac - a.frac);
  for (let k = 0; k < remainder; k++) {
    counts[order[k % order.length].i]++;
  }

  const tmpPos = new THREE.Vector3();
  const tmpNorm = new THREE.Vector3();
  const normalMatrix = new THREE.Matrix3();
  const bbox = new THREE.Box3();
  let cursor = 0;

  for (let ei = 0; ei < entries.length; ei++) {
    const entry = entries[ei];
    const n = counts[ei];
    if (n <= 0) continue;

    // Ensure geometry is non-indexed? MeshSurfaceSampler accepts both, and builds CDF by triangle area!
    const sampler = new MeshSurfaceSampler(entry.mesh);
    const samplerAny = sampler as unknown as {
      setRandomGenerator?: (fn: () => number) => MeshSurfaceSampler;
      randomFunction?: () => number;
    };
    if (typeof samplerAny.setRandomGenerator === 'function') {
      samplerAny.setRandomGenerator(rng);
    } else {
      samplerAny.randomFunction = rng;
    }
    sampler.build();

    normalMatrix.getNormalMatrix(entry.mesh.matrixWorld);

    for (let i = 0; i < n && cursor < targetCount; i++) {
      sampler.sample(tmpPos, tmpNorm);
      tmpPos.applyMatrix4(entry.mesh.matrixWorld);
      tmpNorm.applyMatrix3(normalMatrix).normalize();

      const i3 = cursor * 3;
      positions[i3] = tmpPos.x;
      positions[i3 + 1] = tmpPos.y;
      positions[i3 + 2] = tmpPos.z;
      normals[i3] = tmpNorm.x;
      normals[i3 + 1] = tmpNorm.y;
      normals[i3 + 2] = tmpNorm.z;
      tones[cursor] = Math.min(1, Math.max(0.05, entry.tone + (rng() - 0.5) * 0.14));
      colorKinds[cursor] = entry.colorKind;
      bbox.expandByPoint(tmpPos);
      cursor++;
    }
  }

  // Center & scale uniformly to normalized height while protecting max width
  const size = new THREE.Vector3();
  const center = new THREE.Vector3();
  bbox.getSize(size);
  bbox.getCenter(center);

  const scale = size.y > 0.001 ? normalizeHeight / size.y : 1;
  for (let i = 0; i < targetCount; i++) {
    const i3 = i * 3;
    positions[i3] = (positions[i3] - center.x) * scale;
    positions[i3 + 1] = (positions[i3 + 1] - center.y) * scale;
    positions[i3 + 2] = (positions[i3 + 2] - center.z) * scale;
  }

  if (disposeAfter) {
    group.traverse((obj) => {
      if (obj instanceof THREE.Mesh) {
        obj.geometry.dispose();
        const mat = obj.material;
        if (Array.isArray(mat)) mat.forEach((m) => m.dispose());
        else mat.dispose();
      }
    });
  }

  return sortSculptureSpatially({ positions, normals, tones, colorKinds }, targetCount);
}

/**
 * Deterministic spatial coherence sort (quantized Y rows, alternating X sweep)
 * so particle index `i` maps smoothly across Supreme Court, Lady Justice,
 * Ashoka 2D dot-art, and VAIDH emblem — eliminating chaotic cross-screen glitching!
 */
export function sortSculptureSpatially(
  data: SampledSculpture,
  count: number
): SampledSculpture {
  const BANDS = 64;
  const indices = new Uint32Array(count);
  const keys = new Float32Array(count);

  let minY = Infinity;
  let maxY = -Infinity;
  for (let i = 0; i < count; i++) {
    const y = data.positions[i * 3 + 1];
    if (y < minY) minY = y;
    if (y > maxY) maxY = y;
  }
  const spanY = Math.max(0.001, maxY - minY);

  for (let i = 0; i < count; i++) {
    indices[i] = i;
    const x = data.positions[i * 3];
    const y = data.positions[i * 3 + 1];
    const band = Math.min(BANDS - 1, Math.max(0, Math.floor(((y - minY) / spanY) * BANDS)));
    const xKey = band % 2 === 0 ? x : -x;
    keys[i] = band * 1000 + (xKey + 50);
  }

  indices.sort((a, b) => keys[a] - keys[b]);

  const positions = new Float32Array(count * 3);
  const normals = new Float32Array(count * 3);
  const tones = new Float32Array(count);
  const colorKinds = new Float32Array(count);

  for (let dst = 0; dst < count; dst++) {
    const src = indices[dst];
    positions[dst * 3] = data.positions[src * 3];
    positions[dst * 3 + 1] = data.positions[src * 3 + 1];
    positions[dst * 3 + 2] = data.positions[src * 3 + 2];
    normals[dst * 3] = data.normals[src * 3];
    normals[dst * 3 + 1] = data.normals[src * 3 + 1];
    normals[dst * 3 + 2] = data.normals[src * 3 + 2];
    tones[dst] = data.tones[src];
    colorKinds[dst] = data.colorKinds[src];
  }

  return { positions, normals, tones, colorKinds };
}

/**
 * Load exact 2D dot-art Ashoka Lion Capital binary generated from clean
 * Wikimedia Commons Public Domain File:Emblem_of_India.svg (zero watermarks/text).
 * Deterministically resamples down to `targetCount` when quality is BALANCED/LOW.
 */
export async function loadAshoka2DPoints(targetCount: number): Promise<SampledSculpture> {
  const res = await fetch('/assets/data/ashoka_2d_points.bin');
  if (!res.ok) {
    throw new Error(`Failed to load ashoka_2d_points.bin: HTTP ${res.status}`);
  }
  const buf = await res.arrayBuffer();
  const floats = new Float32Array(buf);
  const srcCount = Math.floor(floats.length / 4);

  const positions = new Float32Array(targetCount * 3);
  const normals = new Float32Array(targetCount * 3);
  const tones = new Float32Array(targetCount);
  const colorKinds = new Float32Array(targetCount);

  for (let i = 0; i < targetCount; i++) {
    // Deterministic stride mapping covers entire artwork evenly at all quality tiers
    const srcIdx = Math.min(srcCount - 1, Math.floor((i * srcCount) / targetCount));
    const b = srcIdx * 4;
    positions[i * 3] = floats[b];
    positions[i * 3 + 1] = floats[b + 1];
    positions[i * 3 + 2] = 0; // strictly flat 2D dot-art illustration!
    normals[i * 3] = 0;
    normals[i * 3 + 1] = 0;
    normals[i * 3 + 2] = 1;
    tones[i] = floats[b + 2];
    colorKinds[i] = floats[b + 3];
  }

  return sortSculptureSpatially({ positions, normals, tones, colorKinds }, targetCount);
}
