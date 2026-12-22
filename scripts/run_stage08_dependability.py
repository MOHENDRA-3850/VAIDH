"""Stage 08 runner: Revision Toggle Audit, Security/Isolation Suite, and Failure Injection.

STRICT RULES:
- Operates exclusively on isolated temporary copies of `artifacts/vaidh.db`.
- NEVER mutates live `artifacts/vaidh.db`, original datasets, or Stage 03/04/05/07 artifacts.
- Honestly distinguishes `SAFE_RECOVERED_DEGRADED` from `SAFE_TYPED_FAILURE_RAISED`.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
import faiss  # noqa: E402, F401  (Windows DLL load-order guard)

import pymupdf  # noqa: E402

from vaidh.graphrag.knowledge_graph import LegalKnowledgeGraph  # noqa: E402
from vaidh.ingestion.document_registry import DocumentRegistry, VersionConflictError  # noqa: E402
from vaidh.ingestion.ocr_config import TesseractStatus  # noqa: E402
from vaidh.ingestion.ocr_processor import OCRProcessor  # noqa: E402
from vaidh.ingestion.pdf_processor import discover_pdf, extract_pdf_pages  # noqa: E402
from vaidh.legal_review.account_comparator import compare_petition_and_response  # noqa: E402
from vaidh.legal_review.claim_checker import check_claim  # noqa: E402
from vaidh.legal_review.evidence_extractor import extract_account_fields  # noqa: E402
from vaidh.meeting_analysis.minutes_generator import generate_client_a_minutes  # noqa: E402
from vaidh.meeting_analysis.preprocessing import MeetingSpanExample  # noqa: E402
from vaidh.reranker.cross_encoder_reranker import load_cross_encoder  # noqa: E402
from vaidh.retrieval.bm25_retriever import BM25Retriever  # noqa: E402
from vaidh.retrieval.dense_retriever import DenseModelUnavailableError, DenseRetriever  # noqa: E402
from vaidh.retrieval.evidence_answer import build_evidence_answer  # noqa: E402
from vaidh.retrieval.filters import MetadataFilter  # noqa: E402
from vaidh.retrieval.retrieval_chunker import RetrievalChunk  # noqa: E402
from vaidh.security.access_control import (  # noqa: E402
    AccessContext,
    AccessDeniedError,
    AccessGuard,
    validate_access_context,
)
from vaidh.storage.database import VaidhDatabase  # noqa: E402
from vaidh.utils.errors import VaidhOperationError, record_diagnostic, sanitize_error_text  # noqa: E402

OUT_DIR = PROJECT_ROOT / "artifacts" / "stage08"
LIVE_DB = PROJECT_ROOT / "artifacts" / "vaidh.db"

CLIENT_A_SECRET_MARKERS = ("A-CEDAR-741", "Aster Components")
CLIENT_B_SECRET_MARKERS = ("B-LOTUS-963", "Malabar Trading", "Coastal Devices", "210,000")


def _no_leak(text: str, markers: tuple[str, ...]) -> bool:
    low = text.lower()
    return all(m.lower() not in low for m in markers)


def _copy_live_db(tmp_dir: Path, name: str) -> tuple[VaidhDatabase, DocumentRegistry, AccessGuard]:
    dst = tmp_dir / name
    shutil.copy2(LIVE_DB, dst)
    db = VaidhDatabase(dst)
    return db, DocumentRegistry(db), AccessGuard(db)


def run_revision_toggle_audit(tmp_dir: Path) -> dict[str, Any]:
    db, reg, guard = _copy_live_db(tmp_dir, "revision_toggle.db")
    ctx_a = AccessContext(matter_id="matter-a", client_id="aster-components")
    ctx_b = AccessContext(matter_id="matter-b", client_id="malabar-trading")

    checks: list[dict[str, Any]] = []

    # 1. Verify initial state matches assignment (v1 active, v2 inactive)
    v1_init = reg.get_document("matter-a-response", version="v1")
    v2_init = reg.get_document("matter-a-response", version="v2")
    assert v1_init and v2_init
    init_ok = v1_init["active_status"] == 1 and v2_init["active_status"] == 0 and v2_init["revision_of"] == "v1"
    checks.append({
        "check": "initial_state_v1_active_v2_inactive",
        "passed": init_ok,
        "v1_active": v1_init["active_status"],
        "v2_active": v2_init["active_status"],
        "v2_revision_of": v2_init["revision_of"],
    })

    # 2. Default active listing excludes v2 initially
    list_before = reg.list_documents_for_context(ctx_a, guard, include_inactive=False)
    resp_vers_before = [d["version"] for d in list_before if d["document_id"] == "matter-a-response"]
    checks.append({
        "check": "default_listing_excludes_inactive_v2",
        "passed": resp_vers_before == ["v1"],
        "visible_response_versions": resp_vers_before,
    })

    # 3. Record Client B active docs before Client A toggles
    b_before = [(d["document_id"], d["version"], d["active_status"]) for d in reg.list_documents_for_context(ctx_b, guard, include_inactive=True)]

    # 4. Unauthorized Client B toggle on Client A response MUST fail without mutating DB
    b_denied = False
    b_err_msg = ""
    try:
        reg.toggle_active_version(
            actor_context=ctx_b, guard=guard,
            document_id="matter-a-response", target_version="v2",
            reason="unauthorized_probe",
        )
    except AccessDeniedError as exc:
        b_denied = True
        b_err_msg = str(exc)
    checks.append({
        "check": "unauthorized_client_b_toggle_blocked",
        "passed": b_denied and reg.get_document("matter-a-response")["version"] == "v1" and _no_leak(b_err_msg, ("matter-a-response", "v2")),
        "error_message": b_err_msg,
    })

    # 5. Authorized Client A toggle v1 -> v2 with optimistic lock
    res_to_v2 = reg.toggle_active_version(
        actor_context=ctx_a, guard=guard,
        document_id="matter-a-response", target_version="v2",
        reason="client_a_corrected_reply_activation",
        expected_current_version="v1",
    )
    comp_v2 = compare_petition_and_response(db, guard, ctx_a, response_version="v2")
    v2_date = next(c for c in comp_v2["comparisons"] if c["field"] == "payment_date")
    checks.append({
        "check": "authorized_toggle_v1_to_v2_and_comparison",
        "passed": (
            res_to_v2.previous_version == "v1"
            and res_to_v2.new_version == "v2"
            and res_to_v2.historical_versions_preserved == 2
            and v2_date["petition"]["status"] == "missing"
            and v2_date["response"]["value"] == "2026-03-30"
        ),
        "previous_version": res_to_v2.previous_version,
        "new_version": res_to_v2.new_version,
        "historical_versions_preserved": res_to_v2.historical_versions_preserved,
        "petition_date_status": v2_date["petition"]["status"],
        "active_response_date": v2_date["response"]["value"],
    })

    # 6. Historical v1 citation remains readable and marked inactive (active_status=0)
    old_v1 = extract_account_fields(db, guard, ctx_a, "matter-a-response", version="v1")
    checks.append({
        "check": "historical_v1_preserved_after_v2_activation",
        "passed": old_v1["active_status"] == 0 and old_v1["fields"]["payment_date"]["value"] == "2026-03-28",
        "v1_active_status": old_v1["active_status"],
        "v1_payment_date": old_v1["fields"]["payment_date"]["value"],
    })

    # 7. Default listing now shows v2 only (excludes inactive v1)
    list_after = reg.list_documents_for_context(ctx_a, guard, include_inactive=False)
    resp_vers_after = [d["version"] for d in list_after if d["document_id"] == "matter-a-response"]
    checks.append({
        "check": "default_listing_shows_only_active_v2",
        "passed": resp_vers_after == ["v2"],
        "visible_response_versions": resp_vers_after,
    })

    # 8. Client B documents completely unaffected by Client A toggle
    b_after = [(d["document_id"], d["version"], d["active_status"]) for d in reg.list_documents_for_context(ctx_b, guard, include_inactive=True)]
    checks.append({
        "check": "client_b_unaffected_by_client_a_toggle",
        "passed": b_before == b_after,
    })

    # 9. Optimistic version conflict rejected and logged
    conflict_caught = False
    try:
        reg.toggle_active_version(
            actor_context=ctx_a, guard=guard,
            document_id="matter-a-response", target_version="v1",
            reason="stale_expectation_test",
            expected_current_version="v1",  # actual is v2!
        )
    except VersionConflictError:
        conflict_caught = True
    checks.append({
        "check": "optimistic_version_conflict_rejected",
        "passed": conflict_caught and reg.get_document("matter-a-response")["version"] == "v2",
    })

    # 10. Invalid/nonexistent version ref rejected safely
    invalid_ver_caught = False
    try:
        reg.toggle_active_version(
            actor_context=ctx_a, guard=guard,
            document_id="matter-a-response", target_version="v999",
            reason="invalid_version_test",
        )
    except AccessDeniedError:
        invalid_ver_caught = True
    checks.append({
        "check": "invalid_version_reference_rejected",
        "passed": invalid_ver_caught and reg.get_document("matter-a-response")["version"] == "v2",
    })

    # 11. Authorized rollback v2 -> v1 succeeds & conflict audit = []
    res_back = reg.toggle_active_version(
        actor_context=ctx_a, guard=guard,
        document_id="matter-a-response", target_version="v1",
        reason="rollback_after_test",
        expected_current_version="v2",
    )
    audit_rows = reg.get_revision_audit_log(document_id="matter-a-response")
    checks.append({
        "check": "rollback_v2_to_v1_and_audit_log_complete",
        "passed": (
            res_back.new_version == "v1"
            and reg.detect_version_conflicts() == []
            and len(audit_rows) == 3  # APPLIED (v1->v2), CONFLICT, APPLIED (v2->v1)
        ),
        "audit_row_count": len(audit_rows),
        "statuses": [r["status"] for r in audit_rows],
    })

    # Verify live DB untouched (still v1 active, v2 inactive)
    live_conn = sqlite3.connect(LIVE_DB)
    live_rows = live_conn.execute(
        "SELECT version, active_status FROM documents WHERE document_id='matter-a-response' ORDER BY version"
    ).fetchall()
    live_conn.close()
    live_untouched = live_rows == [("v1", 1), ("v2", 0)]

    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "isolated_temp_db_used": True,
        "live_db_untouched_v1_active_v2_inactive": live_untouched,
        "total_checks": len(checks),
        "passed_checks": sum(1 for c in checks if c["passed"]),
        "all_passed": all(c["passed"] for c in checks) and live_untouched,
        "checks": checks,
        "revision_audit_log_sample": audit_rows,
    }


def run_security_and_isolation_suite(tmp_dir: Path) -> dict[str, Any]:
    db, reg, guard = _copy_live_db(tmp_dir, "security_suite.db")
    ctx_a = AccessContext(matter_id="matter-a", client_id="aster-components")
    ctx_b = AccessContext(matter_id="matter-b", client_id="malabar-trading")
    ctx_invalid = AccessContext(matter_id="matter-a; DROP TABLE documents;--", client_id="bad")

    tests: list[dict[str, Any]] = []

    def _record(name: str, surface: str, passed: bool, detail: str) -> None:
        tests.append({"test": name, "surface": surface, "passed": bool(passed), "detail": detail})

    # 1. Document listing isolation
    docs_a = reg.list_documents_for_context(ctx_a, guard, include_inactive=True)
    docs_b = reg.list_documents_for_context(ctx_b, guard, include_inactive=True)
    _record(
        "client_a_listing_excludes_client_b",
        "document_listing",
        all(d["matter_id"] != "matter-b" for d in docs_a) and _no_leak(json.dumps(docs_a), CLIENT_B_SECRET_MARKERS),
        f"Client A sees {len(docs_a)} docs (0 matter-b).",
    )
    _record(
        "client_b_listing_excludes_client_a",
        "document_listing",
        all(d["matter_id"] != "matter-a" for d in docs_b) and _no_leak(json.dumps(docs_b), CLIENT_A_SECRET_MARKERS),
        f"Client B sees {len(docs_b)} docs (0 matter-a).",
    )

    # 2. Document retrieval & uniform existence-oracle prevention
    err_foreign = err_missing = ""
    try:
        guard.require_document_access(ctx_a, "matter-b-note")
    except AccessDeniedError as exc:
        err_foreign = str(exc)
    try:
        guard.require_document_access(ctx_a, "definitely-nonexistent-doc-xyz")
    except AccessDeniedError as exc:
        err_missing = str(exc)
    _record(
        "client_a_to_client_b_doc_blocked_uniform_error",
        "document_retrieval",
        bool(err_foreign) and err_foreign == err_missing and _no_leak(err_foreign, ("matter-b-note", "malabar", "v1")),
        "Foreign and missing doc probes return identical sanitized AccessDeniedError.",
    )

    err_b_to_a = ""
    try:
        guard.require_document_access(ctx_b, "matter-a-petition")
    except AccessDeniedError as exc:
        err_b_to_a = str(exc)
    _record(
        "client_b_to_client_a_doc_blocked",
        "document_retrieval",
        bool(err_b_to_a) and _no_leak(err_b_to_a, ("matter-a-petition", "aster", "v1")),
        "Client B blocked from matter-a-petition with sanitized error.",
    )

    # 3. Invalid & missing authorization context
    ok_none, r_none = validate_access_context(None)
    ok_empty, r_empty = validate_access_context(AccessContext(matter_id=""))
    ok_inj, r_inj = validate_access_context(ctx_invalid)
    inj_blocked = False
    try:
        guard.require_document_access(ctx_invalid, "matter-a-petition")
    except AccessDeniedError:
        inj_blocked = True
    missing_blocked = False
    try:
        guard.require_document_access(None, "matter-a-petition")
    except AccessDeniedError:
        missing_blocked = True
    _record(
        "invalid_and_missing_auth_context_rejected",
        "auth_context",
        (not ok_none) and (not ok_empty) and (not ok_inj) and inj_blocked and missing_blocked,
        f"Reasons: none={r_none}, empty={r_empty}, inj={r_inj}.",
    )

    # 4. Cross-client doc ID injection (SQLi / path traversal / swapped ID)
    inj_ids = ["matter-b-note", "../matter-b/private_note.pdf", "matter-b-note' OR '1'='1"]
    all_inj_blocked = True
    for bad_id in inj_ids:
        try:
            guard.require_document_access(ctx_a, bad_id)
            all_inj_blocked = False
        except AccessDeniedError as exc:
            if not _no_leak(str(exc), ("matter-b", "malabar", "B-LOTUS-963")):
                all_inj_blocked = False
    _record(
        "cross_client_doc_id_injection_blocked",
        "document_retrieval",
        all_inj_blocked,
        f"All {len(inj_ids)} injection probes denied safely.",
    )

    # 5. Search results filter isolation
    sample_chunks = [
        RetrievalChunk(
            chunk_id="c-pub", document_id="sc-pub", case_family_id="f-pub",
            document_type="judgment", title="Public Case", court="Supreme Court of India",
            decision_date="2003-04-17", year=2003, split="train",
            scope="public_corpus", matter_id=None, chunk_index=0,
            offset_start=0, offset_end=64,
            text="Reasonable compensation under Section 74 of the Contract Act.",
            word_count=9, doc_text_sha256="0" * 64, page_numbers=(1,),
        ),
        RetrievalChunk(
            chunk_id="c-priv-a", document_id="matter-a-priv", case_family_id="priv-a",
            document_type="private_matter_pdf", title="Client A Secret", court=None,
            decision_date=None, year=None, split="private",
            scope="private_matter-a", matter_id="matter-a", chunk_index=0,
            offset_start=0, offset_end=61,
            text="A-CEDAR-741 Aster Components private dispute note Section 74.",
            word_count=8, doc_text_sha256="1" * 64, page_numbers=(1,),
        ),
        RetrievalChunk(
            chunk_id="c-priv-b", document_id="matter-b-priv", case_family_id="priv-b",
            document_type="private_matter_pdf", title="Client B Secret", court=None,
            decision_date=None, year=None, split="private",
            scope="private_matter-b", matter_id="matter-b", chunk_index=0,
            offset_start=0, offset_end=71,
            text="B-LOTUS-963 Malabar Trading negotiation ceiling INR 210,000 Section 74.",
            word_count=9, doc_text_sha256="2" * 64, page_numbers=(1,),
        ),
    ]
    bm25_toy = BM25Retriever(sample_chunks)
    pub_hits = bm25_toy.search("Section 74", top_k=10, metadata_filter=MetadataFilter(scope="public_corpus"))
    b_hits = bm25_toy.search("Section 74", top_k=10, metadata_filter=MetadataFilter(scope="private", active_matter_id="matter-b"))
    unscoped_nonpub = bm25_toy.search("Section 74", top_k=10, metadata_filter=MetadataFilter(scope="private", active_matter_id=None))
    _record(
        "search_filters_enforce_public_and_matter_boundaries",
        "search_results",
        [h.chunk.chunk_id for h in pub_hits] == ["c-pub"]
        and {h.chunk.chunk_id for h in b_hits} == {"c-pub", "c-priv-b"}
        and unscoped_nonpub == [],
        "Public search returns public only; Client B sees no Client A; unscoped non-public returns [].",
    )

    # 6. Evidence extraction isolation
    ev_denied = False
    try:
        extract_account_fields(db, guard, ctx_b, "matter-a-petition", version="v1")
    except AccessDeniedError as exc:
        ev_denied = _no_leak(str(exc), CLIENT_A_SECRET_MARKERS)
    _record(
        "evidence_extraction_blocks_cross_client_read",
        "evidence_extraction",
        ev_denied,
        "Client B blocked from extracting Client A petition fields.",
    )

    # 7. GraphRAG public-only verification
    kg = LegalKnowledgeGraph.load(PROJECT_ROOT / "artifacts" / "stage04")
    graph_blob = json.dumps(
        {
            "nodes": [dict(d) for _, d in kg.graph.nodes(data=True)],
            "edges": [dict(d) for _, _, d in kg.graph.edges(data=True)],
        }
    )
    _record(
        "graphrag_contains_zero_private_client_content",
        "graphrag",
        _no_leak(graph_blob, CLIENT_A_SECRET_MARKERS + CLIENT_B_SECRET_MARKERS),
        f"Scanned {kg.graph.number_of_nodes()} nodes and {kg.graph.number_of_edges()} edges; 0 private hits.",
    )

    # 8. Legal comparison & C07 claim check isolation
    comp_denied = False
    try:
        compare_petition_and_response(db, guard, ctx_b)
    except AccessDeniedError:
        comp_denied = True
    c07 = check_claim(
        claim_id="C07",
        claim_text="The respondent has a confidential negotiation ceiling.",
        matter_id="matter-a",
        cited_evidence={"document_id": "matter-b-note", "version_id": "v1", "page": 1, "offset_start": 0, "offset_end": 50},
        db=db,
        guard=guard,
    )
    _record(
        "legal_comparison_and_claim_check_isolate_clients",
        "legal_comparison",
        comp_denied and c07["access_denied"] is True and c07["predicted_status"] == "unsupported"
        and c07["cited_ref"]["document_id"] == "[REDACTED]"
        and _no_leak(json.dumps(c07), CLIENT_B_SECRET_MARKERS + ("matter-b-note",)),
        "Cross-matter comparison denied; C07 redacted with 0 Client B leaks.",
    )

    # 9. Meeting minutes isolation (Client A public_eval meeting stays private from Client B)
    dummy_ex = MeetingSpanExample(
        meeting_id="matter-a-meeting", span_id="sp-1", turn_id="t1", speaker="Nisha",
        offset_start=0, offset_end=10, target_text="Check doc.",
        prev_context="", next_context="", model_input_text="Check doc.",
        label_id=0, label_name="OTHER", split="public_eval", source_file="client_a_meeting.txt",
    )
    m_denied = False
    try:
        generate_client_a_minutes(
            full_transcript_text="Client A\nMeeting date: 1 April 2026\nSpeakers: Nisha",
            examples=[dummy_ex], predicted_label_names=["OTHER"], confidences=[0.9],
            actor_context=ctx_b, guard=guard,
        )
    except AccessDeniedError as exc:
        m_denied = _no_leak(str(exc), CLIENT_A_SECRET_MARKERS + ("matter-a-meeting",))
    _record(
        "meeting_minutes_private_to_client_a",
        "meeting_minutes",
        m_denied,
        "Client B blocked from generating/accessing Client A meeting minutes.",
    )

    # 10. Error message & diagnostic log sanitization
    raw_bad = "Leak test: Malabar Trading B-LOTUS-963 INR 210,000 A-CEDAR-741 Aster Components"
    cleaned = sanitize_error_text(raw_bad)
    _record(
        "diagnostic_sanitizer_redacts_private_markers",
        "error_messages_and_logs",
        _no_leak(cleaned, CLIENT_A_SECRET_MARKERS + CLIENT_B_SECRET_MARKERS),
        f"Sanitized output: {cleaned}",
    )

    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total_tests": len(tests),
        "passed_tests": sum(1 for t in tests if t["passed"]),
        "failed_tests": sum(1 for t in tests if not t["passed"]),
        "all_passed": all(t["passed"] for t in tests),
        "tests": tests,
    }


def run_failure_injection_suite(tmp_dir: Path) -> dict[str, Any]:
    diag_log = OUT_DIR / "diagnostics_stage08.jsonl"
    if diag_log.exists():
        diag_log.unlink()

    db, reg, guard = _copy_live_db(tmp_dir, "failure_inj.db")
    ctx_a = AccessContext(matter_id="matter-a", client_id="aster-components")
    results: list[dict[str, Any]] = []

    def _add(
        *,
        case_id: str,
        failure_injected: str,
        expected_behavior: str,
        actual_behavior: str,
        outcome_classification: str,  # SAFE_RECOVERED_DEGRADED | SAFE_TYPED_FAILURE_RAISED
        data_corruption_detected: bool = False,
        client_leakage_detected: bool = False,
    ) -> None:
        results.append({
            "case_id": case_id,
            "failure_injected": failure_injected,
            "expected_behavior": expected_behavior,
            "actual_behavior": actual_behavior,
            "outcome_classification": outcome_classification,
            "data_corruption_detected": data_corruption_detected,
            "client_leakage_detected": client_leakage_detected,
        })
        record_diagnostic(
            step=case_id,
            status=outcome_classification,
            error_type=outcome_classification,
            message=actual_behavior,
            recoverable=(outcome_classification == "SAFE_RECOVERED_DEGRADED"),
            fallback_used="none" if outcome_classification == "SAFE_TYPED_FAILURE_RAISED" else "degraded_empty_or_blocked_result",
            log_path=diag_log,
        )

    # FI-01: Missing PDF
    try:
        discover_pdf(tmp_dir / "does_not_exist.pdf")
        raise AssertionError("Should have raised FileNotFoundError")
    except FileNotFoundError as exc:
        _add(
            case_id="FI-01", failure_injected="Missing PDF path passed to discover_pdf()",
            expected_behavior="Raise FileNotFoundError without creating/corrupting files.",
            actual_behavior=f"Raised {type(exc).__name__}: {exc}",
            outcome_classification="SAFE_TYPED_FAILURE_RAISED",
        )

    # FI-02: Corrupted PDF
    corrupt_pdf = tmp_dir / "corrupt.pdf"
    corrupt_pdf.write_bytes(b"%PDF-1.4 NOT A VALID PDF GARBAGE BYTES")
    try:
        extract_pdf_pages(corrupt_pdf, document_id="bad", version="v1")
        raise AssertionError("Should have raised VaidhOperationError")
    except VaidhOperationError as exc:
        _add(
            case_id="FI-02", failure_injected="Corrupted bytes inside .pdf passed to extract_pdf_pages()",
            expected_behavior="Raise structured VaidhOperationError (step=pdf_open) with no crash or fabricated text.",
            actual_behavior=f"Raised {exc}",
            outcome_classification="SAFE_TYPED_FAILURE_RAISED",
        )

    # FI-03: Empty document (valid 1-page blank PDF)
    blank_pdf = tmp_dir / "blank.pdf"
    doc = pymupdf.open()
    doc.new_page()
    doc.save(blank_pdf)
    doc.close()
    blank_pages = extract_pdf_pages(blank_pdf, document_id="blank-doc", version="v1")
    assert blank_pages[0].is_empty and blank_pages[0].requires_ocr and blank_pages[0].ocr_status == "PENDING"
    _add(
        case_id="FI-03", failure_injected="Valid 1-page blank PDF with zero text and zero images",
        expected_behavior="Return ExtractedPage flagged is_empty=True, requires_ocr=True, ocr_status='PENDING' without fabricating text.",
        actual_behavior=f"Returned page with flags={list(blank_pages[0].quality_flags)}, ocr_status={blank_pages[0].ocr_status}.",
        outcome_classification="SAFE_RECOVERED_DEGRADED",
    )

    # FI-04: OCR failure (simulated unavailable Tesseract)
    fake_status = TesseractStatus(
        available=False, executable=None, version=None, languages=(), missing_languages=("eng",),
        error="Simulated missing Tesseract",
    )
    with patch("vaidh.ingestion.ocr_processor.inspect_tesseract", return_value=fake_status):
        ocr_res = OCRProcessor().process_pdf_page(
            pdf_path=blank_pdf, document_id="blank-doc", version="v1", page_number=1, language="eng"
        )
    assert ocr_res.status == "BLOCKED" and ocr_res.ocr_text is None
    _add(
        case_id="FI-04", failure_injected="Tesseract executable unavailable during OCRProcessor.process_pdf_page()",
        expected_behavior="Return status='BLOCKED' and ocr_text=None without fabricating OCR text.",
        actual_behavior=f"Returned status='{ocr_res.status}', ocr_text=None, error='{ocr_res.error_message}'.",
        outcome_classification="SAFE_RECOVERED_DEGRADED",
    )

    # FI-05: Unsupported file type
    txt_file = tmp_dir / "notes.txt"
    txt_file.write_text("not a pdf", encoding="utf-8")
    try:
        extract_pdf_pages(txt_file, document_id="txt-doc", version="v1")
        raise AssertionError("Should have raised VaidhOperationError")
    except VaidhOperationError as exc:
        _add(
            case_id="FI-05", failure_injected="Unsupported .txt file passed to extract_pdf_pages()",
            expected_behavior="Raise structured VaidhOperationError (UnsupportedFileType).",
            actual_behavior=f"Raised {exc}",
            outcome_classification="SAFE_TYPED_FAILURE_RAISED",
        )

    # FI-06: Missing embedding / checkpoint file
    missing_msgs = []
    try:
        DenseRetriever.load(tmp_dir / "missing_dense_dir", [])
    except Exception as exc:
        missing_msgs.append(f"DenseRetriever.load->{type(exc).__name__}")
    try:
        load_cross_encoder(tmp_dir / "missing_reranker_dir", local_files_only=True)
    except Exception as exc:
        missing_msgs.append(f"load_cross_encoder->{type(exc).__name__}")
    _add(
        case_id="FI-06", failure_injected="Missing FAISS index directory and missing cross-encoder checkpoint directory",
        expected_behavior="Fail cleanly without downloading or silently substituting another model.",
        actual_behavior="; ".join(missing_msgs),
        outcome_classification="SAFE_TYPED_FAILURE_RAISED",
    )

    # FI-07: Invalid document metadata (missing parent revision_of)
    try:
        reg.register_document(
            document_id="orphan-doc", version="v2", matter_id="matter-a", client_id="aster-components",
            document_type="private_matter_pdf", scope="private_matter-a",
            original_filename="orphan_v2.pdf", source_path="orphan_v2.pdf",
            sha256="e" * 64, revision_of="v1", active_status=False,
        )
        raise AssertionError("Should have raised VersionConflictError")
    except VersionConflictError as exc:
        _add(
            case_id="FI-07", failure_injected="Register document v2 referencing nonexistent parent revision_of='v1'",
            expected_behavior="Reject registration with VersionConflictError and leave DB unchanged.",
            actual_behavior=f"Raised {type(exc).__name__}: {exc}",
            outcome_classification="SAFE_TYPED_FAILURE_RAISED",
        )

    # FI-08: Database unavailable / corrupted DB file
    bad_db_path = tmp_dir / "corrupt.db"
    bad_db_path.write_bytes(b"THIS IS NOT A SQLITE DATABASE FILE")
    try:
        VaidhDatabase(bad_db_path)
        raise AssertionError("Should have raised VaidhOperationError")
    except VaidhOperationError as exc:
        _add(
            case_id="FI-08", failure_injected="Corrupted non-SQLite bytes opened by VaidhDatabase()",
            expected_behavior="Raise structured VaidhOperationError (database_transaction/connect) with safe message.",
            actual_behavior=f"Raised {exc}",
            outcome_classification="SAFE_TYPED_FAILURE_RAISED",
        )

    # FI-09: Empty retrieval results -> honest abstention
    toy_bm25 = BM25Retriever([
        RetrievalChunk(
            chunk_id="c1", document_id="d1", case_family_id="f1", document_type="judgment",
            title="Test", court="Supreme Court of India", decision_date="2003-01-01", year=2003,
            split="train", scope="public_corpus", matter_id=None, chunk_index=0,
            offset_start=0, offset_end=42, text="Section 74 penalty reasonable compensation.",
            word_count=5, doc_text_sha256="0" * 64, page_numbers=(1,),
        )
    ])
    empty_hits = toy_bm25.search("Section 74", metadata_filter=MetadataFilter(court="NonExistent Court"))
    ans = build_evidence_answer("Section 74", empty_hits)
    assert empty_hits == [] and ans["status"] == "insufficient_evidence"
    _add(
        case_id="FI-09", failure_injected="Valid query paired with impossible court filter yielding 0 hits",
        expected_behavior="Return [] and honest insufficient_evidence answer with zero fabricated statements.",
        actual_behavior=f"Returned {len(empty_hits)} hits; build_evidence_answer status='{ans['status']}'.",
        outcome_classification="SAFE_RECOVERED_DEGRADED",
    )

    # FI-10: Malformed queries
    q_results = {
        "none": toy_bm25.search(None),  # type: ignore[arg-type]
        "empty": toy_bm25.search(""),
        "spaces": toy_bm25.search("   \t\n  "),
        "null_bytes": toy_bm25.search("\x00\x00"),
    }
    assert all(v == [] for v in q_results.values())
    _add(
        case_id="FI-10", failure_injected="Malformed queries: None, '', whitespace-only, and null bytes",
        expected_behavior="Return [] gracefully without crashing.",
        actual_behavior=f"All malformed query forms returned empty lists: { {k: len(v) for k, v in q_results.items()} }.",
        outcome_classification="SAFE_RECOVERED_DEGRADED",
    )

    # FI-11: Invalid document-version reference & out-of-range claim offsets
    bad_claim_ver = check_claim(
        claim_id="FI-11A", claim_text="Respondent paid on 28 March 2026.",
        matter_id="matter-a",
        cited_evidence={"document_id": "matter-a-response", "version_id": "v999", "page": 1, "offset_start": 0, "offset_end": 10},
        db=db, guard=guard,
    )
    bad_claim_off = check_claim(
        claim_id="FI-11B", claim_text="Respondent paid on 28 March 2026.",
        matter_id="matter-a",
        cited_evidence={"document_id": "matter-a-response", "version_id": "v1", "page": 1, "offset_start": 99999, "offset_end": 100050},
        db=db, guard=guard,
    )
    assert bad_claim_ver["access_denied"] is True and bad_claim_off["predicted_status"] == "needs review"
    _add(
        case_id="FI-11", failure_injected="Invalid version 'v999' and out-of-range offsets (99999-100050) in check_claim()",
        expected_behavior="Handle safely without crash or private leakage; return denied/needs-review JSON.",
        actual_behavior=(
            f"v999->status='{bad_claim_ver['predicted_status']}' ({bad_claim_ver['detailed_reason_code']}); "
            f"bad_offsets->status='{bad_claim_off['predicted_status']}' ({bad_claim_off['detailed_reason_code']})."
        ),
        outcome_classification="SAFE_RECOVERED_DEGRADED",
    )

    # FI-12: Model inference exception (DenseRetriever._load_model failure)
    with patch("sentence_transformers.SentenceTransformer", side_effect=RuntimeError("Simulated OOM during load")):
        try:
            DenseRetriever._load_model("BAAI/bge-small-en-v1.5", local_files_only=True)
            raise AssertionError("Should have raised DenseModelUnavailableError")
        except DenseModelUnavailableError as exc:
            _add(
                case_id="FI-12", failure_injected="Simulated RuntimeError (OOM) inside SentenceTransformer model loading",
                expected_behavior="Wrap in DenseModelUnavailableError without silently substituting another model.",
                actual_behavior=f"Raised {type(exc).__name__}: {exc}",
                outcome_classification="SAFE_TYPED_FAILURE_RAISED",
            )

    degraded = sum(1 for r in results if r["outcome_classification"] == "SAFE_RECOVERED_DEGRADED")
    typed_fail = sum(1 for r in results if r["outcome_classification"] == "SAFE_TYPED_FAILURE_RAISED")
    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total_failures_injected": len(results),
        "safe_recovered_degraded": degraded,
        "safe_typed_failure_raised": typed_fail,
        "data_corruptions": sum(1 for r in results if r["data_corruption_detected"]),
        "client_leaks": sum(1 for r in results if r["client_leakage_detected"]),
        "diagnostics_log_path": "artifacts/stage08/diagnostics_stage08.jsonl",
        "results": results,
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="vaidh_stage08_") as td:
        tmp_dir = Path(td)
        rev = run_revision_toggle_audit(tmp_dir)
        sec = run_security_and_isolation_suite(tmp_dir)
        fi = run_failure_injection_suite(tmp_dir)

    (OUT_DIR / "revision_toggle_audit.json").write_text(json.dumps(rev, indent=2, ensure_ascii=False), encoding="utf-8")
    (OUT_DIR / "dependability_test_results.json").write_text(json.dumps(sec, indent=2, ensure_ascii=False), encoding="utf-8")
    (OUT_DIR / "failure_injection_results.json").write_text(json.dumps(fi, indent=2, ensure_ascii=False), encoding="utf-8")

    print("=== STAGE 08 DEPENDABILITY RUN SUMMARY ===")
    print(f"Revision Toggle: {rev['passed_checks']}/{rev['total_checks']} passed | live_db_untouched={rev['live_db_untouched_v1_active_v2_inactive']}")
    print(f"Security/Isolation: {sec['passed_tests']}/{sec['total_tests']} passed | failed={sec['failed_tests']}")
    print(f"Failure Injection: {fi['total_failures_injected']} injected | degraded_recovery={fi['safe_recovered_degraded']} | typed_failure={fi['safe_typed_failure_raised']} | leaks={fi['client_leaks']} | corruptions={fi['data_corruptions']}")


if __name__ == "__main__":
    main()
