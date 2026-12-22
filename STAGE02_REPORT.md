# VAIDH — Stage 02 Report
## PDF Ingestion, OCR Pipeline, NER, Document Registry & Version Management

**Generated:** 2026-12-20  
**Updated:** 2026-12-20 (Post-Tesseract OCR completion & quality verification)  
**Environment:** `.venv` (`Python 3.12.1`, `PyMuPDF 2.3`, `pytesseract 0.3.13`, `Pillow 13.0.0`, **`tesseract v5.5.3.20260724`**, SQLite stdlib)  
**Overall Stage 02 Status:** **`COMPLETED`** — All native PDF ingestion, Tesseract OCR execution (`3/3` pages completed), CER quality verification, SQLite registry, duplicate detection, versioning, client isolation, NER, chunking, and automated tests (`39/39` passed) are complete. **Zero blockers remain.**

---

## 1. OCR Verification Summary Table

| Metric | Result |
| --- | --- |
| **Tesseract version** | `tesseract v5.5.3.20260724` (`C:\Program Files\Tesseract-OCR\tesseract.exe`) |
| **English language (`eng`)** | **Available** (`['eng', 'hin', 'osd']`) |
| **Hindi language (`hin`)** | **Available** (`['eng', 'hin', 'osd']`) |
| **Pages attempted** | **3** |
| **Pages successfully OCR-processed** | **3** |
| **Pages failed / blocked** | **0 failed, 0 blocked** |
| **English CER (`controlled_ocr_en_scan.pdf` p.1)** | Raw: **`0.9404%`** (`3/319`) · Normalized: **`0.0000%`** (`0/318`) |
| **Hindi CER (`controlled_ocr_hi_scan.pdf` p.1)** | Raw: **`2.2727%`** (`7/308`) · Normalized: **`1.3029%`** (`4/307`) |
| **Hindi Statute p.2 CER (`statute_contract_source_hi.pdf` p.2)** | **`NOT EVALUATED`** (no ground-truth reference supplied) |
| **Overall CER (`n=2` evaluated scans)** | Raw micro: **`1.5949%`** (`10/627`) · Raw macro: **`1.6066%`** · Norm micro: **`0.6400%`** (`4/625`) · Norm macro: **`0.6515%`** |
| **Full automated tests** | **`39 passed in 40.77s`** (`PYTEST_EXIT=0`, 0 failures, 0 warnings) |

*Normalization declared identically for reference and hypothesis:*
- **Raw:** None (exact Unicode code points, exact newlines & spaces).
- **Normalized:** Unicode NFC + collapse all whitespace runs to a single space.

---

## 2. Per-Page OCR Quality & Manual Inspection

| Document ID | Physical Page | Lang | Mean Conf | Chars | Status | Critical Token Preservation | Manual Quality Inspection |
| --- | ---: | --- | ---: | ---: | --- | --- | --- |
| `controlled-ocr-en@v1` | `1` | `eng` | **`95.56%`** | `321` | `COMPLETED` | `OCR-2026-004`, `480,000`, `80,000`, `NOT`, `not` — **all `True`** | Clean exact English text; raw `0.94%` CER (`1 sub, 0 del, 2 ins`) comes solely from line-wrapping / blank lines (`norm CER = 0.00%`). |
| `controlled-ocr-hi@v1` | `1` | `hin` | **`93.61%`** | `312` | `COMPLETED` | `4,80,000`, `80,000`, `नहीं` — **`True`**; `OCR-2026-004` — **`False`** | Hindi Devanagari prose is spotless. **Real limitation caught:** single-language `hin` misread the embedded Latin code `OCR-2026-004` as **`000२-2026-004`** (`O→0`, `C→0`, `R→२`), accounting for all 4 normalized edits. *(Mixed-script `hin+eng` could reduce this in future work.)* |
| `statute-contract-source-hi@download-snapshot` | `2` | `hin` | **`92.67%`** | `2,819` | `COMPLETED` | No GT supplied (`NOT EVALUATED`) | **Major recovery over corrupted native CMap:** native PyMuPDF yielded `'िह करार जो विवित: प्रितणिीय ि हो'`; Tesseract `hin` recovered `'(छ) वह करार जो विधित: प्रवर्तनीय न हो, शून्य कहलाता है;'`. Minor errors observed: clause `(ञ)` misread as `(ज)`, visarga `ः` occasionally read as `:`, and `अध्याय I` read as `अध्याय ।`. |

**Native Extraction Preservation Check:** **`passed = True`** — all `document_pages.native_text` SHA-256 hashes (including empty text on scans and corrupted text on Hindi statute p.2) remain untouched; OCR outputs are stored strictly in `ocr_results`.

---

## 3. Stage 02 Component Status Breakdown

| Component | Status | Evidence |
| --- | --- | --- |
| PDF discovery & SHA-256 verification (12 PDFs) | **COMPLETED** | `artifacts/stage02/stage02_summary.json`, `tests/test_ingestion.py` |
| Native page-level extraction (6 clean pages) | **COMPLETED** | English Contract Act p.31 + all 5 client PDFs; exact Unicode & `ﬁ` (`U+FB01`) preserved |
| Scanned / corrupted-text detection (3 pages flagged) | **COMPLETED** | 2 image-only synthetic scans + 1 corrupted Devanagari CMap page |
| Tesseract OCR execution (`eng` + `hin`) | **COMPLETED** | `3/3` pages `COMPLETED`, `0` failed, `0` blocked; `logs/ocr_verification.log` |
| CER evaluation vs `ocr_ground_truth.jsonl` | **COMPLETED** | `artifacts/stage02/ocr_quality_report.json` (`n=2` evaluated, `1` `NOT EVALUATED`) |
| SQLite document registry, duplicates & versioning | **COMPLETED** | `artifacts/vaidh.db`; `11` versions / `10` unique IDs / `1` Hindi duplicate alias / `0` conflicts |
| Client isolation & audit logging (`AccessGuard`) | **COMPLETED** | `tests/test_security.py` (4/4 passed); C07 blocked; Client A `public_eval` meeting isolated |
| Rule-based legal NER (exact offsets) | **COMPLETED** | `69` entities (`AMOUNT`: 21, `DATE`: 11, `DOCUMENT_REF`: 15, `PARTY`: 22) |
| Deterministic page/paragraph/sentence chunking | **COMPLETED** | `12` lossless chunks over clean native pages |
| Full Stage 01 + Stage 02 automated test suite | **COMPLETED** | **`39 passed in 40.77s`** (`logs/stage02_ocr_pytest.log`) |

---

## 4. Exact Registry & Pipeline Counts (`artifacts/stage02/stage02_summary.json`)

- **PDFs discovered:** `12` (`7` raw public PDFs + `5` client PDFs)
- **Document versions registered:** `11` across `10` unique `document_id`s
  - `NATIVE_EXTRACTED`: `6` (Contract Act EN p.31 + all 5 client PDFs)
  - `OCR_COMPLETED`: `2` (`controlled-ocr-en@v1`, `controlled-ocr-hi@v1`)
  - `OCR_FALLBACK_COMPLETED`: `1` (`statute-contract-source-hi@download-snapshot` p.2)
  - `DISCOVERED_SOURCE_ONLY`: `2` (`statute-arbitration_source_en.pdf`, `statute-limitation_source_en.pdf`)
- **Duplicate documents:** `1` (`statute_contract_source_hi_duplicate.pdf` → alias, SHA-256 `99f550c8...74e`)
- **Version conflicts:** `0` (`matter-a-response@v1` remains active, `@v2` inactive, `revision_of="v1"`)
- **Chunks:** `12` · **Entities:** `69` · **OCR results:** `3` (`COMPLETED: 3`)

---

## 5. Additional Infrastructure Catch Resolved
During the expanded 39-test run, `test_faiss_index_creation_and_search` hit Windows DLL load-order error `0xc0000008` when `faiss` was imported after `pymupdf 2.3` (`onnxruntime`) + `pytesseract` + `torch` in the same process. Confirmed importing `faiss` **first** resolves it cleanly (`ALL OK when faiss FIRST: 1.16.1 2.3 2.16.0+cpu`). Added a clean preload guard in `tests/conftest.py` (to be mirrored in `app/streamlit_app.py` at Stage 09), after which all **`39/39`** tests passed with 0 warnings.

---

## 6. Deliverables Created / Updated
- **Scripts:** `scripts/run_ocr_verification.py`, updated `scripts/run_stage02.py`, updated `vaidh/ingestion/ocr_processor.py` (explicit `preprocessing` provenance)
- **Artifacts:** `artifacts/stage02/ocr_quality_report.json`, updated `artifacts/stage02/stage02_summary.json`, updated `artifacts/stage02/extracted_pages_metadata.json`, updated `artifacts/vaidh.db`
- **Logs:** `logs/ocr_verification.log`, `logs/stage02_ocr_pytest.log`
- **Tests:** expanded `tests/test_ocr.py` (7 comprehensive OCR/CER/persistence/failure tests), updated `tests/conftest.py` (FAISS preload guard)
- **Reports:** updated `STAGE02_REPORT.md`, `PROJECT_STRUCTURE.md`

**Stage 03 has NOT been started.** Ready for technical review and approval to proceed.
