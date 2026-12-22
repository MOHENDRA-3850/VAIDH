# VAIDH — STAGE 09 VISUAL QA REPORT

**Engine:** `playwright-core` driving local Google Chrome (`--use-gl=angle --use-angle=swiftshader-webgl --enable-unsafe-swiftshader`)  
**Machine-readable log:** `artifacts/stage09/redesign_qa.json`  
**Screenshots:** `artifacts/stage09/redesign_screenshots/` (20 desktop/tablet captures)

---

## 1. Automated Verification Summary

| Check | Result |
|---|---|
| WebGL `<canvas>` active | `true` |
| Desktop captures completed | `20 / 20` |
| Mobile/landscape captures completed | `14 / 14` |
| Viewports audited (`360×800` → `1440×900`) | `9 / 9` (`overflowPx = 0`) |
| Broken images across all viewports | `0` |
| Browser `console.error` events | `0` |
| Uncaught `pageerror` exceptions | `0` |

---

## 2. Iterative Visual Defects Found & Fixed

| # | Frame | Issue Detected on Inspection | Fix Applied | Re-Verified |
|---|---|---|---|---|
| 1 | `07_ashoka_heritage_reveal.png` | Left `.cinema-copy` card overlapped left edge of centered Ashoka Lion Capital plate. | Shifted `.plate-ashoka` right (`right: max(12vw, 110px)`) and narrowed desktop `.cinema-copy` to `435px`. | **PASS** — completely unobstructed |
| 2 | `03_court_completed.png`, `06_lady_justice_completed.png`, `08_vaidh_reveal.png` | Left narrative panel grazed outer wing / left scale pan / outer ring. | Adjusted landscape `lookAt.x` (`-1.45` / `-1.20` / `-1.18`) in `cameraController.ts` so sculptures sit cleanly right-of-copy. | **PASS** — zero overlap across all 3 |
| 3 | `LandingPage.tsx` vs `12_workspace_overview.png` | Hardcoded landing KPIs (`88.9%`, `0.6596`, `0.6167`) diverged from live API JSONs (`100%`, `0.7349`, `0.8667`). | Verified Stage 03/05/06/07 JSONs directly and synced `LandingPage.tsx` byte-for-byte. | **PASS** — exact parity |
| 4 | Heritage Gallery (`09_heritage_gallery.png`) | Two Supreme Court sky-dome shots appeared close together. | Replaced card 4 with authentic bronze `lady-justice-statue.webp`. | **PASS** — clear visual variety |
| 5 | Off-topic Commons auto-fetch | `courtroom-interior.jpg` matched a 1890 magazine scan. | Deleted file + manifest entry; swapped Section 09 to verified `supreme-court-interior.webp`; fetched exact `Library of Congress, Main Reading Room.jpg`. | **PASS** |
| 6 | `13_mobile_landscape_844x390.png` | Secondary CTA button clipped at bottom of `390px`-tall landscape viewport. | Added `@media (max-height: 460px) and (orientation: landscape)` compact sizing rules. | Re-captured & verified |

---

## 3. Desktop Screenshot Inventory (`artifacts/stage09/redesign_screenshots/`)

`01_hero_initial.png`, `02_court_assembly.png`, `03_court_completed.png`, `04_disintegration_morph.png`, `05_lady_justice_assembly.png`, `06_lady_justice_completed.png`, `07_ashoka_heritage_reveal.png`, `08_vaidh_reveal.png`, `09_heritage_gallery.png`, `10_india_map_peacock.png`, `11_full_landing_desktop.png`, `12_workspace_overview.png`, `13_workspace_documents.png`, `14_workspace_search.png`, `15_workspace_graphrag.png`, `16_workspace_comparison.png`, `17_workspace_claims.png`, `18_workspace_meetings.png`, `19_workspace_security.png`, `20_tablet_768x1024.png`.
