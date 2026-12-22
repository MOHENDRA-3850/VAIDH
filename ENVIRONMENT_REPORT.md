# VAIDH — Stage 01 Environment Report

**Generated:** 2026-12-20  
**Stage:** 01 — Environment Setup, Dependency Validation & Project Foundation  
**Status:** Foundation Complete (`15/15` automated tests passed). One external manual dependency remains (**Tesseract OCR binary + `hin`/`eng` tessdata**).

---

## 1. Host & Hardware Summary

| Property | Verified Value |
| --- | --- |
| **OS** | Windows 11 (`Windows-11-10.0.26300-SP0`) |
| **CPU** | AMD64 Family 25 Model 80 Stepping 0 (`AuthenticAMD`) — **6 physical / 12 logical cores** |
| **RAM** | **15.35 GiB total** (`3.20 GiB` available at Stage 01 check — close background apps before heavy embedding/training) |
| **Disk** | **458.38 GiB total**, **290.09 GiB free** after `.venv` install |
| **GPU / CUDA** | **None** (`torch.cuda.is_available() == False`) |
| **Git** | `git version 2.51.2.windows.1` |
| **System Python Installations** | `Python 3.12.1` (`C:\Users\mohen\AppData\Local\Programs\Python\Python312\python.exe`) and `Python 3.14.0` (untouched) |
| **Project Virtual Environment** | `c:\Users\mohen\OneDrive\Desktop\VAIDH PROJECT\.venv\Scripts\python.exe` (**Python 3.12.1**) |

---

## 2. Installed Core Python Packages (Zero Failures)

All 22 requested packages resolved and installed cleanly via prebuilt Windows `cp312` wheels (`INSTALL_EXIT=0`, CPU-only PyTorch wheel index `https://download.pytorch.org/whl/cpu`). Exact transitive lockfile: `requirements-lock.txt`. Full logs: `logs/pip_dry_run.log`, `logs/pip_install.log`.

| Package | Installed Version |
| --- | --- |
| `numpy` | `2.5.5` |
| `pandas` | `3.1.2` |
| `scipy` | `1.18.1` |
| `scikit-learn` | `1.10.0` |
| `pymupdf` | `2.3` |
| `pillow` | `13.0.0` |
| `pytesseract` | `0.3.13` |
| `rank-bm25` | `0.2.2` |
| `sentence-transformers` | `6.3.0` |
| `faiss-cpu` | `1.16.1` |
| `networkx` | `3.7` |
| `torch` | `2.16.0+cpu` |
| `transformers` | `5.27.1` |
| `datasets` | `5.2.0` |
| `accelerate` | `1.16.0` |
| `streamlit` | `1.68.0` |
| `fastapi` | `0.168.3` |
| `uvicorn` | `0.58.0` |
| `SQLAlchemy` | `2.1.10` |
| `psutil` | `7.2.2` |
| `tqdm` | `4.70.2` |
| `pytest` | `9.2.0` |

**Failed packages:** None (`0`).  
**Pretrained models downloaded in Stage 01:** None (per Stage 01 rules).

---

## 3. Issue Caught & Resolved During Stage 01

### Windows OpenMP / DLL Conflict (`torch` + `faiss-cpu`)
- **Symptom:** Initial `pytest` run failed `test_faiss_index_creation_and_search` with `Windows fatal exception: code 0xc0000008` and `ImportError: DLL load failed while importing _swigfaiss` when `faiss` was imported after `torch`.
- **Root-Cause Verification:**
  - `import faiss` standalone: **PASS** (`1.16.1`)
  - `import faiss` before `torch`: **PASS**
  - `import torch` before `faiss` with `KMP_DUPLICATE_LIB_OK=TRUE`: **PASS**
- **Fix Applied:** Added `os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")` at the top of `configs/settings.py` (imported before native ML modules). Also switched smoke test from deprecated `fitz` alias to `pymupdf` (eliminating `FutureWarning`).

*(Second initial failure was a fixture arithmetic typo in `test_metrics_match_assignment_pdf_examples`: `"a"*200` vs `"b"*3 + "a"*196 + "cc"` had edit distance 5 rather than 6; fixed with an unambiguous 3-sub + 1-del + 2-ins fixture.)*

---

## 4. Tesseract OCR Status

- **Executable found:** **No** (`available=False`)
- **Checked locations:** `PATH`, `C:\Program Files\Tesseract-OCR\tesseract.exe`, `C:\Program Files (x86)\Tesseract-OCR\tesseract.exe`, `C:\Users\mohen\AppData\Local\Programs\Tesseract-OCR\tesseract.exe`.
- **Missing language packs:** `eng`, `hin`.
- **Graceful handling:** `vaidh/ingestion/ocr_config.py` (`inspect_tesseract()`) detects availability and missing languages cleanly without crashing.
- **Action required before Stage 02 OCR runs:** Follow `INSTALLATION_GUIDE.md` Section 4 to install Tesseract OCR (with both `eng` and `hin` tessdata) manually — admin permissions may be required.

---

## 5. Automated Verification Results (`logs/stage01_pytest.log`)

Command: `.\.venv\Scripts\python.exe -m pytest -v --tb=short`  
Result: **`15 passed in 29.51s`** (`PYTEST_EXIT=0`, 0 failures, 0 warnings).

### Data Integrity Tests (`tests/test_data_integrity.py`)
- `test_dataset_version_and_required_files_exist` — **PASSED** (`applied-ai-assessment-five-days-v13`)
- `test_corpus_record_count_word_count_and_hashes` — **PASSED** (`244` records, `1,000,000` words, 0 SHA-256 errors)
- `test_meeting_splits_and_span_offsets` — **PASSED** (`80/10/10` meetings, `3,893/316/337` spans, 0 offset/overlap errors)
- `test_all_12_semantic_labels_present_and_ordered` — **PASSED** (exact IDs `0..11` matching `label_schema.json`)
- `test_original_file_manifest_checksums_unchanged` — **PASSED** (`132/132` file sizes and SHA-256 hashes intact)

### Component Smoke Tests (`tests/test_smoke.py`)
- `test_pymupdf_opens_sample_pdf` — **PASSED** (opened `matter-a/petition.pdf`)
- `test_tesseract_detection_returns_structured_status` — **PASSED** (graceful unavailable status)
- `test_pytorch_cpu_tensor_operation` — **PASSED** (`torch 2.16.0+cpu`)
- `test_transformers_and_sentence_transformers_import` — **PASSED**
- `test_faiss_index_creation_and_search` — **PASSED** (`IndexFlatIP`)
- `test_bm25_basic_search` — **PASSED** (`BM25Okapi`)
- `test_networkx_graph_creation` — **PASSED** (`MultiDiGraph`)
- `test_streamlit_and_stack_imports` — **PASSED** (all remaining libraries imported cleanly)
- `test_sqlite_database_creation` — **PASSED** (Unicode UTF-8 round-trip verified)
- `test_metrics_match_assignment_pdf_examples` — **PASSED** (CER, PRF1, Recall@5, MRR@5, Claim Acc/FAR, 12-class macro-F1)

---

## 6. Remaining Blockers & Notes Before Stage 02
1. **Manual Tesseract Install (Blocker for Stage 02 OCR):** Install Tesseract OCR 5.x for Windows with `eng` + `hin` tessdata (see `INSTALLATION_GUIDE.md`).
2. **Available RAM (`3.20 GiB` free):** Close unused heavy apps before Stage 03 dense embedding build and Stage 07 model training (or use free Colab T4 GPU for Task 4.2 fine-tuning).
3. **OneDrive Sync Overhead:** `.venv` sits inside a OneDrive-synced Desktop folder (which slowed package unpacking). Consider pausing OneDrive sync during heavy artifact writes/training if I/O feels slow.
