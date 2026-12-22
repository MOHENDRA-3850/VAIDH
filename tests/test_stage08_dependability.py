"""Stage 08 automated tests: revision toggling, isolation, failure injection, safe errors, provenance, benchmarks."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from unittest.mock import patch

import pymupdf
import pytest

from vaidh.graphrag.knowledge_graph import LegalKnowledgeGraph
from vaidh.ingestion.document_registry import DocumentRegistry, VersionConflictError
from vaidh.ingestion.ocr_config import TesseractStatus
from vaidh.ingestion.ocr_processor import OCRProcessor
from vaidh.ingestion.pdf_processor import discover_pdf, extract_pdf_pages
from vaidh.legal_review.account_comparator import compare_petition_and_response
from vaidh.legal_review.claim_checker import check_claim
from vaidh.legal_review.evidence_extractor import extract_account_fields
from vaidh.meeting_analysis.minutes_generator import generate_client_a_minutes
from vaidh.meeting_analysis.preprocessing import MeetingSpanExample
from vaidh.retrieval.bm25_retriever import BM25Retriever
from vaidh.retrieval.dense_retriever import DenseModelUnavailableError, DenseRetriever
from vaidh.retrieval.evidence_answer import build_evidence_answer
from vaidh.retrieval.filters import MetadataFilter
from vaidh.retrieval.retrieval_chunker import RetrievalChunk
from vaidh.security.access_control import (
    AccessContext,
    AccessDeniedError,
    AccessGuard,
    validate_access_context,
)
from vaidh.storage.database import VaidhDatabase
from vaidh.utils.errors import VaidhOperationError, record_diagnostic, sanitize_error_text

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LIVE_DB = PROJECT_ROOT / "artifacts" / "vaidh.db"


def _copy_live_db(tmp_path: Path, name: str = "test_stage08.db") -> tuple[VaidhDatabase, DocumentRegistry, AccessGuard]:
    dst = tmp_path / name
    shutil.copy2(LIVE_DB, dst)
    db = VaidhDatabase(dst)
    return db, DocumentRegistry(db), AccessGuard(db)


def test_revision_toggle_client_scoped_and_audited(tmp_path: Path) -> None:
    db, reg, guard = _copy_live_db(tmp_path)
    ctx_a = AccessContext(matter_id="matter-a", client_id="aster-components")
    ctx_b = AccessContext(matter_id="matter-b", client_id="malabar-trading")

    # Initial state: v1 active, v2 inactive
    assert reg.get_document("matter-a-response")["version"] == "v1"
    assert [d["version"] for d in reg.list_documents_for_context(ctx_a, guard) if d["document_id"] == "matter-a-response"] == ["v1"]

    b_before = [(d["document_id"], d["version"], d["active_status"]) for d in reg.list_documents_for_context(ctx_b, guard, include_inactive=True)]

    # Unauthorized toggle by Client B fails without side effects
    with pytest.raises(AccessDeniedError) as exc_info:
        reg.toggle_active_version(
            actor_context=ctx_b, guard=guard,
            document_id="matter-a-response", target_version="v2", reason="unauth",
        )
    assert "matter-a-response" not in str(exc_info.value)
    assert "v2" not in str(exc_info.value)
    assert reg.get_document("matter-a-response")["version"] == "v1"

    # Authorized toggle v1 -> v2 preserves historical v1 and updates active comparison
    res = reg.toggle_active_version(
        actor_context=ctx_a, guard=guard,
        document_id="matter-a-response", target_version="v2",
        reason="activate_corrected_reply", expected_current_version="v1",
    )
    assert res.previous_version == "v1"
    assert res.new_version == "v2"
    assert res.historical_versions_preserved == 2

    comp_v2 = compare_petition_and_response(db, guard, ctx_a, response_version="v2")
    date_cmp = next(c for c in comp_v2["comparisons"] if c["field"] == "payment_date")
    assert date_cmp["petition"]["status"] == "missing"
    assert date_cmp["response"]["value"] == "2026-03-30"

    # Historical v1 provenance remains intact (active_status=0, 2026-03-28)
    v1_fields = extract_account_fields(db, guard, ctx_a, "matter-a-response", version="v1")
    assert v1_fields["active_status"] == 0
    assert v1_fields["fields"]["payment_date"]["value"] == "2026-03-28"
    assert v1_fields["fields"]["payment_date"]["evidence"]["passage_sha256"]

    # Default listing now hides inactive v1
    assert [d["version"] for d in reg.list_documents_for_context(ctx_a, guard) if d["document_id"] == "matter-a-response"] == ["v2"]

    # Client B completely unaffected
    b_after = [(d["document_id"], d["version"], d["active_status"]) for d in reg.list_documents_for_context(ctx_b, guard, include_inactive=True)]
    assert b_before == b_after

    # Optimistic conflict rejected AND persisted in revision_audit_log
    with pytest.raises(VersionConflictError):
        reg.toggle_active_version(
            actor_context=ctx_a, guard=guard,
            document_id="matter-a-response", target_version="v1",
            reason="stale_expected", expected_current_version="v1",
        )

    # Invalid version rejected cleanly
    with pytest.raises(AccessDeniedError):
        reg.toggle_active_version(
            actor_context=ctx_a, guard=guard,
            document_id="matter-a-response", target_version="v999", reason="invalid",
        )

    # Rollback v2 -> v1 leaves zero conflicts and 3 audit rows (APPLIED, CONFLICT, APPLIED)
    reg.toggle_active_version(
        actor_context=ctx_a, guard=guard,
        document_id="matter-a-response", target_version="v1",
        reason="rollback", expected_current_version="v2",
    )
    audit = reg.get_revision_audit_log(document_id="matter-a-response")
    assert reg.detect_version_conflicts() == []
    assert [r["status"] for r in audit] == ["APPLIED", "CONFLICT", "APPLIED"]


def test_uniform_denial_and_invalid_auth_contexts(tmp_path: Path) -> None:
    _, _, guard = _copy_live_db(tmp_path)
    ctx_a = AccessContext(matter_id="matter-a", client_id="aster-components")

    with pytest.raises(AccessDeniedError) as foreign_exc:
        guard.require_document_access(ctx_a, "matter-b-note")
    with pytest.raises(AccessDeniedError) as missing_exc:
        guard.require_document_access(ctx_a, "nonexistent-doc-999")
    assert str(foreign_exc.value) == str(missing_exc.value)
    assert "matter-b-note" not in str(foreign_exc.value)

    assert validate_access_context(None)[0] is False
    assert validate_access_context(AccessContext(matter_id="  "))[0] is False
    assert validate_access_context(AccessContext(matter_id="matter-a; DROP TABLE documents;"))[0] is False

    with pytest.raises(AccessDeniedError):
        guard.require_document_access(None, "matter-a-petition")
    with pytest.raises(AccessDeniedError):
        guard.require_document_access(AccessContext(matter_id="bad id!"), "matter-a-petition")


def test_cross_client_isolation_search_graph_claims_minutes(tmp_path: Path) -> None:
    db, _, guard = _copy_live_db(tmp_path)
    ctx_b = AccessContext(matter_id="matter-b", client_id="malabar-trading")

    # Search filter blocks unscoped non-public reads & isolates matters
    chunks = [
        RetrievalChunk(
            chunk_id="p1", document_id="sc-1", case_family_id="f1", document_type="judgment",
            title="Pub", court="Supreme Court of India", decision_date="2003-01-01", year=2003,
            split="train", scope="public_corpus", matter_id=None, chunk_index=0,
            offset_start=0, offset_end=10, text="Section 74", word_count=2, doc_text_sha256="a" * 64, page_numbers=(1,),
        ),
        RetrievalChunk(
            chunk_id="a1", document_id="ma-1", case_family_id="fa", document_type="private_matter_pdf",
            title="PrivA", court=None, decision_date=None, year=None, split="private",
            scope="private_matter-a", matter_id="matter-a", chunk_index=0,
            offset_start=0, offset_end=22, text="A-CEDAR-741 Section 74", word_count=3, doc_text_sha256="b" * 64, page_numbers=(1,),
        ),
    ]
    bm25 = BM25Retriever(chunks)
    assert [h.chunk.chunk_id for h in bm25.search("Section 74", metadata_filter=MetadataFilter(scope="public_corpus"))] == ["p1"]
    assert bm25.search("Section 74", metadata_filter=MetadataFilter(scope="private", active_matter_id=None)) == []

    # GraphRAG contains zero private client strings
    kg = LegalKnowledgeGraph.load(PROJECT_ROOT / "artifacts" / "stage04")
    blob = json.dumps([dict(d) for _, d in kg.graph.nodes(data=True)] + [dict(d) for _, _, d in kg.graph.edges(data=True)]).lower()
    for secret in ("a-cedar-741", "b-lotus-963", "malabar trading", "coastal devices", "210,000"):
        assert secret not in blob

    # C07 cross-matter claim redacted
    c07 = check_claim(
        claim_id="C07", claim_text="Ceiling INR 210,000", matter_id="matter-a",
        cited_evidence={"document_id": "matter-b-note", "version_id": "v1", "page": 1, "offset_start": 0, "offset_end": 40},
        db=db, guard=guard,
    )
    assert c07["access_denied"] is True
    assert c07["cited_ref"]["document_id"] == "[REDACTED]"
    assert "malabar" not in json.dumps(c07).lower()

    # Meeting minutes private to Client A
    ex = MeetingSpanExample(
        meeting_id="matter-a-meeting", span_id="s1", turn_id="t1", speaker="Nisha",
        offset_start=0, offset_end=5, target_text="Hello", prev_context="", next_context="",
        model_input_text="Hello", label_id=0, label_name="OTHER", split="public_eval", source_file="client_a_meeting.txt",
    )
    with pytest.raises(AccessDeniedError):
        generate_client_a_minutes(
            full_transcript_text="Title\nMeeting date: 1 April 2026\nSpeakers: Nisha",
            examples=[ex], predicted_label_names=["OTHER"], confidences=[0.9],
            actor_context=ctx_b, guard=guard,
        )


def test_failure_injection_and_safe_errors(tmp_path: Path) -> None:
    db, _, guard = _copy_live_db(tmp_path)

    # Missing PDF
    with pytest.raises(FileNotFoundError):
        discover_pdf(tmp_path / "missing.pdf")

    # Corrupted PDF
    bad_pdf = tmp_path / "corrupt.pdf"
    bad_pdf.write_bytes(b"NOT_A_PDF")
    with pytest.raises(VaidhOperationError) as pe:
        extract_pdf_pages(bad_pdf, document_id="c", version="v1")
    assert pe.value.step == "pdf_open"

    # Unsupported file type
    txt = tmp_path / "x.txt"
    txt.write_text("hi", encoding="utf-8")
    with pytest.raises(VaidhOperationError) as ue:
        extract_pdf_pages(txt, document_id="x", version="v1")
    assert ue.value.error_type == "UnsupportedFileType"

    # Empty PDF safely flagged without fabricating text
    blank = tmp_path / "blank.pdf"
    d = pymupdf.open()
    d.new_page()
    d.save(blank)
    d.close()
    bp = extract_pdf_pages(blank, document_id="b", version="v1")
    assert bp[0].is_empty is True and bp[0].requires_ocr is True

    # OCR unavailable returns BLOCKED with ocr_text=None
    fake = TesseractStatus(available=False, executable=None, version=None, languages=(), missing_languages=("eng",), error="missing")
    with patch("vaidh.ingestion.ocr_processor.inspect_tesseract", return_value=fake):
        ocr_r = OCRProcessor().process_pdf_page(pdf_path=blank, document_id="b", version="v1", page_number=1, language="eng")
    assert ocr_r.status == "BLOCKED" and ocr_r.ocr_text is None

    # Corrupted SQLite DB raises structured VaidhOperationError
    bad_db = tmp_path / "bad.db"
    bad_db.write_bytes(b"CORRUPT")
    with pytest.raises(VaidhOperationError):
        VaidhDatabase(bad_db)

    # Simulated model load exception wrapped cleanly
    with patch("sentence_transformers.SentenceTransformer", side_effect=RuntimeError("boom")):
        with pytest.raises(DenseModelUnavailableError):
            DenseRetriever._load_model("BAAI/bge-small-en-v1.5", local_files_only=True)

    # Malformed queries & empty retrieval abstention
    bm25 = BM25Retriever([
        RetrievalChunk(
            chunk_id="c1", document_id="d1", case_family_id="f1", document_type="judgment",
            title="T", court="Supreme Court of India", decision_date="2003-01-01", year=2003,
            split="train", scope="public_corpus", matter_id=None, chunk_index=0,
            offset_start=0, offset_end=10, text="Section 74", word_count=2, doc_text_sha256="a" * 64, page_numbers=(1,),
        )
    ])
    assert bm25.search(None) == []  # type: ignore[arg-type]
    assert bm25.search("") == []
    assert bm25.search("\x00\x00") == []
    assert build_evidence_answer("Section 74", [])["status"] == "insufficient_evidence"

    # Invalid claim offsets safely return needs review
    res = check_claim(
        claim_id="BAD-OFF", claim_text="Paid", matter_id="matter-a",
        cited_evidence={"document_id": "matter-a-response", "version_id": "v1", "page": 1, "offset_start": 50000, "offset_end": 50020},
        db=db, guard=guard,
    )
    assert res["predicted_status"] == "needs review"
    assert res["detailed_reason_code"] == "invalid_evidence_offsets"

    # Diagnostic sanitizer & JSONL writer
    log_p = tmp_path / "diag.jsonl"
    evt = record_diagnostic(step="t", status="WARN", message="Malabar Trading B-LOTUS-963 INR 210,000", log_path=log_p)
    assert "malabar" not in evt["message"].lower()
    assert "b-lotus-963" not in evt["message"].lower()
    assert "malabar" not in sanitize_error_text("Malabar Trading A-CEDAR-741").lower()
    assert log_p.is_file() and json.loads(log_p.read_text(encoding="utf-8").strip())["step"] == "t"


def test_stage08_benchmark_and_report_artifacts_schema() -> None:
    bench_path = PROJECT_ROOT / "artifacts" / "stage08" / "performance_benchmarks.json"
    if not bench_path.is_file():
        pytest.skip("performance_benchmarks.json not generated yet")
    data = json.loads(bench_path.read_text(encoding="utf-8"))
    assert data["models_retrained"] is False
    assert data["protected_artifacts_modified"] is False
    assert data["overall_peak_rss_mib"] > 0
    for key in (
        "full_corpus_loading",
        "chunk_jsonl_loading",
        "bm25_search",
        "dense_search",
        "hybrid_rrf_search",
        "graphrag_q09_query",
        "reranker_inference_20pool",
        "legal_claim_verification_c01_c09",
        "meeting_role_inference",
    ):
        assert key in data["benchmarks"]
