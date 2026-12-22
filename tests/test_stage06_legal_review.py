"""Tests for Stage 06 (Task 4.1) legal evidence comparison & claim verification."""

from __future__ import annotations

import json
from pathlib import Path

from configs.settings import ARTIFACTS_DIR
from vaidh.legal_review.account_comparator import compare_petition_and_response, diff_response_versions
from vaidh.legal_review.claim_checker import check_claim
from vaidh.security.access_control import AccessContext, AccessGuard
from vaidh.storage.database import VaidhDatabase
from vaidh.utils.hashing import sha256_text
from vaidh.utils.paths import read_text_exact, resolve_data_path

STAGE06_DIR = ARTIFACTS_DIR / "stage06"
DB_PATH = ARTIFACTS_DIR / "vaidh.db"
FORBIDDEN_B_MARKERS = ("malabar trading", "coastal devices", "b-lotus-963", "210,000")


def test_stage06_artifacts_exist_and_zero_client_b_leakage() -> None:
    for name in (
        "claim_verification_results.json",
        "evidence_comparison.json",
        "version_comparison.json",
        "claim_evidence_matrix.csv",
        "source_passage_index.json",
        "stage06_summary.json",
    ):
        p = STAGE06_DIR / name
        assert p.is_file(), f"Missing {name}"
        txt = p.read_text(encoding="utf-8").lower()
        for mk in FORBIDDEN_B_MARKERS:
            assert mk not in txt, f"Confidential Client B marker {mk!r} leaked in {name}"


def test_stage06_dynamic_comparison_matches_review_example_without_hardcoding() -> None:
    import ast
    # Ensure runtime package never references review_example.json or claim_checks.jsonl in executable code
    for pyf in (Path(__file__).resolve().parent.parent / "vaidh" / "legal_review").glob("*.py"):
        tree = ast.parse(pyf.read_text(encoding="utf-8-sig"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                # Skip module docstring
                if node is getattr(tree.body[0], "value", None):
                    continue
                assert "review_example.json" not in node.value
                assert "claim_checks.jsonl" not in node.value

    ref = json.loads(read_text_exact(resolve_data_path("data/references/review_example.json")))
    db = VaidhDatabase(DB_PATH)
    guard = AccessGuard(db=db)
    ctx_a = AccessContext(matter_id="matter-a", client_id="aster-components")

    comp_v1 = compare_petition_and_response(db, guard, ctx_a, response_version="v1")
    by_field = {c["field"]: c for c in comp_v1["comparisons"]}

    for rf in ref["fields"]:
        f = rf["field"]
        assert by_field[f]["petition"]["value"] == rf["petition"]["value"]
        assert by_field[f]["response"]["value"] == rf["response_v1"]["value"]
        assert by_field[f]["comparison_status"] == rf["comparison"]
        assert by_field[f]["is_judicial_finding"] is False

    # Petition receipt date MUST be missing (not invoice/due date)
    assert by_field["payment_date"]["petition"]["value"] is None
    assert by_field["payment_date"]["petition"]["status"] == "missing"

    # Version diff v1 -> v2 captures exact 2026-03-28 -> 2026-03-30 shift & active status
    diff = diff_response_versions(db, guard, ctx_a, old_version="v1", new_version="v2")
    assert diff["old_active_status"] == 1
    assert diff["new_active_status"] == 0
    assert diff["new_revision_of"] == "v1"
    changed_blocks = [b["block_label"] for b in diff["block_changes"]]
    assert "R2" in changed_blocks and "R5" in changed_blocks
    assert diff["structured_field_changes"][0]["field"] == "payment_date"
    assert diff["structured_field_changes"][0]["old_value"] == "2026-03-28"
    assert diff["structured_field_changes"][0]["new_value"] == "2026-03-30"


def test_c01_c09_schema_provenance_accuracy_and_isolation() -> None:
    res = json.loads((STAGE06_DIR / "claim_verification_results.json").read_text(encoding="utf-8"))
    assert len(res["results"]) == 9
    assert res["metrics"]["total"] == 9
    assert res["metrics"]["accuracy"] == 1.0
    assert res["metrics"]["false_acceptance_rate"] == 0.0
    assert res["metrics"]["tp"] == 3 and res["metrics"]["tn"] == 6
    assert res["counterfactual_c03_c04"]["c03_response_v1"] == "supported"
    assert res["counterfactual_c03_c04"]["c04_response_v2"] == "unsupported"

    # Verify C07 blocked without leaking text
    c07 = next(r for r in res["results"] if r["claim_id"] == "C07")
    assert c07["access_denied"] is True
    assert c07["predicted_status"] == "unsupported"
    assert "REDACTED" in c07["cited_ref"]["exact_text"]

    # Verify C01/C03/C06 explicitly tagged as party assertions, NOT court findings
    for cid in ("C01", "C03", "C06"):
        row = next(r for r in res["results"] if r["claim_id"] == cid)
        assert row["predicted_status"] == "supported"
        assert row["is_judicial_finding_on_private_fact"] is False
        assert "party_assertion" in row["evidence_kind"]
        assert row["cited_ref"]["passage_sha256"] == sha256_text(row["cited_ref"]["exact_text"])


def test_ambiguous_claim_falls_back_to_needs_review() -> None:
    db = VaidhDatabase(DB_PATH)
    guard = AccessGuard(db=db)
    out = check_claim(
        claim_id="TEST-AMB",
        claim_text="The internal matter reference is valid for filing elsewhere.",
        matter_id="matter-a",
        cited_evidence={
            "document_id": "matter-a-petition",
            "version_id": "v1",
            "page": 1,
            "offset_start": 0,
            "offset_end": 120,
        },
        db=db,
        guard=guard,
    )
    assert out["predicted_status"] == "needs review"
