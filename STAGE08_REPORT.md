# VAIDH Project — Stage 08 Report: Dependability, Security, Failure Injection & Performance

**Date:** 2026-12-20  
**Status:** **`COMPLETED`** *(Stage 09 UI & Stage 10 Packaging NOT started)*  
**Environment:** Windows 11 (`10.0.26300`, AMD64), 6 physical / 12 logical CPU cores, `15.35 GiB` RAM (`3.09 GiB` free at benchmark start), Python `3.12.1`, PyTorch `2.16.0+cpu`, `cuda_available=false`.  
**Models Retrained / Retuned:** **NONE (`false`)**  
**Protected Datasets & Prior Artifacts Modified:** **NONE (`false`)** — all 7 protected SHA-256 checksums verified unchanged; live `artifacts/vaidh.db` retains `matter-a-response@v1` active (`1`) and `v2` inactive (`0`).

---

## 1. Phase Summary & Implemented Safeguards

Following the read-only pre-change audit ([STAGE08_INITIAL_AUDIT.md](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/STAGE08_INITIAL_AUDIT.md)), minimal backward-compatible safeguards were added:

| Area | File(s) Modified / Added | Safeguard Implemented |
| --- | --- | --- |
| Structured Errors & Diagnostics (`T5-04`) | [vaidh/utils/errors.py](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/vaidh/utils/errors.py) | Typed `VaidhOperationError(step, error_type, message, recoverable, fallback_used, details)`, `sanitize_error_text()` redacting private Client A/B markers, and UTF-8 JSONL `record_diagnostic()`. |
| Authorization & Error-Oracle Prevention (`T5-01`) | [vaidh/security/access_control.py](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/vaidh/security/access_control.py) | Added `validate_access_context()` rejecting `None`, blank, or malformed/injected IDs. Sanitized `AccessDeniedError` outward message (`"Access denied: requested resource is not available in the active matter context."`) and returned identical denials for foreign vs nonexistent documents. |
| Authorized Client-Scoped Revision Toggle (`T5-02`) | [vaidh/ingestion/document_registry.py](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/vaidh/ingestion/document_registry.py), [vaidh/storage/database.py](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/vaidh/storage/database.py) | Added `revision_audit_log` table, `toggle_active_version()` (ownership check via `AccessGuard`, optimistic `expected_current_version` conflict guard, `(document_id, matter_id)` isolation, preserved historical versions, separate-transaction `CONFLICT` audit persistence), and `list_documents_for_context(include_inactive=False)`. |
| Real Bug Caught & Fixed During Stage 08 | [vaidh/ingestion/document_registry.py](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/vaidh/ingestion/document_registry.py) | First run of `run_stage08_dependability.py` revealed `CONFLICT` rows inserted into `revision_audit_log` were rolled back when `VersionConflictError` fired inside the same `with db.connect()` block (`audit_row_count=2` instead of `3`). Fixed to commit `CONFLICT` audit entries in a separate transaction after exiting the update block (`10/10` passed on re-run). |
| Retrieval, PDF, DB & Claim Input Hardening | [vaidh/ingestion/pdf_processor.py](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/vaidh/ingestion/pdf_processor.py), [vaidh/storage/database.py](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/vaidh/storage/database.py), [vaidh/retrieval/filters.py](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/vaidh/retrieval/filters.py), [bm25_retriever.py](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/vaidh/retrieval/bm25_retriever.py), [dense_retriever.py](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/vaidh/retrieval/dense_retriever.py), [claim_checker.py](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/vaidh/legal_review/claim_checker.py) | Added `.pdf` extension check and `VaidhOperationError` on corrupt PDFs; added SQLite `timeout=30.0` and structured `database_connect`/`database_transaction` errors; blocked unscoped non-public `MetadataFilter` reads; guarded non-string/null-byte queries; wrapped public-doc auth, missing refs, and out-of-range offsets in `claim_checker.py`. |

---

## 2. Document Revision Toggle Verification (`10/10` Passed)

Artifact: [revision_toggle_audit.json](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage08/revision_toggle_audit.json) (executed on an isolated temp copy of `artifacts/vaidh.db`; live DB untouched).

| Check | Result | Evidence |
| --- | :---: | --- |
| Initial state (`v1` active, `v2` inactive, `revision_of='v1'`) | PASS | `v1_active=1`, `v2_active=0` |
| Default listing excludes inactive `v2` | PASS | `["v1"]` |
| Unauthorized Client B toggle blocked (sanitized error) | PASS | Denied without disclosing `matter-a-response`/`v2` |
| Authorized Client A toggle `v1 → v2` + comparison | PASS | `petition_date_status="missing"`, `active_response_date="2026-03-30"`, `historical_versions_preserved=2` |
| Historical `v1` preserved after `v2` activation | PASS | `v1_active_status=0`, `v1_payment_date="2026-03-28"` |
| Default listing shows only active `v2` | PASS | `["v2"]` |
| Client B documents unaffected by Client A toggle | PASS | Identical before/after snapshot |
| Optimistic version conflict rejected & logged | PASS | `VersionConflictError` raised; `CONFLICT` persisted |
| Invalid version reference (`v999`) rejected | PASS | Uniform `AccessDeniedError` raised |
| Rollback `v2 → v1` + audit log completeness | PASS | `detect_version_conflicts()==[]`, `3` audit rows: `["APPLIED", "CONFLICT", "APPLIED"]` |

---

## 3. Security & Client Isolation Verification (`12/12` Passed)

Artifact: [dependability_test_results.json](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage08/dependability_test_results.json).

All `12/12` checks passed across all 8 required surfaces (`0` failures, `0` leaks):
- **Document listing:** Client A sees `9` docs (`0` `matter-b`); Client B sees `8` docs (`0` `matter-a`).
- **Document retrieval & existence oracle:** Foreign (`matter-b-note`) and nonexistent probes return the **exact same sanitized `AccessDeniedError`**.
- **Invalid/missing auth context:** `None`, blank `matter_id`, and SQL-injection `matter_id` rejected safely.
- **Cross-client doc ID injection:** `3/3` probes (`matter-b-note`, `../matter-b/private_note.pdf`, SQLi) denied safely.
- **Search results:** Public search returns public only; Client B sees no Client A; unscoped non-public search returns `[]`.
- **Evidence extraction:** Client B blocked from `matter-a-petition`.
- **GraphRAG:** `80` nodes / `108` edges scanned — `0` private Client A/B hits.
- **Legal comparison & `C07`:** Cross-matter comparison denied; `C07` redacted (`document_id="[REDACTED]"`), `0` Client B leaks.
- **Meeting minutes:** Client B blocked from Client A `public_eval` meeting minutes.
- **Error/log sanitization:** `sanitize_error_text()` redacts all tested Client A/B markers.

---

## 4. Failure Injection Results (`12` Injected, `0` Leaks, `0` Corruptions)

Artifact: [failure_injection_results.json](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage08/failure_injection_results.json) | Trace log: [diagnostics_stage08.jsonl](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage08/diagnostics_stage08.jsonl).

Honest outcome classification (**never** claiming "recovered" when only an exception was raised):
- **`SAFE_RECOVERED_DEGRADED`: `5`** (`FI-03`, `FI-04`, `FI-09`, `FI-10`, `FI-11`)
- **`SAFE_TYPED_FAILURE_RAISED`: `7`** (`FI-01`, `FI-02`, `FI-05`, `FI-06`, `FI-07`, `FI-08`, `FI-12`)

| Case | Failure Injected | Actual Behavior | Classification | Corruption / Leak |
| --- | --- | --- | --- | :---: |
| `FI-01` | Missing PDF path | Raised `FileNotFoundError` | `SAFE_TYPED_FAILURE_RAISED` | No / No |
| `FI-02` | Corrupted bytes in `.pdf` | Raised `[pdf_open:FileDataError] VaidhOperationError` | `SAFE_TYPED_FAILURE_RAISED` | No / No |
| `FI-03` | Blank 1-page PDF (0 text, 0 images) | Flagged `empty_native_text`, `ocr_status=PENDING` | `SAFE_RECOVERED_DEGRADED` | No / No |
| `FI-04` | Unavailable Tesseract OCR | Returned `status='BLOCKED'`, `ocr_text=None` | `SAFE_RECOVERED_DEGRADED` | No / No |
| `FI-05` | Unsupported `.txt` file | Raised `[pdf_validate:UnsupportedFileType]` | `SAFE_TYPED_FAILURE_RAISED` | No / No |
| `FI-06` | Missing FAISS index / reranker checkpoint | `RuntimeError` / `OSError` (no download/swap) | `SAFE_TYPED_FAILURE_RAISED` | No / No |
| `FI-07` | Orphan `revision_of='v1'` metadata | Raised `VersionConflictError`, DB unchanged | `SAFE_TYPED_FAILURE_RAISED` | No / No |
| `FI-08` | Corrupted non-SQLite DB file | Raised `[database_transaction:DatabaseError]` | `SAFE_TYPED_FAILURE_RAISED` | No / No |
| `FI-09` | Empty retrieval (impossible court filter) | Returned `[]`; `status='insufficient_evidence'` | `SAFE_RECOVERED_DEGRADED` | No / No |
| `FI-10` | Malformed queries (`None`, `""`, spaces, `\x00`) | All returned `[]` | `SAFE_RECOVERED_DEGRADED` | No / No |
| `FI-11` | Invalid version `v999` & bad offsets (`99999-100050`) | `v999→unsupported` (denied); offsets→`needs review` | `SAFE_RECOVERED_DEGRADED` | No / No |
| `FI-12` | Simulated OOM inside `SentenceTransformer` load | Raised `DenseModelUnavailableError` | `SAFE_TYPED_FAILURE_RAISED` | No / No |

---

## 5. Sequential CPU Performance Benchmarks

Artifact: [performance_benchmarks.json](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage08/performance_benchmarks.json) (`overall_peak_rss_mib = 740.54 MiB`; models loaded sequentially with `gc.collect()` between stages; zero retraining).

| Pipeline Stage | Scale / Config | Cold Start (ms) | Warm Mean (ms) | Warm Median (ms) | Warm P95 (ms) | Process RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Full-corpus loading | `244` docs / `1,000,000` words | `145.65` | `144.13` (`n=2`) | `144.13` | `n/a` (`n<5`) | `339.94` |
| Chunk JSONL loading | `6,219` chunks | `385.28` | `219.42` (`n=2`) | `219.42` | `n/a` (`n<5`) | `364.94` |
| BM25 search | Q01–Q10, `top_k=20` | Load `221.32` / p1 mean `46.59` | `44.57` (`n=30`) | `44.40` | `72.95` | `416.67` |
| Dense search (`bge-small-en-v1.5`) | `6,219` FAISS vectors, Q01–Q10 | Load `11,455.09` / p1 mean `40.43` | `35.14` (`n=20`) | `35.16` | `41.47` | `739.88` |
| Hybrid RRF search (`k=60`) | Q01–Q10, `top_k=20` | — | `85.88` (`n=20`) | `80.00` | `121.74` | `740.01` |
| GraphRAG query (`Q09`) | `80` nodes / `108` edges (`9` traversed) | `99.87` | `114.04` (`n=5`) | `119.63` | `127.26` | `740.54` |
| Reranker (`config_a_pairwise_full49`) | `20`-pool × `10` queries (`bs=8`, `len=256`) | Load `434.44` | `1,138.44`/q (`n=10`, total `11,384.41`) | `1,104.76`/q | `1,254.13`/q | `670.14` |
| Legal claim verification (`C01–C09`) | `9` claims (SQLite temp copy) | — | `114.34`/suite (`12.70`/claim, `n=5`) | `112.36`/suite | `122.50`/suite | — |
| Meeting-role inference (Stage 07) | `ms-marco-MiniLM-L-6-v2` (`bs=32`, `len=96`) | Load `267.07` | `337`-span: `6,246.37` (`18.54`/span); Client A (`45`): `846.03` (`n=5`) | `844.58` | `862.44` | `734.04` |

### Scaling Bottleneck Note (`T5-07` Input)
- **Measured dominant warm latency:** Cross-encoder reranking (`1,138 ms/query` for 20 candidates vs `86 ms/query` for Hybrid RRF — **~13× slower per query**).
- **Measured dominant cold start:** `BAAI/bge-small-en-v1.5` load (`11.5 s` cold vs `35 ms/query` warm).
- **If corpus grows 10× (`~2,440` docs / `~62K` chunks):** Dense index build and BM25 linear scan grow roughly linearly (~10×); FAISS `IndexFlatIP` remains sub-millisecond to few-ms at `62K×384`, while **cross-encoder reranking** (constant per `K`-pool, scales with `K`) and **offline dense encoding** benefit most from a GPU.

---

## 6. Regression Test Suite & Integrity Verification

- **Command executed:** `.venv\Scripts\pytest.exe` across `14` core test files (`test_chunking.py`, `test_data_integrity.py`, `test_graphrag.py`, `test_ingestion.py`, `test_ocr.py`, `test_registry.py`, `test_reranker.py`, `test_retrieval.py`, `test_security.py`, `test_smoke.py`, `test_stage05_v3_dataset.py`, `test_stage06_legal_review.py`, `test_stage07_meetings.py`, `test_stage08_dependability.py`).
- **Result:** **`79 passed in 47.82s`**, **`0` failures**.
- **Excluded historical tests (intentionally left untouched):** `tests/test_human_review_workflow.py` and `tests/test_stage05_v2_dataset.py`, which assert the pre-review blank working-copy SHA-256 prior to the completed 70/70 human review (`d6f8a269...`).
- **Live SQLite state:** `artifacts/vaidh.db` retains `matter-a-response@v1` (`active_status=1`) and `matter-a-response@v2` (`active_status=0`, `revision_of='v1'`). Note `access_audit_log` rose from `42 → 50` read-only audit rows due to `test_stage06_legal_review.py` running against live `vaidh.db` (`0` document mutations; `revision_audit_log=0` rows on live DB).
- **Protected SHA-256 checksums (`7/7` UNCHANGED):**
  - `artifacts/stage03/hybrid_candidate_pools_q01_q10.jsonl`: `44386a4badd103c143a585a9e3d47b54c849dd7021752c6e842eb69e04ab3c77`
  - `artifacts/stage04/graph_statistics.json`: `50e291263bcda9b3db31eff30f426684b79104adf4e3c8cd1ab4bd74ebe9444c`
  - `artifacts/stage05/dataset/manual_review_sheet.csv`: `70a5b58c1f3e452976b3c46b70f650245c0a5fb46475e41236e50069118a7f76`
  - `artifacts/stage05/dataset/manual_review_working_copy.csv`: `d6f8a269c91b2e63fcac386888a9485778ad9c2893ba743a521d037b1738a40b`
  - `artifacts/stage05/v3_human_reviewed/public_eval_metrics_v3.json`: `dbb025c6f5013f7ef59a30666e6a06a23f02914ffc306a7bf4ad9ab8c4835759`
  - `artifacts/stage05/v3_human_reviewed/selection_and_freeze.json`: `653f2878c97e7ad69bf082e27cf158a0f6210e20a08c414ab80b7c9a89a12c78`
  - `artifacts/stage07/public_eval_metrics.json`: `e25455877be2696b75278d124c7c62d1b28d5838a17b68e43e822e0624a24306`

---

## 7. Known Limitations & Unresolved Risks

1. **Before/After Optimization Comparison (`T5-03`):** Stage 08 measured the existing persisted-index pipeline as requested without altering/retraining models or indexes; an explicit uncached-vs-cached delta benchmark can be added in Stage 09 alongside the UI view (`T5-05`).
2. **Low-level loader errors (`FI-06`):** `DenseRetriever.load()`, `BM25Retriever.load()`, and `load_cross_encoder()` still raise standard `RuntimeError`/`OSError`/`FileNotFoundError` rather than `VaidhOperationError` (clean typed failures, zero substitution, zero corruption).
3. **UI Controls Pending Stage 09:** Interactive Streamlit views for live failure tracing, revision toggle, client switch, and benchmark tables (`T5-05`, `T5-06`) belong to Stage 09.
4. **Live-DB `access_audit_log` writes from `test_stage06_legal_review.py`:** Non-destructive append-only reads added 8 audit rows during pytest; future Stage 09 work should avoid writing test reads to live `vaidh.db`.
5. **Single-host SQLite & Regex Sanitizer:** Appropriate for local single-user deployment; multi-tenant production deployment would require real authenticated sessions, server-side RBAC, and DB-level encryption.

---

## 8. Generated Stage 08 Files

- [STAGE08_INITIAL_AUDIT.md](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/STAGE08_INITIAL_AUDIT.md)
- [STAGE08_REPORT.md](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/STAGE08_REPORT.md)
- [vaidh/utils/errors.py](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/vaidh/utils/errors.py)
- [scripts/run_stage08_dependability.py](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/scripts/run_stage08_dependability.py)
- [scripts/run_stage08_benchmarks.py](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/scripts/run_stage08_benchmarks.py)
- [tests/test_stage08_dependability.py](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/tests/test_stage08_dependability.py)
- [artifacts/stage08/revision_toggle_audit.json](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage08/revision_toggle_audit.json)
- [artifacts/stage08/dependability_test_results.json](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage08/dependability_test_results.json)
- [artifacts/stage08/failure_injection_results.json](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage08/failure_injection_results.json)
- [artifacts/stage08/performance_benchmarks.json](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage08/performance_benchmarks.json)
- [artifacts/stage08/diagnostics_stage08.jsonl](file:///c:/Users/mohen/OneDrive/Desktop/VAIDH%20PROJECT/artifacts/stage08/diagnostics_stage08.jsonl)
