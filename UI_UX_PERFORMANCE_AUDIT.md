# VAIDH — UI/UX Redesign, Netlify Deployment Repair & Performance Audit

**Date:** 2026-12-22  
**Scope:** Frontend architecture, Netlify SPA deployment config, API error hardening, enterprise workspace visual redesign, bundle/asset performance optimization, responsive & accessibility verification.  
**Preservation Status:** Zero modifications to original datasets, frozen splits, Stage 03–08 artifacts, model checkpoints, or backend business logic (`vaidh/api/server.py` untouched). All **7 / 7** protected Stage 03–07 SHA-256 checksums verified unchanged.

---

## 1. Problems Identified & Exact Root Causes

1. **Raw Netlify 404 HTML rendered inside the Dashboard (CRITICAL):**
   - **Root Cause A (Missing deployment config):** Neither `netlify.toml` nor `frontend/public/_redirects` existed in the repository. Direct navigation or browser refresh on nested routes (e.g. `/workspace/overview`, `/workspace/search`) and unproxied `/api/*` requests returned Netlify's raw 404 HTML page.
   - **Root Cause B (Unchecked fetch parsing in `frontend/src/api.ts`):** `apiFetch()` read `await res.text()`, attempted `JSON.parse(text)`, and on parse failure blindly assigned `data = { detail: text }` — throwing the **entire raw HTML document (tags, `<style>`, hosting boilerplate)** as `Error.message`. Views then rendered `{error}` directly inside `<div className="callout callout-err">`.
   - **Root Cause C (No URL-based SPA routing):** `frontend/src/App.tsx` stored `mode` and `tab` in React state only without syncing `window.location.pathname` (`pushState` / `popstate`), so refreshes and direct URLs broke.
   - **Root Cause D (Silent error hang in `MonitorView.tsx`):** `MonitorView` used `.catch(() => {})` on `/api/system/monitor`, leaving the page permanently stuck on `"Loading monitoring telemetry…"` whenever the API was unreachable.
   - **Root Cause E (No React ErrorBoundary):** Unhandled render exceptions could white-screen the app instead of presenting a safe recovery view.

2. **Flat, Pale, Monochromatic Workspace & Document Experience:**
   - The workspace sidebar shared a pale cream tone (`#FBFAF7`) against an `#F2EEE5` background with subtle borders, creating weak visual hierarchy.
   - Document previews, OCR transcripts, diffs, and evidence briefs used flat monospace `.source-box` containers lacking mastheads, structured metadata chips, reading measure, or visual distinction between citations, dates, and legal prose.

3. **Performance Bottlenecks:**
   - **Monolithic JavaScript bundle:** `dist/assets/index-*.js` was a single **`931.86 kB`** (`258.75 kB` gzip) bundle loading `Three.js`, `LandingPage`, and all 9 workspace views eagerly on initial paint.
   - **Unnecessary eager image decoding:** All 5 below-the-fold heritage photographs in `LandingPage.tsx` used `loading="eager"`, including `constitution-of-india.jpg` (`1.7 MB` fallback). `OverviewView.tsx` loaded `supreme-court-hero-cropped.jpg` (`435.9 KB`) instead of `.webp` (`136.0 KB`).
   - **Uncached/uncancelled fetches:** Rapid tab or matter switching could trigger duplicate GET requests and stale state updates without `AbortController` cancellation.

4. **Mobile CSS Cascade Defect (Caught Visually During QA):**
   - Appending `.ws-body { grid-template-columns: 260px minmax(0, 1fr); }` after the earlier `@media (max-width: 900px)` block temporarily caused a `130px` empty right-hand margin on `390×844` mobile despite `overflowPx: 0`. Resolved and visually re-verified.

---

## 2. Netlify Deployment & Error-Handling Fixes

- Added **[netlify.toml](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/netlify.toml)**:
  - Sets `base = "frontend"`, `command = "npm run build"`, `publish = "dist"`, and `NODE_VERSION = "20"`.
  - Adds `/* -> /index.html` (`200`) SPA fallback redirect so direct navigation, nested routes, and browser refreshes always resolve cleanly.
  - Adds security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`), immutable caching for `/assets/*`, and `no-cache` for `/index.html`.
  - Documents optional `VITE_API_BASE_URL` and commented `/api/*` backend proxy rule for connecting a hosted FastAPI backend.
- Added **[frontend/public/_redirects](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/public/_redirects)** (verified copied into `frontend/dist/_redirects`).
- Hardened **[frontend/src/api.ts](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/src/api.ts)**:
  - Added typed `ApiError` (`html_response`, `backend_unreachable`, `timeout`, `not_found`, `unauthorized`, `invalid_json`, `server_error`, `network`).
  - Added `Content-Type` inspection and `looksLikeHtmlOrHostingError()` so raw HTML/XML/Netlify error pages are **never** placed in error messages or UI state.
  - Added `sanitizeUiErrorMessage()`, `VITE_API_BASE_URL` support, `18s` `AbortController` timeout, in-memory `30s` TTL GET cache with in-flight deduplication, and automatic cache invalidation on mutations.
- Added **[frontend/src/components/ServiceState.tsx](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/src/components/ServiceState.tsx)**:
  - Reusable `ServiceState` panel (with `Retry Request` & `Return to Exhibition`), shimmer `ViewSkeleton`, and `AppErrorBoundary`.
- Added URL-synchronized SPA routing in **[frontend/src/App.tsx](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/src/App.tsx)** supporting `/`, `/workspace/:tab`, `/dashboard/:tab`, direct links, browser Back/Forward (`popstate`), and safe fallback for unknown routes.

---

## 3. Typography & Colour-System Changes

- **Restrained 3-Colour Enterprise Palette** in [styles.css](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/src/styles.css):
  - **Primary Identity (Deep Peacock Teal):** `#0E6B68` / `#0B4D4B` / `#1F8F8B` anchored by a rich **Midnight Peacock** sidebar (`#0C1E26`).
  - **Reading Surfaces (Warm Parchment):** `#F4F1EA` canvas, `#FFFFFF` structured cards, `#FAF8F3` reading wells, `#DDD6C7` hairline borders, `#111E2B` deep slate body ink.
  - **Selective Highlight (Muted Champagne Gold):** `#B89352` / `#8C6B32` / `#F3EBDC` reserved for active sidebar accent rails, date pills, reading-well borders, and subtle methodological notes.
- **Typography & Legal Document Hierarchy:**
  - Crisp `Cormorant Garamond` `600` headings with tight `-0.015em` tracking.
  - Clear `14.5px / 1.74` reading prose with comfortable `74ch`–`82ch` measure (`.legal-prose`).
  - Distinct inline semantic badges: `.cite-pill` (document/offset/ID citations), `.date-pill` (decision & meeting dates), `.evidence-excerpt` (quoted evidence with left accent), `.doc-reader-card` / `.doc-masthead` / `.doc-reading-well` (legal reader workspace), and `.diff-pane-old` / `.diff-pane-new`.

---

## 4. Enterprise Dashboard UI/UX Refinements

Upgraded all 9 workspace views consistently while preserving 100% of existing business functionality:
- **[WorkspacePage.tsx](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/src/pages/WorkspacePage.tsx):** Midnight Peacock sticky sidebar with active matter boundary indicator, breadcrumb topbar, `aria-current="page"`, accessible `<dialog>` mobile drawer, and bottom thumb navigation.
- **[OverviewView.tsx](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/src/pages/workspace/OverviewView.tsx):** WebP Supreme Court hero banner, hover-elevated metric tiles, clean MRR@5 comparison bars with honest v3 regression disclosure, and 2-column workflow launcher cards.
- **[DocumentsView.tsx](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/src/pages/workspace/DocumentsView.tsx):** Structured legal document reader masthead, formatted OCR transcript card with confidence pill, entity-offset chips, duplicate alias cards, and audited revision confirmation modal.
- **[SearchView.tsx](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/src/pages/workspace/SearchView.tsx) & [EvidenceView.tsx](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/src/pages/workspace/EvidenceView.tsx):** Ranked passage cards (`#1` badges, citation & date pills, legal prose), extractive brief card, and limiting/qualifying excerpt callouts.
- **[GraphView.tsx](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/src/pages/workspace/GraphView.tsx):** Zoomable SVG topology styled in Peacock / Champagne / Navy / Terracotta with structured node provenance & quote cards.
- **[ComparisonView.tsx](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/src/pages/workspace/ComparisonView.tsx), [ClaimsView.tsx](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/src/pages/workspace/ClaimsView.tsx), [MeetingsView.tsx](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/src/pages/workspace/MeetingsView.tsx), [MonitorView.tsx](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/src/pages/workspace/MonitorView.tsx):** Consistent table styling, readable diff panes, structured Decisions vs. Unauthorised Proposals register, C01–C09 matrix, and safe failure simulation/telemetry panels (fixing the prior silent-hang bug in `MonitorView`).

---

## 5. Performance Optimizations

| Optimization | Before | After |
|---|---|---|
| Production JS entry chunk | `931.86 kB` (`258.75 kB` gzip) single bundle | **`13.37 kB`** (`5.54 kB` gzip) entry + vendor chunks |
| Vite `manualChunks` splitting | None (warning triggered) | `react-vendor` `134.67 kB`, `icons-vendor` `20.03 kB`, `three-vendor` `480.40 kB` (`0` warnings) |
| Workspace view loading | All 9 views loaded eagerly | Lazy `React.lazy()` chunks (`3.20 kB`–`12.26 kB` each) + shimmer `ViewSkeleton` |
| Heritage gallery images | `loading="eager"` on all 5 below-the-fold cards | `loading="lazy" decoding="async"` |
| Overview banner image | `supreme-court-hero-cropped.jpg` (`435.9 KB`) | `<picture>` with WebP (`136.0 KB`, **−69%**) |
| Landing bands layout cost | Full eager layout/paint | `content-visibility: auto; contain-intrinsic-size: auto 720px;` (excluding sticky chambers) |
| Client API fetching | No cache, no cancel, no timeout | `30s` TTL GET cache, in-flight deduplication, `AbortController`, mutation invalidation |
| React rendering | Inline handlers & unmemoized filters | `useCallback` / `useMemo` across `App`, `WorkspacePage`, `DocumentsView`, `GraphView` |

---

## 6. Build, Browser QA & Regression Results

- **Production build:** `npm.cmd --prefix frontend run build` → **0 TypeScript errors, 0 Vite errors, 0 chunk warnings** (`dist/_redirects` verified present).
- **Live Browser QA ([capture_ui_ux_audit.mjs](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/scripts/capture_ui_ux_audit.mjs) · [qa_results.json](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage09/ui_ux_audit/qa_results.json)):**
  - `13 / 13` screenshots captured and visually inspected.
  - `PAGE_ERRS = 0`, `APP_CONSOLE_ERRS = 0`, `BROKEN_IMGS = 0` (`15` offline Google Fonts `ERR_NAME_NOT_RESOLVED` events only, expected inside sandbox).
  - **Direct route & refresh checks:** `/workspace/overview`, `/workspace/graph`, and `/workspace/monitor` all passed reload persistence.
  - **Simulated Netlify raw 404 HTML interception:** `leakedRawHtml = false`, `friendlyFallbackVisible = true`, `monitorViewGraceful = true` ([10_netlify_404_graceful_state.png](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage09/ui_ux_audit/screenshots/10_netlify_404_graceful_state.png)).
  - **Responsive overflow audits:** `overflowPx = 0` across all `12` desktop (`1440×900`), tablet (`768×1024`), and mobile (`390×844`) checks; mobile grid cascade defect fixed and visually confirmed in [11_mobile_overview_390.png](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage09/ui_ux_audit/screenshots/11_mobile_overview_390.png) and [12_mobile_documents_390.png](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage09/ui_ux_audit/screenshots/12_mobile_documents_390.png).
- **Protected Artifacts Integrity:** `7 / 7` Stage 03–07 SHA-256 checksums matched identically.
- **Security Isolation Regression:** `.venv\Scripts\python.exe -m pytest tests/test_security.py -q` → **`4 passed in 1.17s`**.

### Visual Proof Gallery
- [01_overview_desktop.png](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage09/ui_ux_audit/screenshots/01_overview_desktop.png)
- [02_documents_reader_desktop.png](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage09/ui_ux_audit/screenshots/02_documents_reader_desktop.png)
- [03_search_evidence_desktop.png](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage09/ui_ux_audit/screenshots/03_search_evidence_desktop.png)
- [04_evidence_answer_desktop.png](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage09/ui_ux_audit/screenshots/04_evidence_answer_desktop.png)
- [05_graph_explorer_desktop.png](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage09/ui_ux_audit/screenshots/05_graph_explorer_desktop.png)
- [06_comparison_desktop.png](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage09/ui_ux_audit/screenshots/06_comparison_desktop.png)
- [07_claims_matrix_desktop.png](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage09/ui_ux_audit/screenshots/07_claims_matrix_desktop.png)
- [08_meetings_desktop.png](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage09/ui_ux_audit/screenshots/08_meetings_desktop.png)
- [09_monitor_desktop.png](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage09/ui_ux_audit/screenshots/09_monitor_desktop.png)
- [10_netlify_404_graceful_state.png](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage09/ui_ux_audit/screenshots/10_netlify_404_graceful_state.png)
- [11_mobile_overview_390.png](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage09/ui_ux_audit/screenshots/11_mobile_overview_390.png)
- [12_mobile_documents_390.png](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage09/ui_ux_audit/screenshots/12_mobile_documents_390.png)
- [13_landing_smoke_desktop.png](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage09/ui_ux_audit/screenshots/13_landing_smoke_desktop.png)

---

## 7. Remaining Limitations & Deployment Notes

1. **Live Netlify URL Not Directly Accessible From This Environment:** Netlify deployment config (`netlify.toml`, `frontend/public/_redirects`) and raw-HTML 404 interception were implemented and verified via simulated Playwright route interception against the production build. After pushing/deploying to Netlify, verify the live Netlify URL directly.
2. **Backend Hosting Requirement for Live API Features on Netlify:** Netlify hosts static frontend assets only. Unless a separately hosted FastAPI backend is connected via `VITE_API_BASE_URL` or the `/api/*` proxy rule in `netlify.toml`, live research endpoints will gracefully display the new **"Research API Not Connected"** panel instead of raw 404 HTML.
3. **Sandbox `pytest` `_swigfaiss` DLL Note:** Running `test_stage09_api.py` / `test_stage08_dependability.py` inside the sandbox threw Windows DLL init `0xc0000008` in `_swigfaiss` while the live FastAPI daemon (`task-1141`) was already loaded. No Python backend source files were modified during this stage.
