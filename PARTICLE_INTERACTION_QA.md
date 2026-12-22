# VAIDH — PARTICLE INTERACTION QA REPORT

**Engine:** `playwright-core` driving local Chrome (`SwiftShader WebGL`)  
**Results JSON:** `artifacts/stage09/particle_corrections/qa_results.json`

---

## 1. Automated & Visual QA Results

| Check | Result |
|---|---|
| `ashoka_2d_points.bin` loaded (`46,000` pts) | **`true`** |
| Clean initial frame (no scattered corner dots) | **PASS** (`01_clean_initial_frame.png`) |
| Single Supreme Court formation & disintegration | **PASS** (`02`–`03`–`06`) |
| Glitch-free Court → Lady Justice midpoint | **PASS** (`07_court_to_lady_midpoint.png`) |
| Interactive orbit controls visible on Court & Lady Justice | **`ORBIT_BTN = true`** |
| Real mouse drag tested on Supreme Court | **`mouseDragTested = true`** (`04`–`05`) |
| Lady Justice 3D rotation verified | **PASS** (`09_lady_justice_rotated.png`) |
| Orbit controls hidden & camera flat on Ashoka 2D | **`ASHOKA_NO_ORBIT = true`** (`12_ashoka_2d_complete.png`) |
| Reverse scroll back to Supreme Court | **`REVERSE = true`** |
| Console errors / Uncaught page errors | **`0` / `0`** |

---

## 2. Interaction Architecture Summary

- **Interactive Holds Only:** User pointer drag (`yaw` free horizontal orbit, `pitch` clamped `-0.46..0.58 rad`, damped inertia) and discreet `Zoom In` / `Zoom Out` / `Reset View` controls activate **strictly** during completed **Supreme Court (`0.16 ≤ p ≤ 0.30`)** and **Lady Justice (`0.56 ≤ p ≤ 0.66`)** holds.
- **No Scroll Fighting:** Scrolling outside an interactive hold smoothly damps `yaw/pitch/zoom` back to neutral `(0, 0, 1)`. Normal mouse-wheel page scrolling is never hijacked.
- **Mobile Touch Safety:** `touch-action: pan-y` on the WebGL canvas lets vertical phone scrolling pass through effortlessly while horizontal drag rotates 3D sculptures.
- **2D Ashoka Protection:** During `0.74 ≤ p ≤ 0.90`, orbit controls hide and the camera stays strictly perpendicular to the `z = 0` plane so the 2D dot-art illustration stays razor-sharp and undistorted.

---

## 3. Screenshot Inventory (`artifacts/stage09/particle_corrections/`)

1. `01_clean_initial_frame.png`
2. `02_court_formation.png`
3. `03_court_complete.png`
4. `04_court_rotated_angle_1.png`
5. `05_court_rotated_angle_2.png`
6. `06_court_disintegration.png`
7. `07_court_to_lady_midpoint.png`
8. `08_lady_justice_complete.png`
9. `09_lady_justice_rotated.png`
10. `10_lady_justice_disintegration.png`
11. `11_ashoka_2d_formation.png`
12. `12_ashoka_2d_complete.png`
13. `13_vaidh_reveal.png`
14. `14_mobile_ashoka_2d_390.png`
