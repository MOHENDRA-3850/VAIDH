"""Phase 5 validation tests for Stage 05 v2 (AI-assisted) dataset & integrity."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from configs.settings import ARTIFACTS_DIR
from vaidh.reranker.leakage_guard import (
    EXPLICIT_BLACKLIST_DOC_IDS,
    assert_disjoint_family_splits,
    assert_no_leakage,
    load_public_reference_ngrams,
)
from vaidh.retrieval.corpus_loader import load_full_corpus
from vaidh.utils.hashing import sha256_text

PROJECT_ROOT = Path(__file__).resolve().parent.parent
V1_DIR = ARTIFACTS_DIR / "stage05" / "dataset"
V2_DIR = V1_DIR / "v2_ai_assisted"
PRIVATE_MARKERS = ("matter-a", "matter-b", "client_a", "client_b", "a-cedar-741", "b-lotus-963")


def _load_jsonl(path: Path) -> list[dict]:
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_v2_files_exist_and_manifest_honesty() -> None:
    for name in (
        "train_pairs_v2.jsonl",
        "val_pairs_v2.jsonl",
        "dataset_manifest.json",
        "correction_log.json",
        "unresolved_pairs.json",
        "AI_LABEL_PROVENANCE.md",
    ):
        assert (V2_DIR / name).is_file(), f"Missing {name}"

    manifest = json.loads((V2_DIR / "dataset_manifest.json").read_text(encoding="utf-8"))
    assert manifest["manual_review_requirement_met"] is False
    assert manifest["human_confirmed_count"] == 0
    assert manifest["v2_active_rows"] == 64
    assert manifest["excluded_near_duplicates"] == ["RR-007"]
    assert manifest["held_unresolved_rows"] == ["RR-016", "RR-017", "RR-018", "RR-022", "RR-027"]

    for fname, expected_sha in manifest["file_sha256"].items():
        assert _sha256_file(V2_DIR / fname) == expected_sha


def test_v2_no_duplicates_and_complete_disjointness() -> None:
    train_v2 = _load_jsonl(V2_DIR / "train_pairs_v2.jsonl")
    val_v2 = _load_jsonl(V2_DIR / "val_pairs_v2.jsonl")
    held = json.loads((V2_DIR / "unresolved_pairs.json").read_text(encoding="utf-8"))["pairs"]

    assert len(train_v2) == 44
    assert len(val_v2) == 20
    assert len(held) == 5

    all_ids = [r["row_id"] for r in train_v2 + val_v2 + held]
    assert len(all_ids) == 69
    assert len(set(all_ids)) == 69
    assert "RR-007" not in all_ids

    # Origin AND passage-level family disjointness (fixed from v1!)
    assert_disjoint_family_splits(train_v2, val_v2)
    train_pfams = {r["case_family_id"] for r in train_v2}
    val_pfams = {r["case_family_id"] for r in val_v2}
    assert not (train_pfams & val_pfams)

    # Zero exact passage overlap across train & val
    train_shas = {r["passage_sha256"] for r in train_v2}
    val_shas = {r["passage_sha256"] for r in val_v2}
    assert not (train_shas & val_shas)

    # Zero reused sc-fe54c077efe58bec anywhere in active v2
    assert all(r["document_id"] != "sc-fe54c077efe58bec" for r in train_v2 + val_v2)


def test_v2_offsets_leakage_privacy_and_labels() -> None:
    corpus_docs, _ = load_full_corpus()
    docs_by_id = {d.document_id: d for d in corpus_docs}
    split_map = {d.document_id: d.split for d in corpus_docs}
    ref_docs, _ = load_public_reference_ngrams()

    train_v2 = _load_jsonl(V2_DIR / "train_pairs_v2.jsonl")
    val_v2 = _load_jsonl(V2_DIR / "val_pairs_v2.jsonl")
    all_v2 = train_v2 + val_v2

    assert_no_leakage(all_v2, split_map=split_map)

    for r in all_v2:
        doc = docs_by_id[r["document_id"]]
        assert doc.split == "train"
        assert r["document_id"] not in EXPLICIT_BLACKLIST_DOC_IDS
        assert r["document_id"] not in ref_docs
        assert doc.text[r["offset_start"] : r["offset_end"]] == r["passage"]
        assert r["passage_sha256"] == sha256_text(r["passage"])
        assert r["label"] in (0, 1)
        assert r["human_confirmed"] is False
        assert r["reviewer_confirmed"] == "PENDING"
        assert r["verification_method"] == "ai_assisted_v2_pending_human_confirmation"
        blob = json.dumps(r, ensure_ascii=False).lower()
        for mk in PRIVATE_MARKERS:
            assert mk not in blob


def test_v2_unresolved_and_polarity_flags_and_correction_log() -> None:
    held_doc = json.loads((V2_DIR / "unresolved_pairs.json").read_text(encoding="utf-8"))
    assert held_doc["count"] == 5
    for p in held_doc["pairs"]:
        assert p["label"] is None  # Never force binary label on unresolved items!
        assert p["human_confirmed"] is False
        assert p["reviewer_confirmed"] == "PENDING"

    train_by_id = {r["row_id"]: r for r in _load_jsonl(V2_DIR / "train_pairs_v2.jsonl")}
    assert train_by_id["RR-041"]["polarity_risk_flag"] == "HIGH_APPEALED_HC_ORDER"
    assert train_by_id["RR-042"]["polarity_risk_flag"] == "HIGH_APPEALED_HC_ORDER"
    assert train_by_id["RR-034"]["cross_question_reuse_flag"] == "REUSED_AS_RR-002_IN_TQ01"
    assert train_by_id["RR-002"]["cross_question_reuse_flag"] == "REUSED_AS_RR-034_IN_TQ07"

    # Correction log accounts for all 70 v1 rows
    clog = json.loads((V2_DIR / "correction_log.json").read_text(encoding="utf-8"))
    assert clog["total_v1_rows"] == 70
    assert len(clog["entries"]) == 70
    assert clog["status_counts"]["REPLACED_EASY_NEGATIVE"] == 14
    assert clog["status_counts"]["EXCLUDED_NEAR_DUPLICATE"] == 1
    assert clog["status_counts"]["HELD_UNRESOLVED"] == 5


def test_v1_protected_files_remain_unchanged() -> None:
    manifest = json.loads((V2_DIR / "dataset_manifest.json").read_text(encoding="utf-8"))
    for rel, expected in manifest["protected_v1_sha256_verified"].items():
        assert _sha256_file(PROJECT_ROOT / rel) == expected, f"Protected file modified: {rel}"
