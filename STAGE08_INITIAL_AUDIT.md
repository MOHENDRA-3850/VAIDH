# VAIDH Project — Stage 08 Initial Read-Only Dependability Audit

**Date:** 2026-12-20  
**Scope:** Read-only pre-change audit of authentication/authorization, document-level ACL, version/revision handling, retrieval & GraphRAG isolation, provenance, model loading, DB/file error handling, and logging/exception management.  
**Live DB State Observed:** `artifacts/vaidh.db` — `11` document rows (`1` duplicate alias, `9` pages, `3` OCR results, `69` entities, `12` chunks, `42` prior `access_audit_log` rows). Client A `matter-a-response@v1` is **ACTIVE (`active_status=1`)** and `matter-a-response@v2` is **INACTIVE (`active_status=0`, `revision_of='v1'`)**.

---

## Executive Summary of Audit Domains

| # | Audit Domain | Primary Files Inspected | Current State | Key Weakness / Gap Found | Severity |
| --- | --- | --- | --- | --- | --- |
| 1 | Client Authentication & Authorization | `vaidh/security/access_control.py` | Partial | `AccessContext` is unvalidated (passing `None` or non-string triggers `AttributeError`); `can_access` checks `matter_id`/`client_id` equality, which is good, but no dedicated identity validation helper rejects whitespace/unknown client IDs cleanly. | **HIGH** |
| 2 | Document-Level Access Control & Error Leakage | `vaidh/security/access_control.py`, `vaidh/legal_review/claim_checker.py` | Partial | **Existence oracle & metadata leak:** `require_document_access()` raises `KeyError("Document not found in registry: <id>")` for nonexistent documents vs `AccessDeniedError("Access denied to document '<id>@<ver>' for matter '<actor>': resource_belongs_to_different_matter")` for another client's document. This discloses both existence and version tag of private documents. `list_documents(matter_id=None)` in `DocumentRegistry` returns all clients' documents without authorization! | **HIGH** |
| 3 | Active / Inactive Document-Version Handling | `vaidh/ingestion/document_registry.py`, `vaidh/security/access_control.py` | Partial | `register_document()` does **not** reject creating a second active version for the same `document_id` (only `detect_version_conflicts()` catches it later). `require_document_access(version=None)` uses `ORDER BY active_status DESC, version DESC LIMIT 1`, which falls back to an **inactive** version if none are active and sorts versions lexicographically (`"v9" > "v10"`). | **MEDIUM** |
| 4 | `response_v1` / `response_v2` Revision Toggle | `vaidh/ingestion/document_registry.py`, `vaidh/storage/database.py` | Weak | `set_active_version(document_id, target_version)` performs **no ownership/authorization check**, writes **no revision audit log**, accepts no actor/reason/expected-current-version guard, and does not restrict updates to the caller's `matter_id`. | **HIGH** |
| 5 | Retrieval Filters & Client Separation | `vaidh/retrieval/filters.py`, `bm25_retriever.py`, `dense_retriever.py`, `hybrid_retriever.py`, `corpus_loader.py` | Strong | Public corpus strictly enforces `matter_id=None` and `scope='public_corpus'`. Non-public filter in `MetadataFilter.matches()` checks `if rec_matter is not None and rec_matter != self.active_matter_id: return False` — **weak edge case:** if caller passes a custom non-public `scope` with `active_matter_id=None`, private records with `matter_id=None` (if any) would match, though `matter-a`/`matter-b` records are still blocked. Empty/whitespace queries return `[]` safely; malformed non-string queries are not explicitly validated. | **LOW** |
| 6 | GraphRAG Public / Private Boundaries | `vaidh/graphrag/knowledge_graph.py`, `graph_queries.py`, `graphrag_engine.py` | Strong | Graph contains only 13 public corpus records (`80` nodes, `108` provenance-verified edges). `GraphRAGEngine.query()` enforces `MetadataFilter` on every traversed document and keeps `text_evidence` separate from `graph_evidence`. Does not explicitly reject non-public `MetadataFilter` attempts that try to inject private entities into the public graph query. | **LOW** |
| 7 | Evidence Citation & Provenance Handling | `vaidh/legal_review/evidence_extractor.py`, `account_comparator.py`, `claim_checker.py`, `vaidh/meeting_analysis/minutes_generator.py` | Strong | Exact Unicode text, page numbers, zero-based codepoint offsets, `passage_sha256`, `extraction_method`, and `active_status` are preserved throughout. `claim_checker.py` catches `AccessDeniedError` and redacts `C07` text cleanly. **Gap:** `claim_checker.py` does not catch `KeyError` (missing doc/page) or invalid `offset_start`/`offset_end` bounds! | **MEDIUM** |
| 8 | Model / Checkpoint Loading & Failure Handling | `vaidh/retrieval/dense_retriever.py`, `vaidh/reranker/cross_encoder_reranker.py`, `vaidh/meeting_analysis/classifier.py` | Partial | `DenseRetriever._load_model()` wraps failures in `DenseModelUnavailableError` cleanly. **Gap:** `DenseRetriever.load()` (`faiss.read_index`), `BM25Retriever.load()` (`pickle.load`), `load_cross_encoder()`, and `load_contextual_classifier()` raise raw `RuntimeError`/`OSError`/`FileNotFoundError` with no structured error context or diagnostic trace. | **MEDIUM** |
| 9 | Database & File-Processing Error Handling | `vaidh/storage/database.py`, `vaidh/ingestion/pdf_processor.py`, `vaidh/ingestion/ocr_processor.py` | Partial | `OCRProcessor.process_pdf_page()` safely catches exceptions and returns `status="FAILED"`. **Gaps:** `VaidhDatabase.connect()` has no busy timeout (`timeout=30.0`) or structured DB-unavailable error wrapper. `pdf_processor.discover_pdf()` and `extract_pdf_pages()` do not validate `.pdf` extension or wrap corrupted-PDF `pymupdf.FileDataError` into a typed operational error. | **MEDIUM** |
| 10 | Logging & Exception Management | `vaidh/utils/logging_config.py`, `vaidh/utils/` | Gap | `vaidh/utils/errors.py` (planned in `REQUIREMENT_TRACEABILITY.md` `T5-04`) does **not yet exist**. There is no unified `VaidhOperationError(step, error_type, message, recoverable, fallback_used)` or persistent structured `diagnostics.jsonl` trace writer. Also `access_audit_log` records raw `target_resource_id` even on unauthorized probes — safe inside DB-internal admin logs, but **never** expose raw internal details in client-facing error messages. | **HIGH** |

---

## Detailed Concrete Weaknesses Identified Before Editing

### W1 — Cross-Client Error Oracle & Metadata Disclosure (`vaidh/security/access_control.py`)
- Currently `AccessDeniedError.__init__` formats:
  ```python
  f"Access denied to {resource_type} '{target_resource_id}' for matter '{actor_matter_id}': {reason}"
  ```
- Returning `target_resource_id` (which includes `@v2` version tag) and `reason="resource_belongs_to_different_matter"` confirms to an unauthorized caller that a private document exists in another client's matter!
- Similarly, `require_document_access()` throws `KeyError` for nonexistent docs vs `AccessDeniedError` for another client's doc, creating a textbook existence oracle.
- **Minimal fix:** Add a safe external message method / default sanitized message (`"Access denied: requested resource is not available in the active matter context."`) while preserving structured internal audit logging inside `access_audit_log` (without ever logging document titles, text, or private excerpts). Add strict `validate_access_context(context)` rejecting `None`, blank, or malformed matter IDs.

### W2 — Unauthorized & Unaudited Document Revision Toggle (`vaidh/ingestion/document_registry.py`)
- `set_active_version(document_id, target_version)` currently requires no `AccessContext` or `AccessGuard`, records no `revision_audit_log` row, does not verify caller ownership, and accepts no `reason` or `expected_active_version`.
- **Minimal fix:**
  1. Add `revision_audit_log` table in `vaidh/storage/database.py` (non-destructive `CREATE TABLE IF NOT EXISTS`, backward-compatible with existing `artifacts/vaidh.db`).
  2. Add `toggle_active_version(..., actor_context, guard, document_id, target_version, reason="", expected_current_version=None)` to `DocumentRegistry`, keeping the legacy `set_active_version()` method signature backward-compatible (optionally accepting `actor_context`/`guard` kwargs so existing Stage 02 unit tests remain untouched!).
  3. Enforce `guard.require_access` on the target document's `matter_id`/`client_id`/`scope`, run atomically in a single SQLite transaction, validate `target_version` exists, check `expected_current_version` if supplied, preserve old versions intact (`active_status=0`), and write an immutable row to `revision_audit_log`.
  4. Add `list_active_documents_for_context(context, guard, include_inactive=False)` so default retrieval/listing excludes inactive versions and respects client ownership.

### W3 — Missing `vaidh/utils/errors.py` & Structured Diagnostic Traces (`T5-04`)
- No unified typed error or JSONL diagnostics trace exists yet.
- **Minimal fix:** Create `vaidh/utils/errors.py` with:
  - `VaidhOperationError(step, error_type, message, recoverable=False, fallback_used=None, cause=None)`
  - `sanitize_log_text(text)` helper stripping known private Client A/B marker patterns before writing error diagnostics if ever accidentally embedded.
  - `record_diagnostic(event, log_path=...)` writing UTF-8 JSONL to `logs/diagnostics.jsonl` (or custom path in tests).

### W4 — Unvalidated Inputs & Missing Error Wrappers Across Ingestion, Models, Claims, and Retrieval
- `pdf_processor.py`: reject non-`.pdf` extensions cleanly; wrap missing/corrupted PDF opens into `VaidhOperationError`.
- `database.py`: add `timeout=30.0` to `sqlite3.connect` and wrap DB connection/init errors safely when path is invalid/unreadable.
- `dense_retriever.py` / `bm25_retriever.py` / `cross_encoder_reranker.py` / `classifier.py`: leave existing public behavior intact; ensure failure injection checks cleanly verify missing/corrupt checkpoints without fabricating fallback outputs.
- `claim_checker.py`: guard against `KeyError` (missing doc/page/invalid version) and out-of-range offsets, returning structured safe errors without exposing private text.
- `minutes_generator.py`: keep strict `AccessGuard` check and return sanitized error message on cross-client calls (already blocks Client B cleanly).

### W5 — Non-Mutating Stage 08 Testing Rule
- Live `artifacts/vaidh.db` MUST remain in its original assignment state (`matter-a-response@v1` active=1, `v2` active=0) after all Stage 08 tests and benchmarks!
- All revision-toggle tests, unauthorized-access probes, and DB failure injections will execute against **isolated temporary SQLite copies** created in `tmp_path` or `artifacts/stage08/temp/` (cleaned up afterward).

---

## Protected Artifact Baseline Checksums (Verified Untouched at Audit Start)

| Artifact | SHA-256 |
| --- | --- |
| `artifacts/stage03/hybrid_candidate_pools_q01_q10.jsonl` | `44386a4badd103c143a585a9e3d47b54c849dd7021752c6e842eb69e04ab3c77` |
| `artifacts/stage04/graph_statistics.json` | `50e291263bcda9b3db31eff30f426684b79104adf4e3c8cd1ab4bd74ebe9444c` |
| `artifacts/stage05/dataset/manual_review_sheet.csv` | `70a5b58c1f3e452976b3c46b70f650245c0a5fb46475e41236e50069118a7f76` |
| `artifacts/stage05/dataset/manual_review_working_copy.csv` | `d6f8a269c91b2e63fcac386888a9485778ad9c2893ba743a521d037b1738a40b` |
| `artifacts/stage05/v3_human_reviewed/public_eval_metrics_v3.json` | `dbb025c6f5013f7ef59a30666e6a06a23f02914ffc306a7bf4ad9ab8c4835759` |
| `artifacts/stage05/v3_human_reviewed/selection_and_freeze.json` | `653f2878c97e7ad69bf082e27cf158a0f6210e20a08c414ab80b7c9a89a12c78` |
| `artifacts/stage07/public_eval_metrics.json` | `e25455877be2696b75278d124c7c62d1b28d5838a17b68e43e822e0624a24306` |

---

## Audit Verdict & Next Action

- **Critical data corruption or cross-client leakage in existing persisted outputs?** **NO.** Prior Stage 03, 04, 05, 06, and 07 artifacts respect public/private boundaries and protected checksums are intact.
- **Concrete hardening required before verification:** **YES** (`W1`–`W4`: sanitized error messages & context validation, authorized/audited revision toggle + active-only listing, `vaidh/utils/errors.py` structured diagnostics, and safe input/bounds/file/DB error wrappers).
- **Proceeding to:** Phase 2 — Minimal, backward-compatible implementation of safeguards and revision toggle.
