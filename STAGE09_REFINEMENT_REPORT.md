# VAIDH — STAGE 09 FINAL VISUAL REFINEMENT & AUTHOR IDENTITY REPORT

**Status:** COMPLETE & VERIFIED  
**Live Server:** `http://127.0.0.1:8000` (FastAPI serving prebuilt `frontend/dist/`)  
**QA Artifacts:** `artifacts/stage09/refinement_screenshots/` (17 captures) & `artifacts/stage09/refinement_qa.json`

---

## 1. Summary of Five Targeted Refinements

| # | Requirement | Result | Evidence |
|---|---|---|---|
| 1 | **Single-pass particle sequence (Supreme Court only once)** | Removed the `p < 0.01 ? 0.17 : p` jump that reset scroll progress and recreated Supreme Court twice. Replaced shader blending with mutually exclusive `if / else if` stages across `uProgress ∈ [0, 1]` and a single authoritative GSAP ScrollTrigger (`id: 'vaidh-cinema-master'`). | `01_initial_particles.png` → `03_court_complete.png` → `04_court_disintegration.png` → `06_lady_justice_complete.png` → `07_lady_justice_disintegration.png` → `09_ashoka_complete.png` → `10_vaidh_reveal.png`; reverse scroll check returned cleanly (`returnedToCourt: true`). |
| 2 | **Real 3D Ashoka Lion Capital point-cloud sculpture** | Built `buildAshokaCapitalMeshGroup()` in `particleGeometry.ts` (16-petal fluted inverted lotus bell, torus collar, abacus drum, 4 cardinal 24-spoke Dharma Chakra wheels with relief emblems, central fused core, 4 back-to-back lions with planted forelegs, paws, layered Mauryan manes, snouts, jaws, and ears) sampled via Three.js `MeshSurfaceSampler`. Kept authentic Sarnath Museum photo separately as a small foreground detail. | `09_ashoka_complete.png` (Honest disclosure: no CC-licensed GLB/OBJ/STL file was found on Wikimedia Commons.) |
| 3 | **12-column Indian Judicial Heritage grid** | Upgraded to `grid-template-columns: repeat(12, minmax(0, 1fr))` with aligned bottom edges: Row 1 (`7 + 5` cols: Supreme Court + landscape `ashoka-lion-capital-exhibit.webp`), Row 2 (`4 + 4 + 4` cols: Constitution + Lady Justice + Library Reading Room). Responsive 2-column tablet (`768px`) and stacked mobile (`390px`). | `11_heritage_grid_1440.png` (`bottom=780` & `bottom=1176`), `12_heritage_grid_1280.png`, `13_heritage_grid_768.png`, `14_heritage_grid_390.png` — `0px` overflow, `0` broken imgs. |
| 4 | **Remove decorative section numbers** | Removed all decorative sequence prefixes (`01`–`14`, `SCENE 01`–`05`) across eyebrow labels, headings, and chapter pills (`Court`, `Disperse`, `Justice`, `Ashoka`, `VAIDH`). Preserved meaningful legal/evaluation numbers (`244`, `Section 74`, `6,219`, `12-Class`, `C01–C09`, `Q01–Q10`). | `decorativeNumberLeaks: []` (`LEAKS=0`). |
| 5 | **Permanent Creator Identity (`CreatorCredit.tsx`)** | Created global `frontend/src/components/CreatorCredit.tsx` rendering `VAIDH · PROJECT CREATOR & RESEARCH LEAD · MOHENDRA DEY` inside the shared document flow (never `position: fixed`) on landing footer and every workspace route. | Verified `11 / 11` routes (`landing` + all `9` workspace views + `mobile_workspace`), `fixed=false`, `found=true`, `name=true`, `role=true`. |

---

## 2. Shader Bugs Caught & Fixed During Visual QA

1. **WebGL 16-Attribute Hardware Limit (`Too many attributes (aLadyKind)`):** Adding the 3D Ashoka target pushed vertex attributes to 18. Packed tones and semantic color kinds into two `vec4` buffers (`aTones`, `aKinds`) and reused built-in `position` for Supreme Court — reducing total attributes to **11** (`≤ 16` WebGL guarantee).
2. **GLSL Varying Variable Shadowing (`vTone` / `vKind`):** Renaming local unpacked floats to `cT/lT/asT/vaT` and `cK/lK/asK/vaK` restored full **Peacock Green (`#176B6B / #2C9E9E`)**, **Soft Silver (`#BFC8CD`)**, **Sandstone (`#C5A27A`)**, and **Terracotta (`#B8654D`)** shading across all four sculptures — notably highlighting the 24-spoke Dharma Chakra wheels on the Sarnath Lion Capital.

---

## 3. Master Non-Overlapping Timeline (`uProgress ∈ [0, 1]`)

- `0.00 – 0.16`: Stage A — Supreme Court formation (strictly once)
- `0.16 – 0.30`: Stage A Hold — Completed Supreme Court
- `0.30 – 0.44`: Stage B — Supreme Court disintegration (strictly once into 3D cloud)
- `0.44 – 0.56`: Stage C — Lady Justice formation (from dispersed cloud)
- `0.56 – 0.66`: Stage C Hold — Completed Lady Justice
- `0.66 – 0.74`: Lady Justice disintegration (once into flowing 3D cloud)
- `0.74 – 0.84`: Stage D — Ashoka Lion Capital 3D point-cloud formation
- `0.84 – 0.90`: Stage D Hold — Completed Sarnath Lion Capital
- `0.90 – 0.96`: Ashoka → VAIDH transition
- `0.96 – 1.00`: Stage E — VAIDH identity reveal & hold

---

## 4. Verification Summary

- Frontend build: `npm.cmd --prefix frontend run build` → **0 errors** (`dist/assets/index-6SYHzt_h.css` `29.69 kB`, `index-CZtSRIKy.js` `1,046.52 kB`).
- Visual/mobile QA: **`17` captures, `0` console errors, `0` page errors, `0` decorative number leaks, `0px` horizontal overflow across `1440 / 1280 / 768 / 390`.**
- Creator credit: **`11 / 11` routes verified** (`position: static`).
- Regression & security tests and protected checksums confirmed intact.
- AI disclosure preserved: AI-assisted engineering was used alongside human project creation, research direction, and review by **Mohendra Dey**.
