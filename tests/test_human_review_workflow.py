"""Phase 4 validation tests for VAIDH Stage 05 Human Review Automation."""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
from pathlib import Path

import pytest

from app.review_app import (
    AI_REVIEW_CSV_PATH,
    PRIVATE_MARKERS,
    REPLACEMENT_CSV_PATH,
    WORKING_CSV_PATH,
    compute_review_progress,
    load_review_records,
    save_single_decision,
    validate_single_decision,
)
from configs.settings import ARTIFACTS_DIR
from scripts.validate_human_review import DEFAULT_ALL_PAIRS, DEFAULT_ORIG_CSV, validate_review_csv
from vaidh.reranker.leakage_guard import EXPLICIT_BLACKLIST_DOC_IDS, load_public_reference_ngrams
from vaidh.retrieval.corpus_loader import load_full_corpus

ORIG_SHEET_SHA256 = "70a5b58c1f3e452976b3c46b70f650245c0a5fb46475e41236e50069118a7f76"
ORIG_WORKING_SHA256 = "f36974ac8edccaeabfc8a3e65d27709cda14674a6887eb9d9dce9be76f36f014"


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_all_70_records_load_with_full_passage() -> None:
    fieldnames, work_rows, ai_by_id, repl_by_id = load_review_records()
    assert len(work_rows) == 70
    assert len(ai_by_id) == 70
    assert len(repl_by_id) == 14
    assert "full_passage_text" in fieldnames

    src_pairs = {
        r["row_id"]: r
        for r in (
            json.loads(ln)
            for ln in DEFAULT_ALL_PAIRS.read_text(encoding="utf-8").splitlines()
            if ln.strip()
        )
    }
    assert len(src_pairs) == 70
    for row in work_rows:
        rid = row["row_id"]
        assert row["full_passage_text"] == src_pairs[rid]["passage"]
        assert len(row["full_passage_text"]) >= 500  # Not truncated to 450-char preview


def test_original_sources_and_working_copy_unmodified_and_unconfirmed() -> None:
    assert _sha256_file(DEFAULT_ORIG_CSV) == ORIG_SHEET_SHA256
    assert _sha256_file(WORKING_CSV_PATH) == ORIG_WORKING_SHA256

    _, work_rows, _, _ = load_review_records()
    for row in work_rows:
        assert row["human_confirmed"] == "PENDING"
        assert row["reviewer_decision"] == ""
        assert row["reviewer_confirmed"] == ""
        assert row["reviewer_notes"] == ""

    progress = compute_review_progress(work_rows)
    assert progress["unreviewed"] == 70
    assert progress["confirmed_binary"] == 0
    assert progress["threshold_met"] is False


def test_ai_review_csv_schema_and_no_fake_human_confirmation() -> None:
    with AI_REVIEW_CSV_PATH.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        cols = list(reader.fieldnames or [])
        rows = list(reader)

    expected_cols = [
        "row_id",
        "proposed_label",
        "ai_suggested_label",
        "ai_confidence",
        "ai_reason",
        "source_integrity_status",
        "requires_human_attention",
    ]
    assert cols == expected_cols
    assert len(rows) == 70
    for row in rows:
        assert row["proposed_label"] in {"0", "1"}
        assert row["ai_suggested_label"] in {"RELEVANT", "NOT_RELEVANT", "NEEDS_DISCUSSION"}
        assert row["ai_confidence"] in {"HIGH", "MEDIUM", "LOW"}
        assert row["requires_human_attention"] in {"TRUE", "FALSE"}
        assert not row["source_integrity_status"].startswith("FAILED:")
        assert len(row["ai_reason"].strip()) >= 20
        assert "human_confirmed=true" not in row["ai_reason"].lower()


def test_easy_negative_replacement_candidates_are_train_only_disjoint_and_not_applied() -> None:
    corpus_docs, _ = load_full_corpus()
    docs_by_id = {d.document_id: d for d in corpus_docs}
    ref_docs, _ = load_public_reference_ngrams()

    src_pairs = [
        json.loads(ln)
        for ln in DEFAULT_ALL_PAIRS.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    used_docs = {r["document_id"] for r in src_pairs}
    used_fams = {r["case_family_id"] for r in src_pairs} | {
        r["origin_case_family_id"] for r in src_pairs
    }

    with REPLACEMENT_CSV_PATH.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))

    assert len(rows) == 14
    cand_docs = [r["candidate_document_id"] for r in rows]
    cand_fams = [r["candidate_case_family_id"] for r in rows]
    assert len(set(cand_docs)) == 14
    assert len(set(cand_fams)) == 14

    for row in rows:
        assert row["current_document_id"] == "sc-fe54c077efe58bec"
        assert row["applied_automatically"] == "FALSE"
        assert row["leakage_check_status"] == "PASS"
        did = row["candidate_document_id"]
        assert did not in EXPLICIT_BLACKLIST_DOC_IDS
        assert did not in ref_docs
        assert did not in used_docs
        assert row["candidate_case_family_id"] not in used_fams
        doc = docs_by_id[did]
        assert doc.split == "train"
        off_s = int(row["candidate_offset_start"])
        off_e = int(row["candidate_offset_end"])
        assert 0 <= off_s < off_e <= len(doc.text)
        assert len(doc.text[off_s:off_e]) >= 500


def test_no_private_client_leakage_in_review_artifacts() -> None:
    paths = [
        WORKING_CSV_PATH,
        AI_REVIEW_CSV_PATH,
        REPLACEMENT_CSV_PATH,
        DEFAULT_ORIG_CSV,
    ]
    for path in paths:
        content = path.read_text(encoding="utf-8").lower()
        for marker in PRIVATE_MARKERS:
            assert marker not in content, f"Found private marker {marker!r} in {path}"


def test_decision_persistence_and_validation_on_temp_copy(tmp_path: Path) -> None:
    tmp_csv = tmp_path / "manual_review_working_copy.csv"
    shutil.copy2(WORKING_CSV_PATH, tmp_csv)

    # Reject blank decision
    assert validate_single_decision(
        proposed_label="1",
        reviewer_decision="",
        reviewer_confirmed=False,
        reviewer_notes="",
    )

    # Reject override without notes
    with pytest.raises(ValueError, match="notes are mandatory"):
        save_single_decision(
            working_csv=tmp_csv,
            row_id="RR-001",
            reviewer_decision="NOT_RELEVANT",
            reviewer_confirmed=True,
            reviewer_notes="",
        )

    # Reject NEEDS_DISCUSSION without notes
    with pytest.raises(ValueError, match="notes are mandatory"):
        save_single_decision(
            working_csv=tmp_csv,
            row_id="RR-016",
            reviewer_decision="NEEDS_DISCUSSION",
            reviewer_confirmed=False,
            reviewer_notes="   ",
        )

    # Reject NEEDS_DISCUSSION marked confirmed=TRUE
    with pytest.raises(ValueError, match="unchecked"):
        save_single_decision(
            working_csv=tmp_csv,
            row_id="RR-016",
            reviewer_decision="NEEDS_DISCUSSION",
            reviewer_confirmed=True,
            reviewer_notes="Need legal counsel check.",
        )

    # Persist valid confirmation on RR-001
    updated = save_single_decision(
        working_csv=tmp_csv,
        row_id="RR-001",
        reviewer_decision="RELEVANT",
        reviewer_confirmed=True,
        reviewer_notes="Background context verified.",
    )
    assert updated["reviewer_decision"] == "RELEVANT"
    assert updated["reviewer_confirmed"] == "TRUE"
    assert updated["reviewer_notes"] == "Background context verified."

    # Verify other rows remained blank & unconfirmed, and real file is untouched
    _, tmp_rows, _, _ = load_review_records(working_csv=tmp_csv)
    progress = compute_review_progress(tmp_rows)
    assert progress["confirmed_binary"] == 1
    assert progress["unreviewed"] == 69
    assert progress["threshold_met"] is False
    assert _sha256_file(WORKING_CSV_PATH) == ORIG_WORKING_SHA256


def test_60_confirmed_threshold_logic_and_validator_honesty() -> None:
    _, work_rows, _, _ = load_review_records()

    # Honest validator fails on real blank working copy
    res = validate_review_csv(working_csv=WORKING_CSV_PATH, check_min_60=True)
    assert res["valid"] is False
    assert res["summary"]["confirmed_binary_eligible_count"] == 0

    # Synthetic threshold boundary check: 59 confirmed + 11 NEEDS_DISCUSSION -> NOT met
    sim_59 = [dict(r) for r in work_rows]
    for i, r in enumerate(sim_59):
        if i < 59:
            r["reviewer_decision"] = "RELEVANT" if r["proposed_label"] == "1" else "NOT_RELEVANT"
            r["reviewer_confirmed"] = "TRUE"
        else:
            r["reviewer_decision"] = "NEEDS_DISCUSSION"
            r["reviewer_confirmed"] = "FALSE"
    p59 = compute_review_progress(sim_59)
    assert p59["confirmed_binary"] == 59
    assert p59["threshold_met"] is False

    # Synthetic threshold boundary check: 60 confirmed binary -> MET
    sim_60 = [dict(r) for r in sim_59]
    sim_60[59]["reviewer_decision"] = "RELEVANT" if sim_60[59]["proposed_label"] == "1" else "NOT_RELEVANT"
    sim_60[59]["reviewer_confirmed"] = "TRUE"
    p60 = compute_review_progress(sim_60)
    assert p60["confirmed_binary"] == 60
    assert p60["threshold_met"] is True
