# VAIDH — Production Deployment Guide (Netlify + Render)

This guide covers deploying **VAIDH** as a production split stack:
- **Frontend (React + Vite + Three.js):** Netlify (`frontend/` → `dist/`) — see [NETLIFY_DEPLOYMENT.md](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/NETLIFY_DEPLOYMENT.md)
- **Backend (FastAPI + ML/Retrieval/SQLite):** Render (`vaidh.api.server:app`) — see [RENDER_DEPLOYMENT.md](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/RENDER_DEPLOYMENT.md)
- **GitHub Prep & Push Status:** see [GITHUB_PUSH_REPORT.md](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/GITHUB_PUSH_REPORT.md) and [.env.example](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/.env.example)

> **Verification Honesty Note:** All configuration files, dependency manifests, CORS logic, `VITE_API_BASE_URL` guards, and frontend production builds have been verified locally. Live remote Render/Netlify deployments **have not been executed or tested from this offline environment** — follow Section 7 after deploying to verify the actual live URLs.

---

## 1. Repository Files Added / Updated for Deployment

| File | Purpose |
|---|---|
| [netlify.toml](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/netlify.toml) | Netlify build (`base = "frontend"`, `publish = "dist"`, Node 20), SPA fallback (`/* -> /index.html 200`), security headers, asset caching |
| [frontend/public/\_redirects](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/public/_redirects) | Secondary SPA fallback rule copied into `frontend/dist/_redirects` |
| [frontend/.env.example](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/.env.example) | Documents `VITE_API_BASE_URL` (no secrets, never localhost in production) |
| [render.yaml](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/render.yaml) | Render Blueprint for FastAPI web service (`$PORT`, `--workers 1`, `/api/health`) |
| [requirements-render.txt](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/requirements-render.txt) | Lean Linux CPU-only PyTorch requirements (**includes `python-multipart>=0.0.9`** — previously missing from `requirements.txt`!) |
| [.gitignore](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/.gitignore) | Excludes `.venv/`, `node_modules/`, `.env*`, `uploads/`, `workspace_vaidh.db`, logs, and submission ZIPs |
| [vaidh/api/server.py](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/vaidh/api/server.py) | Adds env-driven `VAIDH_CORS_ORIGINS`, `VAIDH_CORS_ORIGIN_REGEX`, `VAIDH_DATA_DIR`, `VAIDH_LIVE_DB_PATH`, `VAIDH_LOCAL_FILES_ONLY`, and expanded `/api/health` readiness flags |
| [frontend/src/api.ts](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/src/api.ts) | Uses `VITE_API_BASE_URL`, blocks accidental `localhost`/`127.0.0.1` in production builds, rejects raw HTML error pages, enforces `18s` timeouts, `30s` GET cache, and `AbortController` cancellation |

---

## 2. Actual Storage, Artifact & RAM Requirements (Measured Locally)

Do **not** assume local files automatically exist on a fresh Render container or that a 512 MB Free plan can run full ML inference.

| Path | Measured Size | Required On Render? | Notes |
|---|---|---|---|
| `artifacts/vaidh.db` | **0.15 MB** | Yes (read-only seed) | Copied into `VAIDH_DATA_DIR/workspace_vaidh.db` on first boot |
| `artifacts/stage03/` | **31.91 MB** | Yes for Search/GraphRAG | Contains `retrieval_chunks.jsonl`, `bm25_index.pkl`, `dense_index/` |
| `artifacts/stage04/` | **0.48 MB** | Yes for Graph Explorer | Public 13-doc NetworkX graph |
| `artifacts/stage05/` | **787.42 MB** | Optional (only `v3_human_reviewed/models/` for Reranker) | Largest folder — contains training/review artifacts & checkpoints |
| `artifacts/stage06/` | **0.07 MB** | Yes for Claim Verification | C01–C09 snapshots |
| `artifacts/stage07/` | **87.43 MB** | Summary JSONs yes; checkpoint only for live inference | Client A minutes & eval JSONs are tiny |
| `artifacts/stage08/` | **0.02 MB** | Yes for Monitor view | Dependability, security & benchmark JSONs |
| `artifacts/stage09/` | **130.72 MB** | **Exclude uploads/DB/QA screenshots** | Store live uploads & `workspace_vaidh.db` on Render Persistent Disk |

### Render Compute & Storage Sizing
- **Render Free (512 MB RAM, ephemeral disk):** **Not recommended** for full ML features — PyTorch + SentenceTransformers + FAISS can OOM, and uploads/revisions reset on every deploy.
- **Recommended Minimum:** **Render Standard (2 GB RAM)** + **Persistent Disk mounted at `/var/data/vaidh` (2 GB+)** so `workspace_vaidh.db`, uploaded PDFs, `runtime_diagnostics.jsonl`, and cached HuggingFace weights (`HF_HOME`) survive restarts.
- **Tesseract OCR Note:** Python's `pytesseract` package requires the OS binary `tesseract-ocr` (+ `tesseract-ocr-eng` / `tesseract-ocr-hin`). Render's native Python runtime does **not** pre-install Tesseract — if you need live server-side OCR on Render, switch the Render service to a small Dockerfile installing `tesseract-ocr tesseract-ocr-eng tesseract-ocr-hin`. Otherwise `/api/health` honestly reports `tesseract_available: false` and OCR degrades gracefully.

---

## 3. Step-by-Step Deployment

### Step A — Push Repository Safely to GitHub
Before pushing, confirm `.gitignore` is active so **no secrets, `.env` files, `.venv`, `node_modules`, or runtime uploads** are committed:
```bash
git status
```
Ensure any private client documents you do **not** wish to publish in a public repository are kept private (use a **private GitHub repo** for Render + Netlify).

### Step B — Deploy FastAPI Backend on Render
1. Go to **Render Dashboard → New → Blueprint** (or **New → Web Service**) and connect your **private** GitHub repository.
2. Confirm settings (auto-filled by [render.yaml](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/render.yaml)):
   - **Runtime:** Python `3.12.1`
   - **Build Command:** `pip install --upgrade pip && pip install -r requirements-render.txt`
   - **Start Command:** `uvicorn vaidh.api.server:app --host 0.0.0.0 --port $PORT --workers 1`
   - **Health Check Path:** `/api/health`
3. *(Paid plan recommended)* Attach a **Persistent Disk** named `vaidh-persistent-data`, mount path `/var/data/vaidh`, size `2 GB`.
4. Set **Environment Variables** on Render:

| Variable | Example / Recommended Value | Purpose |
|---|---|---|
| `PYTHON_VERSION` | `3.12.1` | Matches tested runtime |
| `VAIDH_CORS_ORIGINS` | `https://YOUR-SITE.netlify.app` | Exact Netlify origin(s), comma-separated, **no trailing slash**, no `*` |
| `VAIDH_CORS_ORIGIN_REGEX` | *(optional)* `^https://[a-z0-9-]+--YOUR-SITE\.netlify\.app$` | Allow Netlify deploy previews safely |
| `VAIDH_LOCAL_FILES_ONLY` | `false` | Allows first-boot download of `BAAI/bge-small-en-v1.5` into `HF_HOME` |
| `VAIDH_DATA_DIR` | `/var/data/vaidh` | Stores mutable `workspace_vaidh.db`, `uploads/`, diagnostics log |
| `HF_HOME` | `/var/data/vaidh/hf_cache` | Caches HuggingFace models across restarts (with disk) |
| `TOKENIZERS_PARALLELISM` | `false` | Prevents tokenizer fork warnings |
| `KMP_DUPLICATE_LIB_OK` | `TRUE` | OpenMP safety for FAISS + PyTorch |

5. Deploy and copy your Render URL, e.g. `https://vaidh-api.onrender.com`.

### Step C — Deploy Frontend on Netlify
1. Go to **Netlify → Add new site → Import an existing project** and select the same GitHub repository.
2. Confirm build settings (auto-read from [netlify.toml](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/netlify.toml)):
   - **Base directory:** `frontend`
   - **Build command:** `npm run build`
   - **Publish directory:** `dist`
   - **Node version:** `20`
3. Add **Site Environment Variable** in **Netlify → Site configuration → Environment variables**:
   ```env
   VITE_API_BASE_URL=https://YOUR-VAIDH-API.onrender.com
   ```
   > **Important:** Vite embeds `VITE_API_BASE_URL` at **build time**. Any change requires triggering a fresh Netlify redeploy (**Deploys → Trigger deploy → Clear cache and deploy site**). Never set it to `http://localhost` or `http://127.0.0.1` in production — `frontend/src/api.ts` explicitly rejects localhost inside production builds.
4. Deploy and copy your exact Netlify origin (e.g. `https://vaidh-legal.netlify.app`).
5. **Finish CORS handshake:** Paste that exact Netlify origin into `VAIDH_CORS_ORIGINS` on Render and save (Render auto-restarts with the updated allowlist).

### Alternative Same-Origin Proxy Option
If you prefer avoiding cross-origin CORS altogether, leave `VITE_API_BASE_URL` unset on Netlify and uncomment the `/api/*` redirect rule in [netlify.toml](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/netlify.toml) pointing to `https://YOUR-VAIDH-API.onrender.com/api/:splat` **above** the `/* -> /index.html 200` fallback. Note: Netlify proxy redirects have shorter request timeouts (~10–26s), so direct `VITE_API_BASE_URL` + CORS is generally better for cold-start Dense/Reranker queries.

---

## 4. Complete API Endpoint Matrix (All 9 Workspace Sections)

| Workspace Section | Frontend View | Backend Endpoint(s) | Client Headers Required |
|---|---|---|---|
| 1. Overview | `OverviewView.tsx` | `GET /api/dashboard` | Optional (`X-VAIDH-Matter`, `X-VAIDH-Client`) |
| 2. Documents | `DocumentsView.tsx` | `GET /api/documents`, `GET /api/documents/audit/revisions`, `GET /api/documents/{id}/content`, `POST /api/documents/toggle-version`, `POST /api/documents/upload`, `POST /api/system/reset-workspace-db` | Required for private docs & mutations |
| 3. Legal Search | `SearchView.tsx` | `POST /api/search`, `GET /api/search/q10-derived` | `q10-derived` requires Matter A |
| 4. Evidence Answers | `EvidenceView.tsx` | Reuses `evidence_answer` returned by `POST /api/search` | Same as Legal Search |
| 5. Graph Explorer | `GraphView.tsx` | `GET /api/graph/summary`, `POST /api/graph/query` | Public only (0 private docs) |
| 6. Document Comparison | `ComparisonView.tsx` | `POST /api/legal/compare` | Required (Matter A) |
| 7. Claim Verification | `ClaimsView.tsx` | `GET /api/legal/claims/preset`, `POST /api/legal/claims/verify` | Required (Matter A) |
| 8. Meeting Analysis | `MeetingsView.tsx` | `GET /api/meetings/summary`, `GET /api/meetings/client-a-minutes` | `client-a-minutes` requires Matter A |
| 9. Security & Monitoring | `MonitorView.tsx` | `GET /api/system/monitor`, `GET /api/health`, `POST /api/system/simulate-failure` | None (read-only telemetry + sandbox sim) |

---

## 5. Graceful Error & Timeout Behavior

Implemented in [api.ts](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/src/api.ts) and [ServiceState.tsx](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/frontend/src/components/ServiceState.tsx):
- **Raw HTML / 404 / 502 pages:** Detected by `Content-Type` and HTML prefix checks — never rendered inside the UI. Shows `"Research API Not Connected"` or `"Unexpected Hosting Response"` with Retry & Return to Exhibition actions.
- **Timeouts:** `18s` `AbortController` timeout shows `"Request Timed Out"` with cold-start hint.
- **Invalid JSON:** Shows `"Invalid API Response"` instead of crashing.
- **Localhost in production:** Throws `"Production API URL Misconfigured"` immediately rather than silently calling a nonexistent local port.
- **Missing auth / cross-client access:** Returns sanitized HTTP `403` (`"Access Restricted"`) without revealing foreign document existence.

---

## 6. Security Checklist Before Go-Live

- [ ] Repository is **private** if it includes assignment/client sample files.
- [ ] Confirm `.gitignore` blocked `.env`, `.venv`, `node_modules`, `workspace_vaidh.db`, and `uploads/`.
- [ ] `VAIDH_CORS_ORIGINS` contains **only** exact HTTPS Netlify/custom origins (never `*`).
- [ ] No API keys, tokens, or secrets placed in `VITE_*` variables (all `VITE_*` vars are public in the JS bundle).
- [ ] Confirm `/api/documents` and `/api/meetings/client-a-minutes` return `403` when requested with invalid or cross-client headers.
- [ ] Remember that the demo matter switcher (`X-VAIDH-Matter` / `X-VAIDH-Client` headers) enforces **matter-level isolation inside this academic prototype**, not full cryptographic user authentication (OAuth/JWT). Add real user auth before exposing confidential real-world legal records publicly.

---

## 7. Live Post-Deployment Verification Steps

Run these **after** deploying both services (replace placeholders with your actual live URLs):

```bash
# 1. Verify Render backend health, artifact flags & JSON content-type
curl -i https://YOUR-VAIDH-API.onrender.com/api/health

# 2. Verify unknown API route returns JSON 404 (not HTML)
curl -i https://YOUR-VAIDH-API.onrender.com/api/does-not-exist

# 3. Verify CORS allows your EXACT Netlify origin
curl -i -X OPTIONS https://YOUR-VAIDH-API.onrender.com/api/health \
  -H "Origin: https://YOUR-SITE.netlify.app" \
  -H "Access-Control-Request-Method: GET"

# 4. Verify Matter A isolation rejects unauthorized request with 403
curl -i https://YOUR-VAIDH-API.onrender.com/api/meetings/client-a-minutes \
  -H "X-VAIDH-Matter: matter-b" -H "X-VAIDH-Client: malabar-trading"

# 5. Verify Netlify SPA direct routes & refresh return 200 HTML (not 404)
curl -I https://YOUR-SITE.netlify.app/workspace/overview
curl -I https://YOUR-SITE.netlify.app/workspace/search
curl -I https://YOUR-SITE.netlify.app/workspace/graph
```

Then open `https://YOUR-SITE.netlify.app` in a browser, check **DevTools → Network** to confirm requests go to `https://YOUR-VAIDH-API.onrender.com/api/...` (zero `localhost`, zero raw HTML errors, zero CORS failures), test refreshing `/workspace/overview`, `/workspace/search`, and `/workspace/monitor`, and run one BM25 query, one GraphRAG query, and one Matter A → Matter B isolation switch.
