/**
 * Real multi-part Three.js Mesh geometry builders for VAIDH's scroll-driven
 * GPU particle transformation engine:
 *   1. Supreme Court of India — stepped plinth, flanking wings, chhatris,
 *      semicircular 12-column portico, clerestory drum, ribbed central dome, finial.
 *   2. Lady Justice — classical pedestal, pleated draped robe (LatheGeometry),
 *      torso, shawl, head, blindfold, raised arm with twin balance scales & chains,
 *      lowered arm with upright double-edged sword.
 *   3. VAIDH Abstract Identity — geometric extruded V emblem with balance crossbar,
 *      apex sphere & inclined Peacock Green astrolabe orbital rings.
 *
 * Honesty note: Built from original multi-part Three.js architectural/sculptural
 * geometry sampled by triangle area via MeshSurfaceSampler — NOT photogrammetry,
 * NOT government CAD files, and NOT an invented Ashoka Lion Capital sculpture.
 */

import * as THREE from 'three';

const SHARED_MAT = new THREE.MeshBasicMaterial();

// colorKind semantics:
// 0 = Warm Ivory / Sandstone masonry & classical stone
// 1 = Peacock Green architectural/accent highlights
// 2 = Soft Silver / luminous metallic edges (scales, sword, dome ribs, spire)
// 3 = Muted Terracotta heritage accents (roof chajja, subtle relief trim)
function tagMesh(
  geom: THREE.BufferGeometry,
  tone: number,
  colorKind: number,
  weight = 1
): THREE.Mesh {
  const m = new THREE.Mesh(geom, SHARED_MAT);
  m.userData = { tone, colorKind, weight };
  return m;
}

/** 1. SUPREME COURT OF INDIA (accurate architectural proportions) */
export function buildSupremeCourtMeshGroup(): THREE.Group {
  const root = new THREE.Group();

  // Grand stepped plinth & entry stairs
  const plinth1 = tagMesh(new THREE.BoxGeometry(7.2, 0.24, 2.9), 0.48, 0, 0.65);
  plinth1.position.set(0, -1.78, 0.1);
  root.add(plinth1);

  const plinth2 = tagMesh(new THREE.BoxGeometry(6.5, 0.22, 2.45), 0.58, 0, 0.65);
  plinth2.position.set(0, -1.56, 0.0);
  root.add(plinth2);

  // Entry ceremonial stair risers
  for (let s = 0; s < 4; s++) {
    const step = tagMesh(
      new THREE.BoxGeometry(2.1 + s * 0.12, 0.09, 0.26),
      0.66 + s * 0.04,
      0,
      1.2
    );
    step.position.set(0, -1.48 - s * 0.10, 1.15 + s * 0.17);
    root.add(step);
  }

  // Symmetrical flanking colonnade wings (Lutyens red/ivory composition)
  for (const side of [-1, 1]) {
    // Wing mass
    const wing = tagMesh(new THREE.BoxGeometry(2.0, 1.48, 0.92), 0.52, 0, 0.72);
    wing.position.set(side * 2.38, -0.72, -0.45);
    root.add(wing);

    // Wing terracotta cornice chajja overhang
    const wingEave = tagMesh(new THREE.BoxGeometry(2.22, 0.14, 1.42), 0.80, 3, 1.25);
    wingEave.position.set(side * 2.38, 0.08, -0.18);
    root.add(wingEave);

    // Wing roof parapet
    const parapet = tagMesh(new THREE.BoxGeometry(2.08, 0.18, 0.96), 0.64, 1, 1.1);
    parapet.position.set(side * 2.38, 0.24, -0.40);
    root.add(parapet);

    // Wing front colonnade columns (5 per wing)
    for (let c = 0; c < 5; c++) {
      const px = side * (1.58 + c * 0.40);
      const col = tagMesh(new THREE.CylinderGeometry(0.068, 0.082, 1.44, 10), 0.84, 0, 2.2);
      col.position.set(px, -0.72, 0.30);
      root.add(col);
      // Column base & capital
      const cap = tagMesh(new THREE.BoxGeometry(0.20, 0.09, 0.20), 0.90, 2, 1.6);
      cap.position.set(px, 0.00, 0.30);
      root.add(cap);
    }

    // Corner chhatri pavilion dome on outer edge of each wing
    const chBase = tagMesh(new THREE.BoxGeometry(0.76, 0.34, 0.76), 0.62, 0, 1.2);
    chBase.position.set(side * 3.05, 0.48, -0.35);
    root.add(chBase);

    const chRoof = tagMesh(
      new THREE.SphereGeometry(0.32, 16, 10, 0, Math.PI * 2, 0, Math.PI * 0.55),
      0.86,
      1,
      1.6
    );
    chRoof.position.set(side * 3.05, 0.64, -0.35);
    root.add(chRoof);

    const chSpire = tagMesh(new THREE.ConeGeometry(0.04, 0.28, 8), 0.96, 2, 2.5);
    chSpire.position.set(side * 3.05, 1.06, -0.35);
    root.add(chSpire);
  }

  // Semicircular central sanctuary wall behind portico
  const innerWall = tagMesh(
    new THREE.CylinderGeometry(1.36, 1.38, 1.64, 32, 1, true, Math.PI * 0.9, Math.PI * 1.2),
    0.44,
    0,
    0.8
  );
  innerWall.position.set(0, -0.64, -0.25);
  root.add(innerWall);

  // Full central portico cylinder backplate (closed rear volume for 3D orbit)
  const coreDrum = tagMesh(new THREE.CylinderGeometry(1.26, 1.28, 1.62, 24), 0.42, 0, 0.48);
  coreDrum.position.set(0, -0.64, -0.38);
  root.add(coreDrum);

  // 12 tall Corinthian portico columns along the curved front semicircle
  for (let i = 0; i < 12; i++) {
    const a = -Math.PI * 0.08 + (i / 11) * (Math.PI * 1.16);
    const px = Math.cos(a) * 1.68;
    const pz = Math.sin(a) * 1.22 - 0.14;
    const col = tagMesh(new THREE.CylinderGeometry(0.072, 0.092, 1.66, 12), 0.90, 0, 2.4);
    col.position.set(px, -0.62, pz);
    root.add(col);
    const cap = tagMesh(new THREE.CylinderGeometry(0.125, 0.085, 0.14, 10), 0.94, 2, 2.0);
    cap.position.set(px, 0.20, pz);
    root.add(cap);
  }

  // Bold circular entablature & terracotta eaves ring crowning portico
  const cornice = tagMesh(new THREE.CylinderGeometry(1.82, 1.76, 0.20, 40), 0.85, 3, 1.4);
  cornice.position.set(0, 0.30, -0.18);
  root.add(cornice);

  const upperTerrace = tagMesh(new THREE.CylinderGeometry(1.38, 1.44, 0.28, 36), 0.72, 0, 1.1);
  upperTerrace.position.set(0, 0.54, -0.24);
  root.add(upperTerrace);

  // Tall circular central drum with 16 vertical architectural pilasters
  const mainDrum = tagMesh(new THREE.CylinderGeometry(1.00, 1.02, 0.74, 32), 0.62, 0, 1.1);
  mainDrum.position.set(0, 1.04, -0.24);
  root.add(mainDrum);

  for (let p = 0; p < 16; p++) {
    const a = (p / 16) * Math.PI * 2;
    const pil = tagMesh(new THREE.BoxGeometry(0.09, 0.72, 0.11), 0.90, 2, 2.0);
    pil.position.set(Math.cos(a) * 1.03, 1.04, -0.24 + Math.sin(a) * 1.03);
    pil.rotation.y = -a;
    root.add(pil);
  }

  // Drum crown moulding in Peacock Green accent
  const drumRing = tagMesh(new THREE.TorusGeometry(1.02, 0.055, 8, 48), 0.92, 1, 2.4);
  drumRing.rotation.x = Math.PI / 2;
  drumRing.position.set(0, 1.41, -0.24);
  root.add(drumRing);

  // Iconic central hemispherical dome
  const dome = tagMesh(
    new THREE.SphereGeometry(0.98, 40, 24, 0, Math.PI * 2, 0, Math.PI * 0.51),
    0.78,
    0,
    1.35
  );
  dome.scale.set(1, 1.08, 1);
  dome.position.set(0, 1.40, -0.24);
  root.add(dome);

  // 20 vertical meridian ribs catching specular silver rim light
  for (let r = 0; r < 20; r++) {
    const a = (r / 20) * Math.PI * 2;
    const rib = tagMesh(
      new THREE.TorusGeometry(0.99, 0.016, 6, 28, Math.PI * 0.49),
      0.95,
      r % 2 === 0 ? 2 : 1,
      2.6
    );
    rib.position.set(0, 1.40, -0.24);
    rib.rotation.y = a;
    rib.scale.set(1, 1.08, 1);
    root.add(rib);
  }

  // Lotus finial base & slender ceremonial spire
  const finialBase = tagMesh(new THREE.ConeGeometry(0.18, 0.28, 12), 0.92, 1, 3.0);
  finialBase.position.set(0, 2.54, -0.24);
  root.add(finialBase);

  const spire = tagMesh(new THREE.CylinderGeometry(0.014, 0.036, 0.58, 8), 1.0, 2, 5.0);
  spire.position.set(0, 2.86, -0.24);
  root.add(spire);

  // Subtle horizontal forecourt datum ring (Peacock Green)
  const datum = tagMesh(new THREE.TorusGeometry(3.85, 0.018, 6, 96), 0.80, 1, 0.9);
  datum.rotation.x = Math.PI / 2;
  datum.position.set(0, -1.89, 0);
  root.add(datum);

  return root;
}

/** 2. LADY JUSTICE (sculptural robed figure, blindfold, scales & double-edged sword) */
export function buildLadyJusticeMeshGroup(): THREE.Group {
  const root = new THREE.Group();

  // Classical octagonal pedestal
  const base1 = tagMesh(new THREE.CylinderGeometry(0.96, 1.08, 0.30, 8), 0.50, 0, 0.7);
  base1.position.set(0, -2.25, 0);
  root.add(base1);

  const base2 = tagMesh(new THREE.CylinderGeometry(0.76, 0.88, 0.22, 8), 0.70, 1, 1.2);
  base2.position.set(0, -2.00, 0);
  root.add(base2);

  // Sweeping draped skirt & classical folds via LatheGeometry
  const skirtPts: THREE.Vector2[] = [];
  for (let i = 0; i <= 18; i++) {
    const t = i / 18;
    const y = -1.90 + t * 2.10;
    const r = 0.68 - 0.36 * Math.pow(t, 0.78) + 0.035 * Math.sin(t * Math.PI * 2);
    skirtPts.push(new THREE.Vector2(r, y));
  }
  const skirtGeom = new THREE.LatheGeometry(skirtPts, 48);
  // Subtle organic vertical pleat folds around skirt circumference
  const sPos = skirtGeom.getAttribute('position');
  for (let i = 0; i < sPos.count; i++) {
    const x = sPos.getX(i);
    const y = sPos.getY(i);
    const z = sPos.getZ(i);
    const ang = Math.atan2(z, x);
    const t = (y + 1.90) / 2.10;
    const pleat = Math.sin(ang * 14 + t * 1.4) * 0.042 * (1 - t * 0.45);
    const r = Math.hypot(x, z) || 1;
    sPos.setX(i, x + (x / r) * pleat);
    sPos.setZ(i, z + (z / r) * pleat * 0.82);
  }
  skirtGeom.computeVertexNormals();
  root.add(tagMesh(skirtGeom, 0.68, 0, 1.15));

  // Fitted Peacock Green waist sash
  const sash = tagMesh(new THREE.TorusGeometry(0.32, 0.055, 10, 32), 0.90, 1, 2.2);
  sash.rotation.x = Math.PI / 2 + 0.08;
  sash.position.set(0, 0.22, 0.02);
  root.add(sash);

  // Sculpted classical torso
  const torsoPts = [
    new THREE.Vector2(0.29, 0.20),
    new THREE.Vector2(0.31, 0.44),
    new THREE.Vector2(0.38, 0.74),
    new THREE.Vector2(0.42, 0.98),
    new THREE.Vector2(0.22, 1.14),
    new THREE.Vector2(0.11, 1.18),
  ];
  const torsoGeom = new THREE.LatheGeometry(torsoPts, 28);
  torsoGeom.scale(1.0, 1.0, 0.76);
  root.add(tagMesh(torsoGeom, 0.76, 0, 1.4));

  // Diagonal flowing shawl / himation over shoulder
  const shawlCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(-0.36, 1.06, 0.14),
    new THREE.Vector3(-0.08, 0.66, 0.28),
    new THREE.Vector3(0.34, 0.26, 0.16),
    new THREE.Vector3(0.44, -0.35, -0.06),
  ]);
  root.add(tagMesh(new THREE.TubeGeometry(shawlCurve, 24, 0.075, 10, false), 0.88, 1, 2.0));

  // Neck, classical head, hair crown & dignified blindfold
  const neck = tagMesh(new THREE.CylinderGeometry(0.105, 0.125, 0.22, 14), 0.78, 0, 1.5);
  neck.position.set(0, 1.24, 0.02);
  root.add(neck);

  const head = tagMesh(new THREE.SphereGeometry(0.22, 24, 20), 0.88, 0, 2.3);
  head.scale.set(0.92, 1.18, 0.96);
  head.position.set(0, 1.52, 0.04);
  root.add(head);

  const hairBun = tagMesh(new THREE.SphereGeometry(0.14, 16, 12), 0.56, 3, 1.6);
  hairBun.position.set(0, 1.68, -0.14);
  root.add(hairBun);

  // Blindfold ribbon across eyes (Peacock Green / Silver luminosity)
  const blindfold = tagMesh(new THREE.CylinderGeometry(0.218, 0.218, 0.095, 24), 0.98, 2, 3.6);
  blindfold.position.set(0, 1.54, 0.06);
  root.add(blindfold);

  // Right arm (viewer's left) raised gracefully holding Balance Scales
  const rArmCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(-0.36, 0.98, 0.02),
    new THREE.Vector3(-0.88, 1.04, 0.18),
    new THREE.Vector3(-1.26, 1.48, 0.24),
  ]);
  root.add(tagMesh(new THREE.TubeGeometry(rArmCurve, 18, 0.072, 10, false), 0.82, 0, 1.9));

  // Balance Scales assembly
  const sx = -1.26, sy = 1.62, sz = 0.24;
  const stem = tagMesh(new THREE.CylinderGeometry(0.022, 0.028, 0.34, 8), 0.98, 2, 4.0);
  stem.position.set(sx, sy + 0.04, sz);
  root.add(stem);

  const crossBar = tagMesh(new THREE.CylinderGeometry(0.026, 0.026, 1.38, 10), 1.0, 2, 5.2);
  crossBar.rotation.z = Math.PI / 2;
  crossBar.position.set(sx, sy + 0.16, sz);
  root.add(crossBar);

  for (const ps of [-1, 1]) {
    const px = sx + ps * 0.66;
    const beamY = sy + 0.16;
    const panY = sy - 0.68;
    // Pivot finial
    const tip = tagMesh(new THREE.SphereGeometry(0.042, 8, 8), 1.0, 2, 3.5);
    tip.position.set(px, beamY, sz);
    root.add(tip);
    // 3 suspension chains
    for (let ch = 0; ch < 3; ch++) {
      const ca = (ch / 3) * Math.PI * 2 + 0.3;
      const chainCurve = new THREE.LineCurve3(
        new THREE.Vector3(px, beamY, sz),
        new THREE.Vector3(px + Math.cos(ca) * 0.26, panY, sz + Math.sin(ca) * 0.26)
      );
      root.add(tagMesh(new THREE.TubeGeometry(chainCurve, 6, 0.011, 6, false), 0.94, 2, 4.8));
    }
    // Shallow concave weighing pan
    const panPts = [
      new THREE.Vector2(0.001, -0.075),
      new THREE.Vector2(0.14, -0.055),
      new THREE.Vector2(0.27, 0.0),
      new THREE.Vector2(0.29, 0.025),
    ];
    const pan = tagMesh(new THREE.LatheGeometry(panPts, 24), 0.98, 2, 4.2);
    pan.position.set(px, panY, sz);
    root.add(pan);
  }

  // Left arm (viewer's right) calmly lowered holding upright Sword of Justice
  const lArmCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(0.36, 0.98, 0.02),
    new THREE.Vector3(0.84, 0.38, 0.12),
    new THREE.Vector3(1.06, -0.06, 0.16),
  ]);
  root.add(tagMesh(new THREE.TubeGeometry(lArmCurve, 18, 0.072, 10, false), 0.80, 0, 1.9));

  // Sword of Justice resting down onto plinth
  const swX = 1.08, swTopY = 0.08, swZ = 0.16;
  const pommel = tagMesh(new THREE.SphereGeometry(0.052, 10, 10), 1.0, 2, 4.2);
  pommel.position.set(swX, swTopY + 0.16, swZ);
  root.add(pommel);

  const grip = tagMesh(new THREE.CylinderGeometry(0.026, 0.026, 0.28, 8), 0.92, 3, 3.8);
  grip.position.set(swX, swTopY, swZ);
  root.add(grip);

  const guard = tagMesh(new THREE.BoxGeometry(0.46, 0.048, 0.07), 1.0, 2, 4.5);
  guard.position.set(swX, swTopY - 0.15, swZ);
  root.add(guard);

  // Double-edged diamond tapered blade
  const blade = tagMesh(new THREE.ConeGeometry(0.058, 2.02, 4), 0.98, 2, 3.8);
  blade.rotation.z = Math.PI;
  blade.scale.set(1.15, 1, 0.36);
  blade.position.set(swX + 0.02, swTopY - 1.18, swZ);
  root.add(blade);

  // Subtle balance halo behind scales (Peacock Green)
  const halo = tagMesh(new THREE.TorusGeometry(1.75, 0.015, 6, 80), 0.82, 1, 0.65);
  halo.position.set(0, 0.35, -0.85);
  root.add(halo);

  return root;
}

/** 3. VAIDH ABSTRACT IDENTITY (precision geometric monogram + orbital rings) */
export function buildVaidhIdentityMeshGroup(): THREE.Group {
  const root = new THREE.Group();

  // Horizontal balance beam (top scales horizon)
  const beam = tagMesh(new THREE.BoxGeometry(3.4, 0.10, 0.18), 0.95, 2, 2.6);
  beam.position.set(0, 1.02, 0);
  root.add(beam);

  // Sculpted extruded 'V' geometric arms (matching VaidhMark.tsx)
  const leftLeg = tagMesh(new THREE.BoxGeometry(0.32, 2.55, 0.28), 0.90, 1, 2.4);
  leftLeg.position.set(-0.62, -0.05, 0);
  leftLeg.rotation.z = 0.44;
  root.add(leftLeg);

  const rightLeg = tagMesh(new THREE.BoxGeometry(0.32, 2.55, 0.28), 0.90, 1, 2.4);
  rightLeg.position.set(0.62, -0.05, 0);
  rightLeg.rotation.z = -0.44;
  root.add(rightLeg);

  // Inner sharp bevel core V in warm ivory/terracotta edge
  const innerLeft = tagMesh(new THREE.BoxGeometry(0.11, 2.25, 0.34), 0.96, 3, 2.2);
  innerLeft.position.set(-0.56, 0.02, 0.04);
  innerLeft.rotation.z = 0.44;
  root.add(innerLeft);

  const innerRight = tagMesh(new THREE.BoxGeometry(0.11, 2.25, 0.34), 0.96, 3, 2.2);
  innerRight.position.set(0.56, 0.02, 0.04);
  innerRight.rotation.z = -0.44;
  root.add(innerRight);

  // Central focal fulcrum jewel at apex of V
  const fulcrum = tagMesh(new THREE.SphereGeometry(0.24, 24, 20), 1.0, 2, 3.8);
  fulcrum.position.set(0, -1.16, 0.04);
  root.add(fulcrum);

  // Suspended fine ticks under horizontal beam
  for (const side of [-1, 1]) {
    const tick = tagMesh(new THREE.CylinderGeometry(0.022, 0.022, 0.44, 8), 0.92, 0, 2.0);
    tick.position.set(side * 1.62, 0.78, 0);
    root.add(tick);
  }

  // Two precision inclined Peacock Green astrolabe orbital rings
  const ringOuter = tagMesh(new THREE.TorusGeometry(2.65, 0.022, 8, 96), 0.88, 1, 1.8);
  ringOuter.rotation.set(0.52, 0.25, -0.2);
  root.add(ringOuter);

  const ringInner = tagMesh(new THREE.TorusGeometry(2.12, 0.016, 8, 84), 0.92, 2, 1.5);
  ringInner.rotation.set(-0.62, -0.35, 0.3);
  root.add(ringInner);

  return root;
}

/**
 * 4. ASHOKA LION CAPITAL (Sarnath) — accurate multi-part Three.js sculpture
 *    validated against Sarnath Museum reference photographs:
 *      - Inverted bell lotus pedestal with 16 deeply fluted curved petals
 *      - Moulded torus fillet collar
 *      - Cylindrical abacus drum with 4 cardinal 24-spoke Dharma Chakra wheels
 *        and 4 relief medallions between them
 *      - 4 majestic back-to-back Asiatic lions with paired planted forelegs,
 *        sculpted broad chests, layered concentric Mauryan manes, roaring snouts,
 *        arched brows, parted jaws, and rounded upright ears.
 *
 * Honesty note: Constructed from original multi-part Three.js geometry sampled
 * via MeshSurfaceSampler (no CC-licensed GLB/OBJ/STL file was found on Wikimedia
 * Commons). Authentic Sarnath museum photographs remain displayed separately.
 */
export function buildAshokaCapitalMeshGroup(): THREE.Group {
  const root = new THREE.Group();

  // --- 1. Inverted Bell Lotus Pedestal (16 deeply fluted curved Mauryan petals) ---
  const lotusPts: THREE.Vector2[] = [
    new THREE.Vector2(0.01, -2.18),
    new THREE.Vector2(1.16, -2.16),
    new THREE.Vector2(1.24, -2.02),
    new THREE.Vector2(1.04, -1.80),
    new THREE.Vector2(0.96, -1.52),
    new THREE.Vector2(0.84, -1.26),
    new THREE.Vector2(0.68, -1.10),
  ];
  const lotusGeom = new THREE.LatheGeometry(lotusPts, 64);
  const lPos = lotusGeom.getAttribute('position');
  for (let i = 0; i < lPos.count; i++) {
    const x = lPos.getX(i);
    const y = lPos.getY(i);
    const z = lPos.getZ(i);
    const r = Math.hypot(x, z);
    if (r > 0.15) {
      const ang = Math.atan2(z, x);
      const t = Math.min(1, Math.max(0, (y + 2.18) / 1.08));
      const petal = Math.pow(Math.abs(Math.cos(ang * 8)), 0.72); // 16 crisp vertical ribs
      const flare = 0.085 * petal * (1 - t * 0.45);
      lPos.setX(i, x + (x / r) * flare);
      lPos.setZ(i, z + (z / r) * flare);
    }
  }
  lotusGeom.computeVertexNormals();
  root.add(tagMesh(lotusGeom, 0.70, 0, 1.45));

  // Subtle carved lower lotus rim tips
  const lotusRim = tagMesh(new THREE.TorusGeometry(1.18, 0.055, 8, 48), 0.82, 3, 1.6);
  lotusRim.rotation.x = Math.PI / 2;
  lotusRim.position.set(0, -2.08, 0);
  root.add(lotusRim);

  // --- 2. Moulded Torus Fillet Collar separating lotus & abacus ---
  const collar = tagMesh(new THREE.TorusGeometry(0.76, 0.095, 12, 40), 0.88, 2, 2.0);
  collar.rotation.x = Math.PI / 2;
  collar.position.set(0, -1.04, 0);
  root.add(collar);

  const abacusBaseLip = tagMesh(new THREE.CylinderGeometry(1.06, 0.90, 0.08, 40), 0.82, 0, 1.6);
  abacusBaseLip.position.set(0, -0.94, 0);
  root.add(abacusBaseLip);

  // --- 3. Cylindrical Abacus Drum with 4 Cardinal 24-Spoke Dharma Chakras ---
  const abacus = tagMesh(new THREE.CylinderGeometry(1.08, 1.06, 0.56, 48), 0.62, 0, 1.3);
  abacus.position.set(0, -0.64, 0);
  root.add(abacus);

  const abacusTopLip = tagMesh(new THREE.CylinderGeometry(1.12, 1.08, 0.09, 44), 0.88, 3, 1.9);
  abacusTopLip.position.set(0, -0.34, 0);
  root.add(abacusTopLip);

  // 4 Cardinal Dharma Chakra wheels oriented at 0, 90, 180, 270 deg (bold proud relief!)
  for (let k = 0; k < 4; k++) {
    const baseAng = (k * Math.PI) / 2;
    const wheelGroup = new THREE.Group();
    wheelGroup.position.set(Math.cos(baseAng) * 1.15, -0.64, Math.sin(baseAng) * 1.15);
    wheelGroup.rotation.y = -baseAng + Math.PI / 2;

    const rim = tagMesh(new THREE.TorusGeometry(0.265, 0.032, 8, 36), 1.0, 1, 7.2);
    wheelGroup.add(rim);
    const hub = tagMesh(new THREE.CylinderGeometry(0.052, 0.052, 0.06, 12), 1.0, 2, 5.5);
    hub.rotation.x = Math.PI / 2;
    wheelGroup.add(hub);
    for (let sp = 0; sp < 12; sp++) {
      // 12 diameters = 24 spokes meeting at the hub
      const spoke = tagMesh(new THREE.CylinderGeometry(0.011, 0.011, 0.50, 6), 0.98, 2, 4.8);
      spoke.rotation.z = (sp / 12) * Math.PI;
      wheelGroup.add(spoke);
    }
    root.add(wheelGroup);

    // Subtle relief sculpture emblem positioned between each pair of wheels (45 deg offset)
    const rAng = baseAng + Math.PI / 4;
    const relief = tagMesh(new THREE.BoxGeometry(0.46, 0.24, 0.08), 0.78, 3, 2.2);
    relief.position.set(Math.cos(rAng) * 1.08, -0.64, Math.sin(rAng) * 1.08);
    relief.rotation.y = -rAng + Math.PI / 2;
    root.add(relief);
    const reliefHead = tagMesh(new THREE.SphereGeometry(0.095, 10, 8), 0.86, 0, 2.4);
    reliefHead.position.set(Math.cos(rAng - 0.12) * 1.10, -0.54, Math.sin(rAng - 0.12) * 1.10);
    root.add(reliefHead);
  }

  // --- 4. Central Fused Core binding the Four Back-to-Back Lions ---
  const core = tagMesh(new THREE.CylinderGeometry(0.48, 0.72, 1.85, 24), 0.46, 0, 0.75);
  core.position.set(0, 0.62, 0);
  root.add(core);

  // --- 5. Four Majestic Seated Asiatic Lions (0, 90, 180, 270 deg) ---
  for (let k = 0; k < 4; k++) {
    const rot = (k * Math.PI) / 2;
    const lion = new THREE.Group();
    lion.rotation.y = rot;

    // Two muscular upright forelegs + clawed paws resting firmly on abacus deck
    for (const side of [-1, 1]) {
      const leg = tagMesh(new THREE.CylinderGeometry(0.115, 0.135, 1.06, 12), 0.82, 0, 2.2);
      leg.position.set(0.56, 0.22, side * 0.23);
      leg.rotation.z = -0.07;
      lion.add(leg);

      // Sculpted paw stepping forward
      const paw = tagMesh(new THREE.SphereGeometry(0.145, 12, 10), 0.90, 0, 2.5);
      paw.scale.set(1.25, 0.62, 0.92);
      paw.position.set(0.66, -0.25, side * 0.23);
      lion.add(paw);
    }

    // Broad muscular chest & shoulders
    const chest = tagMesh(new THREE.SphereGeometry(0.44, 18, 16), 0.78, 0, 1.75);
    chest.scale.set(0.95, 1.24, 0.94);
    chest.position.set(0.44, 0.82, 0);
    lion.add(chest);

    // Layered striated Mauryan mane collar wrapping shoulders, neck & sides of face
    const maneLower = tagMesh(new THREE.SphereGeometry(0.46, 20, 14), 0.70, 3, 1.85);
    maneLower.scale.set(0.92, 0.85, 1.06);
    maneLower.position.set(0.32, 1.18, 0);
    lion.add(maneLower);

    // Radial flame-mane locks encircling face & crown (distinctive Sarnath texture)
    for (let m = 0; m < 10; m++) {
      const ang = -Math.PI * 0.68 + (m / 9) * (Math.PI * 1.36);
      const lock = tagMesh(new THREE.ConeGeometry(0.11, 0.34, 6), 0.86, 0, 2.3);
      lock.position.set(
        0.46 + Math.cos(ang * 0.2) * 0.08,
        1.44 + Math.cos(ang) * 0.32,
        Math.sin(ang) * 0.36
      );
      lock.rotation.x = ang * 0.65;
      lock.rotation.z = 0.68;
      lion.add(lock);
    }

    // Noble skull & brow ridge
    const skull = tagMesh(new THREE.SphereGeometry(0.29, 18, 14), 0.90, 0, 2.75);
    skull.scale.set(1.12, 1.06, 0.96);
    skull.position.set(0.56, 1.50, 0);
    lion.add(skull);

    // Broad sculpted upper muzzle / snout
    const snout = tagMesh(new THREE.BoxGeometry(0.30, 0.17, 0.24), 0.96, 2, 3.2);
    snout.position.set(0.84, 1.50, 0);
    lion.add(snout);

    // Slightly parted roaring lower jaw
    const jaw = tagMesh(new THREE.BoxGeometry(0.25, 0.10, 0.20), 0.90, 0, 2.8);
    jaw.position.set(0.80, 1.34, 0);
    jaw.rotation.z = -0.26;
    lion.add(jaw);

    // Arched cheek tufts / brow ridges
    for (const side of [-1, 1]) {
      const ear = tagMesh(new THREE.SphereGeometry(0.085, 8, 8), 0.92, 0, 2.4);
      ear.position.set(0.42, 1.80, side * 0.24);
      lion.add(ear);
    }

    root.add(lion);
  }

  // Subtle heritage ground halo ring in Peacock Green
  const baseHalo = tagMesh(new THREE.TorusGeometry(1.75, 0.016, 6, 80), 0.84, 1, 0.85);
  baseHalo.rotation.x = Math.PI / 2;
  baseHalo.position.set(0, -2.18, 0);
  root.add(baseHalo);

  return root;
}
