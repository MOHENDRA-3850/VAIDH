/**
 * Custom GLSL vertex & fragment shaders for VAIDH's glitch-free, single-pass,
 * spatially-coherent particle experience:
 *   0.00 -> 0.16 : Clean symmetric architectural meridian ring -> Supreme Court (ONCE)
 *   0.16 -> 0.30 : Supreme Court Hold (interactive mouse/touch orbit enabled)
 *   0.30 -> 0.44 : Smooth cohesive disintegration ribbon -> intermediate veil
 *   0.44 -> 0.56 : Lady Justice emerges smoothly from the same veil
 *   0.56 -> 0.66 : Lady Justice Hold (interactive mouse/touch orbit enabled)
 *   0.66 -> 0.74 : Lady Justice flattens smoothly into front-facing 2D veil
 *   0.74 -> 0.84 : Exact 2D Ashoka Lion Capital dot-art formation (z = 0, un-rotated!)
 *   0.84 -> 0.90 : Exact 2D Ashoka Lion Capital Hold (pure crisp illustration)
 *   0.90 -> 0.96 : Smooth convergence -> VAIDH geometric emblem
 *   0.96 -> 1.00 : VAIDH Identity Hold
 *
 * Total vertex attributes: 11 (<= 16 WebGL hardware limit on all desktop/mobile GPUs).
 * Every stage boundary is C0-continuous with zero teleportation or opacity drops!
 */

export const PARTICLE_VERTEX_SHADER = /* glsl */ `
  uniform float uTime;
  uniform float uProgress;
  uniform float uPixelRatio;
  uniform float uBaseSize;
  uniform float uReducedMotion;
  uniform float uMobile;

  attribute vec3 aLadyPos;
  attribute vec3 aAshokaPos;
  attribute vec3 aVaidhPos;

  attribute vec3 aCourtNorm;
  attribute vec3 aLadyNorm;
  attribute vec3 aAshokaNorm;
  attribute vec3 aVaidhNorm;

  // Packed into two vec4 buffers (11 attributes total)
  attribute vec4 aTones; // x=court, y=lady, z=ashoka, w=vaidh
  attribute vec4 aKinds; // x=court, y=lady, z=ashoka, w=vaidh
  attribute vec3 aSeed;

  varying float vTone;
  varying float vKind;
  varying float vLight;
  varying float vAlpha;
  varying float vSharpMode; // 1.0 during 2D Ashoka illustration for crisp ink-like dots

  float easeInOutCubic(float t) {
    float x = clamp(t, 0.0, 1.0);
    return x < 0.5 ? 4.0 * x * x * x : 1.0 - pow(-2.0 * x + 2.0, 3.0) * 0.5;
  }

  // Calm, deliberate architectural blueprint constellation for the opening frame (zero stray corner dots!)
  vec3 cleanInitialRing(vec3 seed) {
    float ang = seed.x * 6.2831853;
    float ringChoice = seed.y;
    if (ringChoice < 0.55) {
      // Primary crisp meridian circle
      float r = 1.62 + (seed.z - 0.5) * 0.08;
      return vec3(cos(ang) * r, sin(ang) * r, (seed.z - 0.5) * 0.14);
    } else if (ringChoice < 0.82) {
      // Inner subtle concentric arc
      float r = 0.96 + (seed.z - 0.5) * 0.06;
      return vec3(cos(ang) * r, sin(ang) * r, 0.08);
    } else {
      // Restrained architectural horizontal datum horizon line
      float x = (seed.x - 0.5) * 4.4;
      float y = -1.62 + (seed.z - 0.5) * 0.05;
      return vec3(x, y, 0.0);
    }
  }

  // Tight, coherent mid-flow ribbon derived strictly from endpoints (no chaotic screen-wide explosions!)
  vec3 coherentFlowMid(vec3 a, vec3 b, vec3 seed, float sideSign) {
    vec3 mid = (a + b) * 0.5;
    float arcAng = seed.x * 3.14159265 + mid.y * 0.8;
    float swirl = 0.42 + seed.y * 0.48;
    return mid + vec3(
      sin(arcAng) * swirl * sideSign,
      cos(seed.z * 6.2831853) * 0.28,
      cos(arcAng) * swirl * 0.55
    );
  }

  void main() {
    float p = clamp(uProgress, 0.0, 1.0);
    float tMotion = uReducedMotion > 0.5 ? 0.0 : uTime;

    vec3 courtPos = position;
    vec3 initPos = cleanInitialRing(aSeed);
    vec3 mid1 = coherentFlowMid(courtPos, aLadyPos, aSeed, 1.0);
    vec3 mid2 = coherentFlowMid(aLadyPos, aAshokaPos, aSeed, -1.0);
    mid2.z *= 0.25; // gracefully flatten toward the 2D Ashoka plane

    float cT = aTones.x; float lT = aTones.y; float asT = aTones.z; float vaT = aTones.w;
    float cK = aKinds.x; float lK = aKinds.y; float asK = aKinds.z; float vaK = aKinds.w;

    vec3 pos = courtPos;
    vec3 nrm = aCourtNorm;
    float tone = cT;
    float kind = cK;
    float sharpMode = 0.0;
    float morphGlow = 0.0;

    if (p < 0.16) {
      // STAGE A: Clean initial architectural ring -> Supreme Court (STRICTLY ONCE!)
      float t = easeInOutCubic(p / 0.16);
      pos = mix(initPos, courtPos, t);
      nrm = aCourtNorm;
      tone = mix(0.75, cT, t);
      kind = t < 0.25 ? 1.0 : cK;
      morphGlow = (1.0 - t) * 0.28;
    } else if (p < 0.30) {
      // STAGE A HOLD: Completed Supreme Court (interactive orbit active)
      pos = courtPos;
      nrm = aCourtNorm;
      tone = cT;
      kind = cK;
    } else if (p < 0.44) {
      // STAGE B: Cohesive Supreme Court disintegration -> mid1 (continuous at 0.30 & 0.44!)
      float t = easeInOutCubic((p - 0.30) / 0.14);
      pos = mix(courtPos, mid1, t);
      nrm = normalize(mix(aCourtNorm, aLadyNorm, t * 0.5));
      tone = mix(cT, lT, t * 0.5);
      kind = cK;
      morphGlow = t * 0.26;
    } else if (p < 0.56) {
      // STAGE C: Lady Justice formation from mid1 -> aLadyPos (ZERO jump!)
      float t = easeInOutCubic((p - 0.44) / 0.12);
      pos = mix(mid1, aLadyPos, t);
      nrm = normalize(mix(aCourtNorm, aLadyNorm, 0.5 + t * 0.5));
      tone = mix(cT, lT, 0.5 + t * 0.5);
      kind = t < 0.45 ? cK : lK;
      morphGlow = (1.0 - t) * 0.26;
    } else if (p < 0.66) {
      // STAGE C HOLD: Completed Lady Justice (interactive orbit active)
      pos = aLadyPos;
      nrm = aLadyNorm;
      tone = lT;
      kind = lK;
    } else if (p < 0.74) {
      // Lady Justice smooth cohesive disintegration -> mid2
      float t = easeInOutCubic((p - 0.66) / 0.08);
      pos = mix(aLadyPos, mid2, t);
      nrm = normalize(mix(aLadyNorm, vec3(0.0, 0.0, 1.0), t));
      tone = mix(lT, asT, t * 0.5);
      kind = lK;
      sharpMode = t * 0.35;
      morphGlow = t * 0.20;
    } else if (p < 0.84) {
      // STAGE D: Exact 2D Ashoka Lion Capital dot-art formation (z -> 0!)
      float t = easeInOutCubic((p - 0.74) / 0.10);
      pos = mix(mid2, aAshokaPos, t);
      nrm = vec3(0.0, 0.0, 1.0);
      tone = mix(lT, asT, 0.5 + t * 0.5);
      kind = t < 0.32 ? lK : asK;
      sharpMode = 0.35 + t * 0.65;
    } else if (p < 0.90) {
      // STAGE D HOLD: Pure front-facing 2D Ashoka Lion Capital dot-art (NO rotation!)
      pos = aAshokaPos;
      nrm = vec3(0.0, 0.0, 1.0);
      tone = asT;
      kind = asK;
      sharpMode = 1.0;
    } else if (p < 0.96) {
      // Transition: Ashoka 2D -> VAIDH geometric identity
      float t = easeInOutCubic((p - 0.90) / 0.06);
      pos = mix(aAshokaPos, aVaidhPos, t);
      nrm = normalize(mix(vec3(0.0, 0.0, 1.0), aVaidhNorm, t));
      tone = mix(asT, vaT, t);
      kind = t < 0.45 ? asK : vaK;
      sharpMode = 1.0 - t;
      morphGlow = sin(t * 3.14159265) * 0.22;
    } else {
      // STAGE E: VAIDH identity hold
      pos = aVaidhPos;
      nrm = aVaidhNorm;
      tone = vaT;
      kind = vaK;
    }

    // Ultra-gentle breathing micro-drift (suppressed on flat 2D Ashoka artwork so lines stay razor crisp!)
    if (uReducedMotion < 0.5) {
      float calmFactor = 1.0 - sharpMode;
      float breathe = sin(tMotion * 0.85 + aSeed.x * 14.0) * 0.011 * calmFactor;
      pos += nrm * breathe;
      // Subtle peaceful glint wave on 2D Ashoka without displacing geometry!
      if (p < 0.16) {
        pos.y += sin(tMotion * 0.5 + aSeed.x * 6.28) * 0.025 * (1.0 - p / 0.16);
      }
    }

    // Lighting: flat luminous clarity on 2D Ashoka artwork; sculptural key+rim on 3D Court/Lady/VAIDH
    vec3 keyDir = normalize(vec3(0.55, 0.72, 0.62));
    vec3 rimDir = normalize(vec3(-0.72, 0.35, -0.58));
    float diff = max(dot(nrm, keyDir), 0.0);
    float rim = max(dot(nrm, rimDir), 0.0);
    float sculpturalLight = 0.48 + diff * 0.54 + rim * 0.28;
    float flatArtLight = 0.92 + 0.18 * sin(pos.x * 1.4 + tMotion * 0.7);
    vLight = mix(sculpturalLight, flatArtLight, sharpMode);

    vTone = tone;
    vKind = kind;
    vSharpMode = sharpMode;
    vAlpha = mix(0.76 + tone * 0.22, 0.88 + tone * 0.12, sharpMode) * (1.0 + morphGlow * 0.08);

    vec4 mvPos = modelViewMatrix * vec4(pos, 1.0);
    gl_Position = projectionMatrix * mvPos;

    float depthScale = clamp(10.0 / max(1.8, -mvPos.z), 0.6, 2.35);
    float sizeFactor = uMobile > 0.5 ? 0.96 : 1.0;
    // Slightly tighter, crisper ink-like dots during the intricate 2D Ashoka Lion Capital
    float artSizeScale = mix(1.0, 0.66, sharpMode);
    float spark = mix(0.84 + aSeed.y * 0.34, 0.94 + tone * 0.16, sharpMode);
    gl_PointSize = uBaseSize * sizeFactor * artSizeScale * uPixelRatio * depthScale * spark;
  }
`;

export const PARTICLE_FRAGMENT_SHADER = /* glsl */ `
  varying float vTone;
  varying float vKind;
  varying float vLight;
  varying float vAlpha;
  varying float vSharpMode;

  void main() {
    vec2 uv = gl_PointCoord - vec2(0.5);
    float dist = length(uv);
    if (dist > 0.5) discard;

    // Sharper circular dot edge during 2D Ashoka dot-art illustration
    float core = smoothstep(0.5, mix(0.06, 0.20, vSharpMode), dist);
    float halo = pow(core, mix(1.85, 1.15, vSharpMode));

    vec3 ivory       = vec3(0.95, 0.93, 0.89); // #F2EEE5 Warm Ivory
    vec3 sandstone   = vec3(0.77, 0.64, 0.48); // #C5A27A Sandstone
    vec3 peacock     = vec3(0.14, 0.58, 0.57); // Peacock Green
    vec3 peacockLit  = vec3(0.28, 0.78, 0.76); // Luminous Peacock
    vec3 silver      = vec3(0.85, 0.89, 0.92); // Soft Silver / crisp chakra
    vec3 terracotta  = vec3(0.75, 0.42, 0.31); // Muted Terracotta

    vec3 baseCol;
    if (vKind < 0.5) {
      baseCol = mix(sandstone, ivory, clamp(vTone * 1.15, 0.0, 1.0));
    } else if (vKind < 1.5) {
      baseCol = mix(peacock, peacockLit, clamp(vTone, 0.0, 1.0));
    } else if (vKind < 2.5) {
      baseCol = mix(silver, ivory, clamp(vTone * 0.78, 0.0, 1.0));
    } else {
      baseCol = mix(terracotta, sandstone, clamp(vTone * 0.65, 0.0, 1.0));
    }

    vec3 col = baseCol * clamp(vLight, 0.44, 1.32);
    gl_FragColor = vec4(col, halo * vAlpha);
  }
`;
