# VAIDH — Render Backend Deployment Guide

Deploy the **VAIDH FastAPI Backend** (`vaidh.api.server:app`) as a Render Web Service.

> **Status:** Prepared and locally validated. **NOT yet deployed to Render** (requires your GitHub repository and Render account).

---

## 1. Verified ASGI Entry Point & Commands

| Setting | Value |
|---|---|
| **Service Type** | Web Service |
| **Runtime** | Python `3.12.1` |
| **ASGI App** | `vaidh.api.server:app` (file: [vaidh/api/server.py](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/vaidh/api/server.py)) |
| **Build Command** | `pip install --upgrade pip && pip install -r requirements-render.txt` |
| **Start Command** | `uvicorn vaidh.api.server:app --host 0.0.0.0 --port $PORT --workers 1` |
| **Health Check Path** | `/api/health` (root `/health` alias also enabled!) |
| **Blueprint File** | [render.yaml](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/render.yaml) |
| **Requirements File** | [requirements-render.txt](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/requirements-render.txt) (CPU-only PyTorch + `python-multipart>=0.0.9`) |

`--workers 1` is intentional so multiple worker processes do not duplicate FAISS/PyTorch memory inside CPU RAM.

---

## 2. Production Environment Variables (Render Dashboard)

| Key | Value | Required |
|---|---|---|
| `PYTHON_VERSION` | `3.12.1` | Yes |
| `VAIDH_CORS_ORIGINS` | `https://YOUR-SITE.netlify.app` *(exact origin, no trailing slash, no `*`)* | Yes |
| `VAIDH_CORS_ORIGIN_REGEX` | `^https://[a-z0-9-]+--YOUR-SITE\.netlify\.app$` | Optional (deploy previews) |
| `VAIDH_LOCAL_FILES_ONLY` | `false` | Yes (allows HuggingFace download on fresh container) |
| `VAIDH_DATA_DIR` | `/var/data/vaidh` | Recommended (with Persistent Disk) |
| `HF_HOME` | `/var/data/vaidh/hf_cache` | Recommended (persists `bge-small-en-v1.5`) |
| `VAIDH_DATA_ROOT` | `/var/data/vaidh/Applied_AI_Student_Pack` | Needed for live `/api/graph/query` & `/api/legal/claims/verify` (`load_full_corpus()`) |
| `TOKENIZERS_PARALLELISM` | `false` | Recommended |
| `KMP_DUPLICATE_LIB_OK` | `TRUE` | Recommended |

---

## 3. Storage, Databases & Large Model Files

Do **not** commit `*.safetensors` checkpoints or private matter documents to Git:

| Asset | Local Size | Recommended Render Strategy |
|---|---|---|
| `artifacts/vaidh.db` | `0.15 MB` | Seed file copied to `VAIDH_DATA_DIR/workspace_vaidh.db` on startup |
| `artifacts/stage03/` (BM25 + FAISS + chunks) | `31.91 MB` | Small enough to track privately or mount on `/var/data/vaidh` |
| `artifacts/stage04/` (public GraphRAG) | `0.48 MB` | Tracked in repo |
| `artifacts/stage05/v3_human_reviewed/models/config_a_pairwise_full49/model.safetensors` | `86.66 MB` | **Excluded from Git** — upload to Render Persistent Disk or object storage if enabling `hybrid_rerank` |
| `artifacts/stage07/models/finetuned_contextual/model.safetensors` | `86.67 MB` | **Excluded from Git** — eval JSONs are tracked; upload model only if running live retraining/inference |
| `artifacts/stage06/` & `artifacts/stage08/` JSONs | `< 0.1 MB` | Tracked in repo |
| `VAIDH_DATA_DIR/uploads/` & `workspace_vaidh.db` | dynamic | **Render Persistent Disk** (`2 GB+` mounted at `/var/data/vaidh`) |

### RAM Sizing Note
- **Free (512 MB RAM, ephemeral disk):** **Insufficient** for PyTorch + SentenceTransformers + FAISS; uploads and DB reset on restart.
- **Recommended Minimum:** **Standard (`2 GB RAM`) + Persistent Disk (`2 GB+` at `/var/data/vaidh`)**.

### Windows Paths Check
- `configs/settings.py` contains a local Windows fallback path (`C:\Users\mohen\.gemini\...`) and Windows Tesseract paths — safely ignored on Linux when `VAIDH_DATA_ROOT` and `TESSERACT_CMD` are configured via environment variables.
- **Tesseract OCR on Render:** Render's native Python runtime does not pre-install `tesseract-ocr`. If live PDF OCR is required on Render, deploy via a Dockerfile installing `tesseract-ocr tesseract-ocr-eng tesseract-ocr-hin`. Otherwise `/api/health` honestly reports `"tesseract_available": false` and OCR degrades gracefully.

---

## 4. Health & Endpoint Verification After Deploy

```bash
curl -i https://YOUR-VAIDH-API.onrender.com/health
curl -i https://YOUR-VAIDH-API.onrender.com/api/health
curl -i https://YOUR-VAIDH-API.onrender.com/api/dashboard
curl -i -X OPTIONS https://YOUR-VAIDH-API.onrender.com/api/health \
  -H "Origin: https://YOUR-SITE.netlify.app" \
  -H "Access-Control-Request-Method: GET"
```

Expected: HTTP `200`, `Content-Type: application/json`, and `Access-Control-Allow-Origin: https://YOUR-SITE.netlify.app` on the preflight probe.
