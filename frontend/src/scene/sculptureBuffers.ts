/**
 * Procedural 3D sculpture & architecture particle buffers for VAIDH's signature
 * scroll-driven WebGL transformation:
 *   0. Ashoka Lion Capital (respectful monumental sculptural abstraction)
 *   1. Supreme Court of India (symmetrical curved colonnade, pediment & ribbed dome)
 *   2. Lady Justice (robed figure, blindfold, twin balance scales, upright sword)
 *   3. VAIDH Identity (3D volumetric monogram cradled in subtle astrolabe rings)
 *
 * Each buffer contains identical length `count` so GPU shaders morph smoothly
 * between all four sculptural states along organic 3D spiral/curl trajectories.
 * Also stores approximate surface normals and metallic tone weights (gold / ivory /
 * silver / subtle steel-blue) for convincing directional 3D lighting.
 *
 * Disclosure: All four point clouds are procedural mathematical approximations
 * generated locally — not photogrammetry or official government CAD models.
 */

export interface SculptureBuffers {
  count: number;
  ashoka: Float32Array;
  court: Float32Array;
  lady: Float32Array;
  vaidh: Float32Array;
  ashokaNorm: Float32Array;
  courtNorm: Float32Array;
  ladyNorm: Float32Array;
  vaidhNorm: Float32Array;
  ashokaTone: Float32Array; // 0 = dark bronze/shadow, 0.5 = antique gold, 1.0 = bright specular gold
  courtTone: Float32Array;
  ladyTone: Float32Array;
  vaidhTone: Float32Array;
  randomSeed: Float32Array;
}

/** Deterministic Mulberry32 PRNG for reproducible sculptures every visit. */
function makeRng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

class PointCloudWriter {
  pos: Float32Array;
  norm: Float32Array;
  tone: Float32Array;
  idx = 0;
  count: number;
  rng: () => number;

  constructor(count: number, seed: number) {
    this.count = count;
    this.pos = new Float32Array(count * 3);
    this.norm = new Float32Array(count * 3);
    this.tone = new Float32Array(count);
    this.rng = makeRng(seed);
  }

  push(
    x: number,
    y: number,
    z: number,
    nx = 0,
    ny = 1,
    nz = 0,
    tone = 0.55
  ): void {
    if (this.idx >= this.count) return;
    const len = Math.hypot(nx, ny, nz) || 1;
    const i3 = this.idx * 3;
    this.pos[i3] = x;
    this.pos[i3 + 1] = y;
    this.pos[i3 + 2] = z;
    this.norm[i3] = nx / len;
    this.norm[i3 + 1] = ny / len;
    this.norm[i3 + 2] = nz / len;
    this.tone[this.idx] = Math.max(0, Math.min(1, tone));
    this.idx++;
  }

  /** Helper: sample surface of a vertical cylinder / frustum. */
  addFrustum(
    n: number,
    y0: number,
    y1: number,
    r0: number,
    r1: number,
    cx = 0,
    cz = 0,
    tone = 0.55,
    angleMin = 0,
    angleMax = Math.PI * 2,
    ribCount = 0,
    ribAmp = 0
  ): void {
    for (let i = 0; i < n; i++) {
      const t = this.rng();
      const ang = angleMin + this.rng() * (angleMax - angleMin);
      const y = y0 + (y1 - y0) * t;
      let r = r0 + (r1 - r0) * t;
      if (ribCount > 0) r += Math.sin(ang * ribCount) * ribAmp;
      const nx = Math.cos(ang);
      const nz = Math.sin(ang);
      const slope = (r0 - r1) / Math.max(0.001, Math.abs(y1 - y0));
      this.push(cx + nx * r, y, cz + nz * r, nx, slope * 0.6, nz, tone + (this.rng() - 0.5) * 0.14);
    }
  }

  /** Helper: sample surface of an ellipsoid shell. */
  addEllipsoid(
    n: number,
    cx: number,
    cy: number,
    cz: number,
    rx: number,
    ry: number,
    rz: number,
    tone = 0.6,
    rotY = 0
  ): void {
    const c = Math.cos(rotY);
    const s = Math.sin(rotY);
    for (let i = 0; i < n; i++) {
      const u = this.rng() * 2 - 1;
      const phi = this.rng() * Math.PI * 2;
      const sinT = Math.sqrt(Math.max(0, 1 - u * u));
      const lx = sinT * Math.cos(phi) * rx;
      const ly = u * ry;
      const lz = sinT * Math.sin(phi) * rz;
      const x = cx + lx * c - lz * s;
      const z = cz + lx * s + lz * c;
      const lnx = sinT * Math.cos(phi) / rx;
      const lny = u / ry;
      const lnz = sinT * Math.sin(phi) / rz;
      const nx = lnx * c - lnz * s;
      const nz = lnx * s + lnz * c;
      this.push(x, cy + ly, z, nx, lny, nz, tone + (this.rng() - 0.5) * 0.16);
    }
  }

  /** Helper: sample surface of an oriented box (slab / plinth / wing). */
  addBox(
    n: number,
    cx: number,
    cy: number,
    cz: number,
    w: number,
    h: number,
    d: number,
    tone = 0.5
  ): void {
    const hw = w * 0.5;
    const hh = h * 0.5;
    const hd = d * 0.5;
    const areaXY = w * h;
    const areaXZ = w * d;
    const areaYZ = h * d;
    const total = areaXY + areaXZ + areaYZ;
    for (let i = 0; i < n; i++) {
      const r = this.rng() * total;
      const u = (this.rng() - 0.5);
      const v = (this.rng() - 0.5);
      const side = this.rng() < 0.5 ? -1 : 1;
      if (r < areaXY) {
        this.push(cx + u * w, cy + v * h, cz + side * hd, 0, 0, side, tone + (this.rng() - 0.5) * 0.12);
      } else if (r < areaXY + areaXZ) {
        this.push(cx + u * w, cy + side * hh, cz + v * d, 0, side, 0, tone + (this.rng() - 0.5) * 0.12);
      } else {
        this.push(cx + side * hw, cy + u * h, cz + v * d, side, 0, 0, tone + (this.rng() - 0.5) * 0.12);
      }
    }
  }

  /** Helper: sample a 3D line segment/tube between A and B. */
  addTube(
    n: number,
    ax: number, ay: number, az: number,
    bx: number, by: number, bz: number,
    r0: number,
    r1: number,
    tone = 0.7
  ): void {
    const dx = bx - ax;
    const dy = by - ay;
    const dz = bz - az;
    const len = Math.hypot(dx, dy, dz) || 1;
    const ux = dx / len, uy = dy / len, uz = dz / len;
    const refX = Math.abs(uy) > 0.9 ? 1 : 0;
    const refY = Math.abs(uy) > 0.9 ? 0 : 1;
    // Ortho basis (vx,vy,vz) and (wx,wy,wz)
    let vx = uy * 0 - uz * refY;
    let vy = uz * refX - ux * 0;
    let vz = ux * refY - uy * refX;
    const vLen = Math.hypot(vx, vy, vz) || 1;
    vx /= vLen; vy /= vLen; vz /= vLen;
    const wx = uy * vz - uz * vy;
    const wy = uz * vx - ux * vz;
    const wz = ux * vy - uy * vx;

    for (let i = 0; i < n; i++) {
      const t = this.rng();
      const ang = this.rng() * Math.PI * 2;
      const r = r0 + (r1 - r0) * t;
      const ca = Math.cos(ang), sa = Math.sin(ang);
      const nx = vx * ca + wx * sa;
      const ny = vy * ca + wy * sa;
      const nz = vz * ca + wz * sa;
      this.push(
        ax + dx * t + nx * r,
        ay + dy * t + ny * r,
        az + dz * t + nz * r,
        nx, ny, nz,
        tone + (this.rng() - 0.5) * 0.1
      );
    }
  }

  fillRemainingDust(minR: number, maxR: number, yMin: number, yMax: number, tone = 0.4): void {
    while (this.idx < this.count) {
      const ang = this.rng() * Math.PI * 2;
      const r = minR + Math.sqrt(this.rng()) * (maxR - minR);
      const y = yMin + this.rng() * (yMax - yMin);
      this.push(Math.cos(ang) * r, y, Math.sin(ang) * r, Math.cos(ang), 0.2, Math.sin(ang), tone + this.rng() * 0.2);
    }
  }
}

/** 1. ASHOKA LION CAPITAL — monumental four-lion sculptural abstraction with abacus & lotus. */
function buildAshokaCapital(count: number): PointCloudWriter {
  const w = new PointCloudWriter(count, 101);
  const s = (frac: number) => Math.floor(count * frac);

  // Inverted bell lotus pedestal (sculpted flared ribbed petals)
  const lotusN = s(0.20);
  for (let i = 0; i < lotusN; i++) {
    const t = w.rng(); // 0 bottom flare -> 1 top collar
    const ang = w.rng() * Math.PI * 2;
    const petalWave = Math.pow(Math.abs(Math.cos(ang * 10)), 0.7);
    const r = (1.38 - 0.68 * Math.pow(t, 0.72)) + petalWave * 0.11 * (1 - t * 0.65);
    const y = -2.28 + t * 0.96;
    const nx = Math.cos(ang) * 0.92;
    const nz = Math.sin(ang) * 0.92;
    w.push(Math.cos(ang) * r, y, Math.sin(ang) * r, nx, 0.38, nz, 0.32 + petalWave * 0.34);
  }

  // Moulded torus collar ring below abacus
  w.addFrustum(s(0.04), -1.32, -1.16, 0.88, 0.98, 0, 0, 0.72);
  w.addFrustum(s(0.025), -1.16, -1.08, 0.98, 1.06, 0, 0, 0.86);

  // Cylindrical abacus drum
  w.addFrustum(s(0.11), -1.08, -0.44, 1.06, 1.06, 0, 0, 0.56);
  // Subtle relief horizontal bands
  w.addFrustum(s(0.02), -0.46, -0.38, 1.09, 1.02, 0, 0, 0.84);

  // Four cardinal 24-spoke Dharma Chakra wheel medallions on the abacus drum
  const perWheel = Math.floor(s(0.085) / 4);
  for (let k = 0; k < 4; k++) {
    const baseAng = (k * Math.PI) / 2;
    const wx = Math.cos(baseAng) * 1.11;
    const wz = Math.sin(baseAng) * 1.11;
    const tx = -Math.sin(baseAng);
    const tz = Math.cos(baseAng);
    const wy = -0.76;
    for (let i = 0; i < perWheel; i++) {
      if (i % 3 === 0) {
        // Outer rim ring
        const a = w.rng() * Math.PI * 2;
        const r = 0.22 + (w.rng() - 0.5) * 0.025;
        w.push(wx + tx * Math.cos(a) * r, wy + Math.sin(a) * r, wz + tz * Math.cos(a) * r, Math.cos(baseAng), 0, Math.sin(baseAng), 0.95);
      } else {
        // 24 spokes
        const spoke = Math.floor(w.rng() * 24);
        const a = (spoke / 24) * Math.PI * 2;
        const r = w.rng() * 0.21;
        w.push(wx + tx * Math.cos(a) * r, wy + Math.sin(a) * r, wz + tz * Math.cos(a) * r, Math.cos(baseAng), 0, Math.sin(baseAng), 0.98);
      }
    }
  }

  // Central fused core supporting the four back-to-back lions
  w.addFrustum(s(0.055), -0.40, 1.20, 0.72, 0.44, 0, 0, 0.28);

  // Four stately seated lions oriented at 0, 90, 180, 270 deg
  const lionBudget = Math.floor(s(0.425) / 4);
  for (let k = 0; k < 4; k++) {
    const rot = (k * Math.PI) / 2;
    const c = Math.cos(rot);
    const si = Math.sin(rot);
    const rotPt = (lx: number, ly: number, lz: number, nx: number, ny: number, nz: number, tone: number) => {
      w.push(lx * c - lz * si, ly, lx * si + lz * c, nx * c - nz * si, ny, nx * si + nz * c, tone);
    };

    // Forelegs (two sculpted upright paws stepping onto the abacus)
    const pawN = Math.floor(lionBudget * 0.14);
    for (const side of [-1, 1]) {
      for (let i = 0; i < Math.floor(pawN / 2); i++) {
        const t = w.rng();
        const a = w.rng() * Math.PI * 2;
        const r = 0.12 - t * 0.025 + (t < 0.15 ? 0.05 : 0);
        const lx = 0.66 + (t < 0.15 ? 0.07 : 0) + Math.cos(a) * r;
        const ly = -0.38 + t * 0.95;
        const lz = side * 0.24 + Math.sin(a) * r;
        rotPt(lx, ly, lz, Math.cos(a), 0.1, Math.sin(a), 0.68 + (w.rng() - 0.5) * 0.12);
      }
    }

    // Proud broad chest & muscular shoulders
    const chestN = Math.floor(lionBudget * 0.24);
    for (let i = 0; i < chestN; i++) {
      const u = w.rng() * 2 - 1;
      const phi = w.rng() * Math.PI * 2;
      const st = Math.sqrt(Math.max(0, 1 - u * u));
      const lx = 0.44 + st * Math.cos(phi) * 0.40;
      const ly = 0.62 + u * 0.56;
      const lz = st * Math.sin(phi) * 0.38;
      rotPt(lx, ly, lz, st * Math.cos(phi), u, st * Math.sin(phi), 0.62 + Math.max(0, st * Math.cos(phi)) * 0.25);
    }

    // Layered sculpted mane framing head & upper shoulders
    const maneN = Math.floor(lionBudget * 0.30);
    for (let i = 0; i < maneN; i++) {
      const u = w.rng() * 2 - 1;
      const phi = w.rng() * Math.PI * 2;
      const st = Math.sqrt(Math.max(0, 1 - u * u));
      const ridge = 1 + 0.11 * Math.sin(phi * 11 + u * 5);
      const lx = 0.38 + st * Math.cos(phi) * 0.42 * ridge;
      const ly = 1.24 + u * 0.48;
      const lz = st * Math.sin(phi) * 0.42 * ridge;
      rotPt(lx, ly, lz, st * Math.cos(phi), u * 0.7, st * Math.sin(phi), 0.52 + ridge * 0.24 + (u > 0.3 ? 0.14 : 0));
    }

    // Noble head, brow & proud snout
    const headN = Math.floor(lionBudget * 0.20);
    for (let i = 0; i < headN; i++) {
      const u = w.rng() * 2 - 1;
      const phi = w.rng() * Math.PI * 2;
      const st = Math.sqrt(Math.max(0, 1 - u * u));
      const snout = w.rng() < 0.35;
      if (snout) {
        const lx = 0.80 + st * Math.cos(phi) * 0.20;
        const ly = 1.38 + u * 0.16;
        const lz = st * Math.sin(phi) * 0.17;
        rotPt(lx, ly, lz, st * Math.cos(phi), u, st * Math.sin(phi), 0.88);
      } else {
        const lx = 0.58 + st * Math.cos(phi) * 0.29;
        const ly = 1.48 + u * 0.31;
        const lz = st * Math.sin(phi) * 0.28;
        rotPt(lx, ly, lz, st * Math.cos(phi), u, st * Math.sin(phi), 0.82);
      }
    }

    // Crown ears & subtle upper crest
    const earN = Math.floor(lionBudget * 0.06);
    for (const side of [-1, 1]) {
      for (let i = 0; i < Math.floor(earN / 2); i++) {
        const a = w.rng() * Math.PI * 2;
        const r = 0.08 * Math.sqrt(w.rng());
        rotPt(0.42 + Math.cos(a) * r, 1.84 + Math.sin(a) * 0.11, side * 0.26 + Math.sin(a) * 0.04, 0.3, 0.8, side * 0.5, 0.9);
      }
    }

    // Haunches curving neatly into the core
    const haunchN = Math.floor(lionBudget * 0.06);
    for (let i = 0; i < haunchN; i++) {
      const a = w.rng() * Math.PI;
      const y = -0.35 + w.rng() * 0.7;
      rotPt(0.28 + Math.sin(a) * 0.22, y, Math.cos(a) * 0.36, Math.sin(a), 0.1, Math.cos(a), 0.38);
    }
  }

  // Subtle crowning ambient aura ring around base
  w.fillRemainingDust(1.5, 2.8, -2.35, 1.9, 0.45);
  return w;
}

/** 2. SUPREME COURT OF INDIA — semicircular colonnade, stepped plinth, central drum & ribbed dome. */
function buildSupremeCourt(count: number): PointCloudWriter {
  const w = new PointCloudWriter(count, 202);
  const s = (frac: number) => Math.floor(count * frac);

  // Broad stepped forecourt plinth & grand central staircase
  w.addBox(s(0.11), 0, -1.68, 0, 5.9, 0.24, 2.4, 0.38);
  w.addBox(s(0.08), 0, -1.46, 0, 5.4, 0.20, 2.0, 0.48);
  w.addBox(s(0.03), 0, -1.62, 1.25, 1.7, 0.36, 0.65, 0.68); // central entry steps

  // Flanking symmetrical Lutyens colonnade wings (left & right)
  for (const side of [-1, 1]) {
    // Wing rear wall
    w.addBox(s(0.045), side * 2.1, -0.68, -0.35, 1.65, 1.38, 0.72, 0.40);
    // Wing roof cornice & chajja eaves
    w.addBox(s(0.025), side * 2.1, 0.06, -0.18, 1.85, 0.14, 1.15, 0.76);
    // Corner pavilion cupola
    w.addBox(s(0.02), side * 2.72, 0.24, -0.25, 0.65, 0.26, 0.65, 0.56);
    w.addEllipsoid(s(0.015), side * 2.72, 0.42, -0.25, 0.26, 0.20, 0.26, 0.82);
    // Wing front colonnade pillars (4 each)
    for (let c = 0; c < 4; c++) {
      const px = side * (1.52 + c * 0.38);
      w.addFrustum(Math.floor(s(0.05) / 8), -1.36, 0.02, 0.075, 0.062, px, 0.22, 0.78, 0, Math.PI * 2, 8, 0.008);
    }
  }

  // Semicircular central facade & inner gallery wall
  w.addFrustum(s(0.09), -1.36, 0.18, 1.32, 1.32, 0, -0.25, 0.36, Math.PI * 0.05, Math.PI * 0.95);
  // 10 monumental tall Corinthian columns along the central curved portico
  const colBudget = Math.floor(s(0.11) / 10);
  for (let i = 0; i < 10; i++) {
    const a = Math.PI * 0.09 + (i / 9) * (Math.PI * 0.82);
    const px = Math.cos(a) * 1.48;
    const pz = Math.sin(a) * 1.15 - 0.12;
    w.addFrustum(colBudget, -1.36, 0.20, 0.085, 0.068, px, pz, 0.86, 0, Math.PI * 2, 10, 0.01);
  }

  // Prominent portico cornice & overhanging semicircular eaves
  w.addFrustum(s(0.045), 0.16, 0.34, 1.62, 1.54, 0, -0.15, 0.84, 0, Math.PI * 2);
  // Central recessed entablature / upper colonnade terrace
  w.addFrustum(s(0.04), 0.34, 0.62, 1.24, 1.20, 0, -0.22, 0.56);

  // Monumental central circular drum with arched clerestory ribs
  const drumN = s(0.095);
  for (let i = 0; i < drumN; i++) {
    const t = w.rng();
    const ang = w.rng() * Math.PI * 2;
    const pilaster = Math.pow(Math.abs(Math.cos(ang * 8)), 6);
    const r = 0.88 + pilaster * 0.06;
    const y = 0.62 + t * 0.58;
    w.push(Math.cos(ang) * r, y, -0.22 + Math.sin(ang) * r, Math.cos(ang), 0.08, Math.sin(ang), 0.58 + pilaster * 0.34);
  }
  // Drum crown ring
  w.addFrustum(s(0.02), 1.18, 1.28, 0.96, 0.90, 0, -0.22, 0.88);

  // Iconic ribbed hemispherical Supreme Court central dome
  const domeN = s(0.145);
  for (let i = 0; i < domeN; i++) {
    const u = w.rng(); // 0 equator -> 1 apex
    const phi = w.rng() * Math.PI * 2;
    const elev = u * (Math.PI * 0.49);
    const rib = Math.abs(Math.sin(phi * 12));
    const rBase = Math.cos(elev) * 0.88;
    const yBase = 1.26 + Math.sin(elev) * 0.92;
    const r = rBase * (1 + (rib > 0.92 ? 0.025 : 0));
    w.push(
      Math.cos(phi) * r,
      yBase,
      -0.22 + Math.sin(phi) * r,
      Math.cos(phi) * Math.cos(elev),
      Math.sin(elev),
      Math.sin(phi) * Math.cos(elev),
      0.66 + u * 0.24 + (rib > 0.92 ? 0.14 : 0)
    );
  }

  // Slender lotus finial & spire crowning the dome
  w.addFrustum(s(0.015), 2.16, 2.38, 0.13, 0.05, 0, -0.22, 0.95);
  w.addFrustum(s(0.015), 2.38, 2.74, 0.032, 0.008, 0, -0.22, 1.0);

  // Crisp forecourt horizontal accent plane
  w.fillRemainingDust(0.8, 3.2, -1.80, 0.9, 0.36);
  return w;
}

/** 3. LADY JUSTICE — robed classical figure holding twin balance scales & upright sword. */
function buildLadyJustice(count: number): PointCloudWriter {
  const w = new PointCloudWriter(count, 303);
  const s = (frac: number) => Math.floor(count * frac);

  // Stepped classical octagonal-feeling plinth
  w.addFrustum(s(0.075), -2.35, -2.06, 0.96, 0.86, 0, 0, 0.42);
  w.addFrustum(s(0.035), -2.06, -1.94, 0.82, 0.72, 0, 0, 0.68);

  // Sweeping fluted classical draped robe (lower skirt -> hips)
  const skirtN = s(0.28);
  for (let i = 0; i < skirtN; i++) {
    const t = w.rng(); // 0 hem -> 1 waist
    const ang = w.rng() * Math.PI * 2;
    const pleat = Math.sin(ang * 14 + t * 2.2) * 0.048 * (1 - t * 0.45);
    const rx = 0.66 - 0.32 * Math.pow(t, 0.78) + pleat;
    const rz = 0.48 - 0.22 * Math.pow(t, 0.78) + pleat * 0.8;
    const swayX = Math.sin(t * Math.PI) * -0.05;
    const y = -1.94 + t * 2.02;
    const nx = Math.cos(ang);
    const nz = Math.sin(ang);
    w.push(swayX + nx * rx, y, nz * rz, nx, 0.14, nz, 0.48 + (pleat > 0 ? 0.24 : -0.06) + t * 0.14);
  }

  // Sculpted waist sash & draped bodice torso
  w.addFrustum(s(0.04), 0.04, 0.20, 0.34, 0.31, -0.02, 0.02, 0.82); // gilded waist belt
  const torsoN = s(0.13);
  for (let i = 0; i < torsoN; i++) {
    const t = w.rng();
    const ang = w.rng() * Math.PI * 2;
    const rx = 0.30 + 0.14 * t;
    const rz = 0.23 + 0.05 * Math.sin(t * Math.PI);
    const y = 0.18 + t * 0.84;
    const nx = Math.cos(ang);
    const nz = Math.sin(ang);
    w.push(nx * rx, y, nz * rz, nx, 0.15, nz, 0.64 + t * 0.14);
  }

  // Classical diagonal shoulder shawl
  w.addTube(s(0.03), -0.34, 1.02, 0.10, 0.28, 0.18, 0.24, 0.10, 0.12, 0.80);

  // Poised neck, head, subtle hair crown & blindfold band
  w.addFrustum(s(0.015), 1.02, 1.20, 0.12, 0.10, 0, 0.02, 0.72);
  w.addEllipsoid(s(0.06), 0, 1.44, 0.04, 0.20, 0.26, 0.21, 0.80);
  // Crown hair bun
  w.addEllipsoid(s(0.02), 0, 1.62, -0.10, 0.14, 0.12, 0.14, 0.56);
  // Dignified blindfold ribbon across eyes
  w.addFrustum(s(0.022), 1.44, 1.52, 0.215, 0.215, 0, 0.06, 0.98, 0, Math.PI * 2);

  // RIGHT ARM (viewer's left) raised forward-out holding the Balance Scales
  w.addTube(s(0.03), -0.38, 0.96, 0.02, -0.98, 1.06, 0.18, 0.09, 0.065, 0.76);
  w.addTube(s(0.025), -0.98, 1.06, 0.18, -1.24, 1.48, 0.22, 0.065, 0.055, 0.82);

  // ORNATE BALANCE SCALES (center pivot at -1.24, 1.54, 0.22)
  const scX = -1.24, scY = 1.54, scZ = 0.22;
  // Vertical stem & decorative finial
  w.addTube(s(0.015), scX, scY - 0.12, scZ, scX, scY + 0.18, scZ, 0.024, 0.018, 0.95);
  // Horizontal beam (slight elegant poise, balanced)
  w.addTube(s(0.035), scX - 0.68, scY + 0.08, scZ, scX + 0.68, scY + 0.08, scZ, 0.026, 0.026, 0.98);
  // Twin suspended pans with 3 delicate chains each
  for (const panSide of [-1, 1]) {
    const px = scX + panSide * 0.66;
    const beamY = scY + 0.08;
    const panY = scY - 0.72;
    for (let ch = 0; ch < 3; ch++) {
      const ca = (ch / 3) * Math.PI * 2 + 0.3;
      w.addTube(Math.floor(s(0.045) / 6), px, beamY, scZ, px + Math.cos(ca) * 0.25, panY, scZ + Math.sin(ca) * 0.25, 0.011, 0.011, 0.90);
    }
    // Shallow concave weighing pan dish
    const panN = Math.floor(s(0.055) / 2);
    for (let i = 0; i < panN; i++) {
      const r = 0.27 * Math.sqrt(w.rng());
      const a = w.rng() * Math.PI * 2;
      const bowlY = panY - 0.06 * (1 - (r / 0.27) * (r / 0.27));
      w.push(px + Math.cos(a) * r, bowlY, scZ + Math.sin(a) * r, Math.cos(a) * 0.25, 0.9, Math.sin(a) * 0.25, 0.96);
    }
  }

  // LEFT ARM (viewer's right) calmly lowered holding the upright Sword of Justice
  w.addTube(s(0.028), 0.38, 0.96, 0.02, 0.88, 0.22, 0.14, 0.09, 0.065, 0.74);
  w.addTube(s(0.022), 0.88, 0.22, 0.14, 1.06, -0.18, 0.18, 0.065, 0.052, 0.78);

  // Straight double-edged SWORD resting downward toward plinth
  const swTopX = 1.08, swTopY = 0.06, swTopZ = 0.18;
  const swBotX = 1.16, swBotY = -1.96, swBotZ = 0.18;
  // Pommel & hilt
  w.addEllipsoid(s(0.012), swTopX - 0.02, swTopY + 0.12, swTopZ, 0.045, 0.045, 0.045, 0.98);
  w.addTube(s(0.012), swTopX - 0.01, swTopY + 0.09, swTopZ, swTopX, swTopY - 0.16, swTopZ, 0.025, 0.025, 0.92);
  // Crossguard
  w.addTube(s(0.016), swTopX - 0.22, swTopY - 0.16, swTopZ, swTopX + 0.22, swTopY - 0.16, swTopZ, 0.026, 0.026, 0.98);
  // Long gleaming blade
  const bladeN = s(0.055);
  for (let i = 0; i < bladeN; i++) {
    const t = w.rng();
    const x = swTopX + (swBotX - swTopX) * t + (w.rng() - 0.5) * 0.075 * (1 - t * 0.65);
    const y = (swTopY - 0.18) + (swBotY - (swTopY - 0.18)) * t;
    const z = swTopZ + (w.rng() - 0.5) * 0.02;
    w.push(x, y, z, 0, 0, 1, 0.94);
  }

  w.fillRemainingDust(1.1, 2.7, -2.2, 1.85, 0.42);
  return w;
}

/** 4. VAIDH IDENTITY — crisp 3D volumetric monogram "VAIDH" framed by astrolabe rings. */
function buildVaidhWordmark(count: number): PointCloudWriter {
  const w = new PointCloudWriter(count, 404);
  const rng = w.rng;

  // Stroke segments in normalized glyph coordinates (0..1 x, 0..1 y)
  const glyphs: Record<string, Array<[number, number, number, number]>> = {
    V: [
      [0.08, 1.0, 0.5, 0.0],
      [0.5, 0.0, 0.92, 1.0],
    ],
    A: [
      [0.08, 0.0, 0.5, 1.0],
      [0.5, 1.0, 0.92, 0.0],
      [0.26, 0.34, 0.74, 0.34],
    ],
    I: [
      [0.5, 0.0, 0.5, 1.0],
      [0.28, 1.0, 0.72, 1.0],
      [0.28, 0.0, 0.72, 0.0],
    ],
    D: [
      [0.14, 0.0, 0.14, 1.0],
      [0.14, 1.0, 0.58, 0.98],
      [0.58, 0.98, 0.86, 0.72],
      [0.86, 0.72, 0.86, 0.28],
      [0.86, 0.28, 0.58, 0.02],
      [0.58, 0.02, 0.14, 0.0],
    ],
    H: [
      [0.14, 0.0, 0.14, 1.0],
      [0.86, 0.0, 0.86, 1.0],
      [0.14, 0.50, 0.86, 0.50],
    ],
  };

  const letters = ['V', 'A', 'I', 'D', 'H'];
  const letterWidth = 0.82;
  const gap = 0.28;
  const totalW = letters.length * letterWidth + (letters.length - 1) * gap;
  const startX = -totalW * 0.5;
  const textBudget = Math.floor(count * 0.62);
  const perLetter = Math.floor(textBudget / letters.length);

  letters.forEach((ch, li) => {
    const segs = glyphs[ch];
    const ox = startX + li * (letterWidth + gap);
    for (let i = 0; i < perLetter; i++) {
      const seg = segs[Math.floor(rng() * segs.length)];
      const t = rng();
      const px = ox + (seg[0] + (seg[2] - seg[0]) * t) * letterWidth + (rng() - 0.5) * 0.075;
      const py = -0.35 + (seg[1] + (seg[3] - seg[1]) * t) * 1.15 + (rng() - 0.5) * 0.075;
      const pz = (rng() - 0.5) * 0.24;
      w.push(px, py, pz, (rng() - 0.5) * 0.25, 0.2, 0.95, 0.86 + (rng() - 0.5) * 0.16);
    }
  });

  // Twin elegant horizontal editorial rules above & below wordmark
  w.addTube(Math.floor(count * 0.05), -2.75, 1.02, 0, 2.75, 1.02, 0, 0.015, 0.015, 0.94);
  w.addTube(Math.floor(count * 0.05), -2.75, -0.58, 0, 2.75, -0.58, 0, 0.015, 0.015, 0.94);

  // Subtle inclined astrolabe rings encircling the emblem
  const ringBudget = Math.floor(count * 0.19);
  for (let i = 0; i < ringBudget; i++) {
    const a = rng() * Math.PI * 2;
    const outer = i % 2 === 0;
    const r = outer ? 3.25 + (rng() - 0.5) * 0.04 : 2.38 + (rng() - 0.5) * 0.035;
    const tilt = outer ? 0.42 : -0.52;
    const lx = Math.cos(a) * r;
    const ly = Math.sin(a) * r * Math.sin(tilt);
    const lz = Math.sin(a) * r * Math.cos(tilt) - 0.35;
    w.push(lx, ly + 0.22, lz, Math.cos(a), 0.3, Math.sin(a), outer ? 0.52 : 0.78);
  }

  // Minimal triangular scales-point apex jewel above "I"
  w.addEllipsoid(Math.floor(count * 0.02), 0, 1.24, 0, 0.085, 0.085, 0.085, 1.0);
  w.fillRemainingDust(1.6, 3.8, -1.7, 2.0, 0.46);
  return w;
}

export function buildSculptureBuffers(count: number): SculptureBuffers {
  const a = buildAshokaCapital(count);
  const c = buildSupremeCourt(count);
  const l = buildLadyJustice(count);
  const v = buildVaidhWordmark(count);

  const rng = makeRng(909);
  const randomSeed = new Float32Array(count * 3);
  for (let i = 0; i < count * 3; i++) {
    randomSeed[i] = rng();
  }

  return {
    count,
    ashoka: a.pos,
    court: c.pos,
    lady: l.pos,
    vaidh: v.pos,
    ashokaNorm: a.norm,
    courtNorm: c.norm,
    ladyNorm: l.norm,
    vaidhNorm: v.norm,
    ashokaTone: a.tone,
    courtTone: c.tone,
    ladyTone: l.tone,
    vaidhTone: v.tone,
    randomSeed,
  };
}
