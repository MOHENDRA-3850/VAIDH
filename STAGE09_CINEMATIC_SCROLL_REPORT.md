# VAIDH — CINEMATIC LAYERED SCROLL EXPERIENCE REPORT

**Status:** COMPLETE & VISUALLY VERIFIED  
**Live Preview:** `http://127.0.0.1:8000`  
**QA Evidence:** `artifacts/stage09/cinematic_scroll/qa_results.json` & `artifacts/stage09/cinematic_scroll/screenshots/` (13 captures)

---

## 1. Four-Chamber Layered Exhibition Architecture

Each scene occupies a full `100svh` architectural chamber (`position: sticky; top: 0;` desktop, smooth natural flow mobile) with explicit **opaque backing colors** and top Peacock Green illumination hairlines so each chamber glides cleanly over the previous one with zero bleed-through:

| Chamber | Visual Engine | Behavior & Interaction |
|---|---|---|
| **Chamber 1 — Ashoka Lion Capital** | HiDPI `Canvas2D` (`AshokaChamberCanvas.tsx`, `46,000` pts desktop / `23,000` mobile) | Exact 2D dot-art from Wikimedia Commons Public Domain `File:Emblem_of_India.svg` (motto/text/watermarks excluded). Serene calm emergence ONCE — **never crumbles, explodes, disintegrates, or morphs.** |
| **Chamber 2 — Supreme Court of India** | Visibility-gated Three.js WebGL (`InteractiveChamber3D.tsx`, `kind="court"`) | Real multi-part Three.js geometry sampled via `MeshSurfaceSampler`. Single `NOT_STARTED → ENTERING → ACTIVE` reveal. Free horizontal mouse/touch orbit, clamped pitch, zoom `+ / −`, `Reset View`. |
| **Chamber 3 — Lady Justice** | Visibility-gated Three.js WebGL (`InteractiveChamber3D.tsx`, `kind="lady"`) | Real draped `LatheGeometry` robe, twin balanced scales, upright double-edged sword. Interactive mouse/touch orbit, zoom, `Reset View`, paired with authentic `JVSTICIA` sculptural reference chip. |
| **Chamber 4 — The VAIDH Reveal** | Layered glass gateway (`#chamber-vaidh`) | Stacked **Architectural Keystone `VAIDH`** logo reveal opening 6 direct portals into live workspace views (`Overview`, `Legal Search`, `Evidence Comparison`, `Claim Verification`, `GraphRAG Explorer`, `Meeting Analysis`). |

Normal wheel, touch (`touch-action: pan-y`), and keyboard scrolling remain intact. `IntersectionObserver` pauses `requestAnimationFrame` completely for off-screen chambers.

---

## 2. Persistent Authorship Rail

Single shared `CreatorCredit.tsx` component renders:
- **`MOHENDRA DEY | Research & Development | VAIDH`** (`variant="rail"`) persistently across **every** layered scene (`AUTHOR_RAIL_VISIBLE = true`).
- Editorial footer signature (`variant="landing"` / `variant="workspace"`) at the bottom of the landing page and all 9 workspace routes.
- Clear educational disclaimer stating VAIDH is not affiliated with the Government of India or Supreme Court.

---

## 3. Defects Found & Fixed During Visual Inspection

1. **Chamber Background Bleed-Through (`02_chamber_supreme_court.png`, `04_chamber_lady_justice.png`):** Center stops of chamber `radial-gradient` layers used semi-transparent `rgba()` with transparent `background-color`, letting previous sticky chambers faintly show through. Fixed with explicit solid `background-color` (`#0A111D`, `#09121F`, `#09141E`, `#0A1320`).
2. **Mobile `390px` Horizontal CTA Fit (`10_mobile_ashoka_390.png`):** Two `nowrap` buttons widened `.chamber-copy` inside `.chamber-split`. Added `min-width: 0` on grid children and stacked mobile CTA buttons cleanly (`0px` overflow, zero clipping).

---

## 4. QA Verification Summary

| Check | Result |
|---|---|
| `ashoka_2d_points.bin` loaded (`46,000` pts) | **`true`** |
| Persistent author rail visible | **`true`** |
| Reverse scroll keeps Ashoka intact | **`true`** |
| `prefers-reduced-motion` instant intact state | **`true`** |
| Desktop `1440×900` / Tablet `768×1024` / Mobile `390×844` | **`0px` overflow, `0` broken images** |
| Console errors / Page errors | **`0` / `0`** |

**Limitations:** Headless QA verified rendering under SwiftShader WebGL; physical low-end mobile touch inertia and frame pacing were approximated via `LOW` tier (`23k` Ashoka 2D / `10k` WebGL particles) and `touch-action: pan-y`.
