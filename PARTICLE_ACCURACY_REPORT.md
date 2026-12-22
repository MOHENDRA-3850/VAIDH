# VAIDH — PARTICLE ACCURACY & 2D ASHOKA DOT-ART REPORT

**Status:** COMPLETE & VISUALLY VERIFIED  
**Live Preview:** `http://127.0.0.1:8000`  
**Verification Captures:** `artifacts/stage09/particle_corrections/` (14 frames) & `qa_results.json`

---

## 1. Ashoka Lion Capital — Exact 2D Dot-Art Artwork

- **Visual Mode:** Strictly **flat 2D dot-art illustration (`z = 0`, un-rotated, front-facing perpendicular camera)** — **NOT** a 3D lion sculpture and **NOT** rotated during user interaction.
- **Asset Source & License Hygiene:**
  - The uploaded reference image contained visible stock-photo watermarks (`dreamstime`) and `"Government of India"` wording. It was used **strictly as a visual shape reference** and was **never** copied, un-watermarked, or bundled into the website.
  - Clean replacement source: **Wikimedia Commons `File:Emblem_of_India.svg`** (`https://commons.wikimedia.org/wiki/File:Emblem_of_India.svg`, **Public domain**, rendered cleanly at `1280×2040` PNG for sampling only).
  - Automatic blank-band detection (`y = 1827`, `89.6%` height) strictly excluded **100% of `"सत्यमेव जयते"`** text and margins; **zero** `"Government of India"` wording exists anywhere in the asset or brand.
- **Detail-Aware Point-Cloud Sampling Pipeline (`ashoka_2d_points.bin`):**
  - `46,000` deterministic Float32 points (`x, y, tone, colorKind`, `718 KB` local binary; strided evenly for `BALANCED` `24,000` / `LOW` `10,000` tiers).
  - Weighted heavily on finite-difference contour edges (`1.85×`) + solid ink strokes (`0.65×`) + extra emphasis around the **24-spoke Dharma Chakra** (`1.45×`).
  - Palette: **Warm Ivory / Sandstone** (`#F2EEE5` / `#C5A27A`), **Peacock Green** (`#249491` / `#47C7C2`), and **Soft Silver** (`#D9E3EB`) highlights on the inner Dharma Chakra spokes and crisp contours.
  - **Visual Inspection Confirmed (`12_ashoka_2d_complete.png`):** All three visible roaring lions, eyes, whiskers, jaws, teeth, flame-like Mauryan manes, muscular standing forelegs & paws, 24-spoke Dharma Chakra wheel, galloping horse (left), bull (right), and lotus abacus base are immediately recognizable with zero background noise or motto text.
- **Legal & Branding Note:** Displayed strictly as an Indian heritage-inspired educational visual — never as VAIDH's official seal and never implying Government of India or Supreme Court affiliation.

---

## 2. Clean Initial Frame (`p = 0.00`)

- Replaced scattered full-screen particles with `cleanInitialRing()` — a calm, deliberate Peacock Green **concentric architectural meridian ring & horizontal datum line** centered in the right-center stage with **zero stray corner dots** and **zero random background dust**.
- Verified visually in `01_clean_initial_frame.png`.

---

## 3. Glitch-Free Morphing Architecture

- **Spatial Correspondence Sorting (`sortSculptureSpatially()` in `particleSampling.ts`):** Every target buffer (Supreme Court, Lady Justice, Ashoka 2D, VAIDH) is deterministically sorted by quantized horizontal Y bands with alternating X sweep so index `i` maps smoothly to nearby target regions (top-to-top, base-to-base) instead of crisscrossing chaotically.
- **C0-Continuous Cohesive Flow (`particleMorphShader.ts`):** Every stage boundary uses exact shared endpoint expressions (`initPos` → `courtPos` → `mid1` → `ladyPos` → `mid2` → `ashoka2D` → `vaidhPos`) with cubic easing and zero teleportation, flickering, or abrupt opacity loss.
- **WebGL Compatibility:** `11` total vertex attributes (two packed `vec4` buffers + reused `position`) — safely below the `16`-attribute hardware limit.
