# VAIDH — Legal Research Assistant

> **Intelligence for Justice. Evidence for Truth.**

VAIDH is an end-to-end, privacy-preserving, locally runnable Applied AI Legal Research Assistant built for the `applied-ai-assessment-five-days-v13` specification. It combines native PDF/OCR ingestion, full-corpus sparse/dense/hybrid retrieval (**244 records · 1,000,000 words · 6,219 passages**), a public NetworkX **GraphRAG** knowledge graph (**80 nodes · 108 provenance-verified edges**), a human-reviewed supervised cross-encoder reranker (**65 active human-reviewed pairs**), dynamic account comparison & claim verification (**C01–C09**), a fine-tuned 12-class contextual meeting semantic-role classifier (**macro-F1 = 0.7349**), client isolation & failure recovery, and a cinematic **Three.js 3D particle-morphing web experience** wired directly to a single-origin FastAPI backend.

> **Disclaimer:** VAIDH is an independent engineering project and is not affiliated with or endorsed by the Government of India. All 3D particle sculptures are locally generated multi-part Three.js geometries sampled via `MeshSurfaceSampler`. Outputs are source-linked research aids, not legal advice.
>
> **Project Creator & Research Lead:** **MOHENDRA DEY** *(AI-assisted engineering tools were used during implementation alongside human project creation, research direction, dataset review, and verification.)*

---

## 1. Quick Start (Fresh Copy)

### Prerequisites
- **OS:** Windows 10/11 (tested on Windows 11, 6c/12t AMD64, 15.35 GiB RAM, CPU-only)
- **Python:** `3.12.x` (tested with `3.12.1`)
- **Node.js:** `18+` (tested with `v26.13.1`, only needed if rebuilding `frontend/dist/`)
- **Tesseract OCR:** `v5.5+` with `eng` and `hin` language data (default Windows path: `C:\Program Files\Tesseract-OCR\tesseract.exe`, or set `TESSERACT_CMD`)
- **Supplied Data:** Extract `Applied_AI_Student_Pack` and set:
  ```powershell
  $env:VAIDH_DATA_ROOT = "C:\path\to\Applied_AI_Student_Pack"
  ```
  *(Or place it at `./Applied_AI_Student_Pack` or `./data/Applied_AI_Student_Pack`.)*

### Install Python Dependencies
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```
*(CPU-only PyTorch installs without CUDA. Zero paid API keys or accounts required.)*

### Build Frontend (Optional — prebuilt `frontend/dist/` is included)
```powershell
npm.cmd --prefix frontend install
npm.cmd --prefix frontend run build
```

### Start the Full Application (Single Origin)
```powershell
.\.venv\Scripts\python.exe -m uvicorn vaidh.api.server:app --host 127.0.0.1 --port 8000
```
Open **`http://127.0.0.1:8000`** in any modern browser. Click **Skip Intro** anytime to jump straight to the Research Workspace.

---

## 2. Reproducing Every Stage & Evaluation

| Stage | Purpose | Command |
| --- | --- | --- |
| **Stage 01–02** | Tests for ingestion, OCR, CER, registry, NER, chunking, isolation | `.\.venv\Scripts\pytest.exe tests\test_data_integrity.py tests\test_ingestion.py tests\test_ocr.py tests\test_registry.py tests\test_security.py tests\test_chunking.py` |
| **Stage 03** | Build/verify 244-doc BM25 + `BAAI/bge-small-en-v1.5` FAISS + Hybrid RRF & Q01–Q10 | `.\.venv\Scripts\python.exe scripts\run_stage03.py` |
| **Stage 04** | Build 13-doc public NetworkX `MultiDiGraph` & Q09 GraphRAG evaluation | `.\.venv\Scripts\python.exe scripts\run_stage04.py` |
| **Stage 05 (v3)** | Train both reranker configs (`pairwise_margin` vs `pointwise_bce` ablation) & evaluate frozen Q01–Q10 | `.\.venv\Scripts\python.exe scripts\run_stage05_v3.py` |
| **Stage 06** | Run Petition vs `v1`/`v2` comparison & `C01–C09` claim verification | `.\.venv\Scripts\python.exe scripts\run_stage06.py` |
| **Stage 07** | Fine-tune 12-class contextual `ms-marco-MiniLM-L-6-v2` & generate Client A minutes | `.\.venv\Scripts\python.exe scripts\run_stage07.py` |
| **Stage 08** | Run revision toggle, security (`12/12`), failure injection (`12`), & sequential CPU benchmarks | `.\.venv\Scripts\python.exe scripts\run_stage08_dependability.py; .\.venv\Scripts\python.exe scripts\run_stage08_benchmarks.py` |
| **Stage 08 (`T5-03`)** | Run controlled before/after `ScopedQueryCache` optimization benchmark | `.\.venv\Scripts\python.exe scripts\run_t5_perf_optimization.py` |
| **Stage 09** | Run FastAPI integration tests & core Stage 01–09 regression suite | `.\.venv\Scripts\pytest.exe tests\test_stage09_api.py tests\test_stage08_dependability.py tests\test_stage06_legal_review.py tests\test_stage07_meetings.py` |

### Reset Demo State
Interactive uploads and `response_v1 ↔ response_v2` toggles operate strictly on `artifacts/stage09/workspace_vaidh.db` (copied from pristine `artifacts/vaidh.db`). Click **Reset DB** inside **Documents & OCR**, or call:
```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/system/reset-workspace-db"
```

---

## 3. Model Files, Downloads & Preparation Times

To keep `VAIDH_Code_Submission.zip` lightweight and clean, bulky binary weights (`.safetensors`, `.venv/`, `node_modules/`) are excluded from the ZIP. Running the reproduction scripts above fetches the open-weights bases automatically from Hugging Face:

| Component | Pretrained Base Model | Approx. Download | Measured CPU Prep / Training Time |
| --- | --- | ---: | --- |
| Dense Retriever (Stage 03) | `BAAI/bge-small-en-v1.5` (384-d) | ~133 MB | `~11.5s` load; full 6,219-chunk FAISS index cached in `artifacts/stage03/dense_index/` |
| Cross-Encoder Rerankers (Stage 05 v3) | `cross-encoder/ms-marco-MiniLM-L-6-v2` | ~91 MB | Fine-tuned on 49 human-reviewed train rows (`pairwise_margin` & `pointwise_bce`); checkpoints reproducible via `scripts/run_stage05_v3.py` |
| Meeting Role Classifier (Stage 07) | `cross-encoder/ms-marco-MiniLM-L-6-v2` (12-label head) | (reused cache) | `1,106.3s` (~18.4 min) for 3 full epochs (`bs=16, len=96, peak_ram=1,075 MiB`) via `scripts/run_stage07.py` |

---

## 4. Key Verified Metrics Summary

- **OCR (`n=2` scans, Tesseract `v5.5.3.20260724`):** Raw micro-CER `1.59%`, normalized micro-CER `0.64%` (`3/3` pages completed incl. Hindi CMap fallback).
- **Retrieval (Q01–Q10, 244 docs / 1M words):** BM25 Doc R@5 `1.00` / MRR@5 `0.7750`; Dense `1.00` / `0.8667`; Hybrid RRF `1.00` / `0.8167` (Passage R@5 `0.60`, MRR@5 `0.4033`).
- **GraphRAG (13 public docs, 80 nodes / 108 edges):** `108/108` provenance-verified edges; `0` private nodes; filters strictly enforced on traversed documents.
- **Reranker (`v3_human_reviewed`, 65 active human-reviewed pairs):** Frozen `config_a_pairwise_full49` achieved strict Doc R@5 `0.85` / MRR@5 `0.7333` (dedup Doc R@5 `1.00` / MRR@5 `0.7583`), honest regression vs Hybrid baseline (`0.90` / `0.7833` strict; `1.00` / `0.8167` dedup).
- **Comparison & Claims (`C01–C09`):** Accuracy `1.0000 (9/9)`, False Acceptance Rate `0.0000 (0/6)`, `C03` (`v1`) `supported` vs `C04` (`v2`) `unsupported`, `C07` denied & redacted (`0` Client B leaks).
- **Meeting Semantic Roles (`public_eval`, 337 spans, 12 classes):** Initial un-fine-tuned macro-F1 `0.0179` → TF-IDF `0.5110` → Fine-tuned contextual **`0.7349`** (accuracy `0.7181`).
- **Dependability (Stage 08):** Revision toggle `10/10`, Security & client isolation `12/12`, Failure injection `12` cases (`5` degraded recovery, `7` typed failure, `0` leaks, `0` corruptions).

---

## 5. Known Limitations, Reused Libraries & AI Assistance Disclosure

- **Honest Unfinished / Scope-Limited Items:**
  - Heavy transformer weights are omitted from the Code ZIP and reproduced locally via the scripts listed above.
  - Multi-tenant production auth (OAuth/JWT) is out of scope for the local single-user app; demo matter switching uses `X-VAIDH-Matter` / `X-VAIDH-Client` headers validated by `AccessGuard`.
  - Stage 05 v3 reranker regressed slightly on Q01–Q10 relative to Hybrid RRF; this is reported transparently without post-hoc tuning.
  - Weakest meeting semantic role class: `FACT` (`F1 = 0.1250`, often confused with `DOCUMENT_STATUS`).
  - Two historical pre-review blank-template tests (`tests/test_human_review_workflow.py`, `tests/test_stage05_v2_dataset.py`) remain unmodified and fail solely because the human owner completed the 70/70 review copy.
- **Reused Open-Source Libraries:** `PyMuPDF`, `pytesseract`, `Pillow`, `rank-bm25`, `sentence-transformers`, `faiss-cpu`, `networkx`, `torch`, `transformers`, `scikit-learn`, `numpy`, `pandas`, `psutil`, `fastapi`, `uvicorn`, `pytest`, `react`, `three`, `vite`, `lucide-react`.
- **AI Assistance Disclosure:** Engineering scaffolding, UI/shader authoring, automated test generation, and documentation drafting were assisted by Antigravity AI under owner supervision. All 70 relevance-review decisions in `manual_review_working_copy.csv` were genuinely reviewed and submitted by the human project owner.
