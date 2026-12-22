"""Integrity tests for Stage 05 v3_human_reviewed dataset (Decision 1-4)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from configs.settings import ARTIFACTS_DIR
from scripts.validate_human_review import validate_review_csv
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
V3_DIR = V1_DIR / "v3_human_reviewed"
WORKING_CSV = V1_DIR / "manual_review_working_copy.csv"
PRIVATE_MARKERS = ("matter-a", "matter-b", "client_a", "client_b", "a-cedar-741", "b-lotus-963")


def _load_jsonl(path: Path) -> list[dict]:
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_v3_required_files_and_manifest() -> None:
    for name in (
        "train_pairs_v3.jsonl",
        "val_pairs_v3.jsonl",
        "excluded_pairs.json",
        "dataset_manifest.json",
        "reviewer_correction_log.json",
        "HUMAN_REVIEW_PROVENANCE.md",
    ):
        assert (V3_DIR / name).is_file(), f"Missing {name}"

    manifest = json.loads((V3_DIR / "dataset_manifest.json").read_text(encoding="utf-8"))
    assert manifest["manual_review_requirement_met"] is True
    assert manifest["active_human_confirmed_in_v3"] == 65
    assert manifest["excluded_count"] == 5
    assert manifest["overrides_applied_count"] == 6
    assert manifest["training_executed"] is False

    for fname, expected_sha in manifest["file_sha256"].items():
        assert _sha256_file(V3_DIR / fname) == expected_sha


def test_working_copy_validator_and_rr001_correction_log() -> None:
    res = validate_review_csv(working_csv=WORKING_CSV, check_min_60=True)
    assert res["valid"] is True
    assert res["summary"]["confirmed_binary_eligible_count"] == 70
    assert res["summary"]["override_count"] == 6

    clog = json.loads((V3_DIR / "reviewer_correction_log.json").read_text(encoding="utf-8"))
    assert len(clog["entries"]) == 1
    entry = clog["entries"][0]
    assert entry["row_id"] == "RR-001"
    assert entry["old_value"] == "NOT_RELEVANT"
    assert entry["new_value"] == "RELEVANT"
    assert "Agree with proposed label" in entry["reviewer_notes_preserved_verbatim"]
    assert entry["other_rows_modified"] is False
    assert clog["semantic_consistency_issues_after_fix"] == []


def test_v3_disjointness_unique_ids_and_counts() -> None:
    train_v3 = _load_jsonl(V3_DIR / "train_pairs_v3.jsonl")
    val_v3 = _load_jsonl(V3_DIR / "val_pairs_v3.jsonl")
    excluded = json.loads((V3_DIR / "excluded_pairs.json").read_text(encoding="utf-8"))["pairs"]

    assert len(train_v3) == 49
    assert len(val_v3) == 16
    assert len(excluded) == 5

    all_ids = [r["row_id"] for r in train_v3 + val_v3 + excluded]
    assert len(all_ids) == 70
    assert len(set(all_ids)) == 70

    # Zero origin & passage-level family overlap & zero exact passage overlap
    assert_disjoint_family_splits(train_v3, val_v3)
    assert not ({r["case_family_id"] for r in train_v3} & {r["case_family_id"] for r in val_v3})
    assert not ({r["passage_sha256"] for r in train_v3} & {r["passage_sha256"] for r in val_v3})

    # Val split must contain ZERO family-190a6e673f57dd04 rows
    assert all(r["case_family_id"] != "family-190a6e673f57dd04" for r in val_v3)
    assert len({r["question_id"] for r in train_v3}) == 10
    assert len({r["question_id"] for r in val_v3}) == 4
    assert len({r["origin_case_family_id"] for r in val_v3}) == 4


def test_v3_human_confirmation_offsets_leakage_and_privacy() -> None:
    corpus_docs, _ = load_full_corpus()
    docs_by_id = {d.document_id: d for d in corpus_docs}
    split_map = {d.document_id: d.split for d in corpus_docs}
    ref_docs, _ = load_public_reference_ngrams()

    all_v3 = _load_jsonl(V3_DIR / "train_pairs_v3.jsonl") + _load_jsonl(V3_DIR / "val_pairs_v3.jsonl")
    assert len(all_v3) == 65
    assert_no_leakage(all_v3, split_map=split_map)

    for r in all_v3:
        doc = docs_by_id[r["document_id"]]
        assert doc.split == "train"
        assert r["document_id"] not in EXPLICIT_BLACKLIST_DOC_IDS
        assert r["document_id"] not in ref_docs
        assert doc.text[r["offset_start"] : r["offset_end"]] == r["passage"]
        assert r["passage_sha256"] == sha256_text(r["passage"])
        assert r["label"] in (0, 1)
        assert r["human_confirmed"] is True
        assert r["reviewer_confirmed"] == "TRUE"
        assert r["verification_method"] == "human_confirmed_streamlit_review_v3"
        blob = json.dumps(r, ensure_ascii=False).lower()
        for mk in PRIVATE_MARKERS:
            assert mk not in blob


def test_v3_protected_artifacts_unchanged() -> None:
    manifest = json.loads((V3_DIR / "dataset_manifest.json").read_text(encoding="utf-8"))
    for rel, expected in manifest["protected_artifact_sha256_verified"].items():
        assert _sha256_file(PROJECT_ROOT / rel) == expected, f"Protected artifact changed: {rel}"
