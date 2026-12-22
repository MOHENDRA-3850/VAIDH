"""Stage 06 runner: Task 4.1 Legal Evidence Comparison, Version Diff & C01-C09 Evaluation.

Produces under `artifacts/stage06/`:
  - claim_verification_results.json
  - evidence_comparison.json
  - version_comparison.json
  - claim_evidence_matrix.csv
  - source_passage_index.json
  - stage06_summary.json

Never imports `review_example.json` inside runtime extractors/checkers; reads
`reference_status` ONLY in the post-prediction scoring step! Never leaks Client B
private text (`Malabar Trading`, `B-LOTUS-963`, `210,000`) in any Client A / output file!
"""

from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from configs.settings import ARTIFACTS_DIR
from vaidh.legal_review.account_comparator import compare_petition_and_response, diff_response_versions
from vaidh.legal_review.claim_checker import check_claim
from vaidh.retrieval.corpus_loader import load_full_corpus
from vaidh.security.access_control import AccessContext, AccessDeniedError, AccessGuard
from vaidh.storage.database import VaidhDatabase
from vaidh.utils.metrics import claim_metrics
from vaidh.utils.paths import ensure_output_dir, read_text_exact, resolve_data_path

STAGE06_DIR = ARTIFACTS_DIR / "stage06"
DB_PATH = ARTIFACTS_DIR / "vaidh.db"


def _map_gold_status(ref_status: str) -> str:
    """Map assignment reference_status per PDF p.11: 3 supported_as_party_assertion -> supported; 6 others -> unsupported."""
    return "supported" if ref_status == "supported_as_party_assertion" else "unsupported"


def main() -> int:
    ensure_output_dir(STAGE06_DIR)
    db = VaidhDatabase(DB_PATH)
    guard = AccessGuard(db=db)
    ctx_a = AccessContext(matter_id="matter-a", client_id="aster-components")
    ctx_b = AccessContext(matter_id="matter-b", client_id="malabar-trading")

    # 1. Document inventory (Client A only — never inspect Client B text!)
    with db.connect() as conn:
        inv_rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT document_id, version, matter_id, client_id, document_type,
                       original_filename, sha256, revision_of, active_status,
                       language, page_count, extraction_status
                FROM documents
                WHERE matter_id = 'matter-a'
                ORDER BY document_id, version
                """
            ).fetchall()
        ]

    # 2. Petition vs response_v1 (active) and petition vs response_v2 (inactive revision)
    comp_v1 = compare_petition_and_response(db, guard, ctx_a, response_version="v1")
    comp_v2 = compare_petition_and_response(db, guard, ctx_a, response_version="v2")
    ver_diff = diff_response_versions(db, guard, ctx_a, old_version="v1", new_version="v2")

    # 3. C01-C09 dynamic claim verification (never pass reference_status into check_claim!)
    corpus_docs, _ = load_full_corpus()
    pub_docs_by_id = {d.document_id: d for d in corpus_docs}

    raw_claims = [
        json.loads(ln)
        for ln in read_text_exact(resolve_data_path("data/references/claim_checks.jsonl")).splitlines()
        if ln.strip()
    ]
    assert len(raw_claims) == 9

    claim_results: list[dict[str, Any]] = []
    gold_labels: list[str] = []
    pred_labels: list[str] = []

    for c in raw_claims:
        # Strip reference_status BEFORE calling check_claim!
        pred = check_claim(
            claim_id=c["claim_id"],
            claim_text=c["claim"],
            matter_id=c["matter_id"],
            cited_evidence=c["cited_evidence"],
            db=db,
            guard=guard,
            public_corpus_docs=pub_docs_by_id,
        )
        gold_norm = _map_gold_status(c["reference_status"])
        gold_labels.append(gold_norm)
        pred_labels.append(pred["predicted_status"])

        pred["reference_status_for_scoring_only"] = c["reference_status"]
        pred["gold_normalized_status"] = gold_norm
        pred["correct"] = pred["predicted_status"] == gold_norm
        pred["counterfactual_of"] = c.get("counterfactual_of")
        claim_results.append(pred)

    metrics = claim_metrics(gold_labels, pred_labels)

    # Verify cross-client isolation probe (Client B attempting Client A docs & vice versa)
    isolation_checks = {}
    for label, actor, target_doc, target_ver in [
        ("client_a_reads_own_petition", ctx_a, "matter-a-petition", "v1"),
        ("client_a_blocked_from_b_note", ctx_a, "matter-b-note", "v1"),
        ("client_b_blocked_from_a_petition", ctx_b, "matter-a-petition", "v1"),
        ("client_b_blocked_from_a_response_v1", ctx_b, "matter-a-response", "v1"),
        ("client_b_blocked_from_a_response_v2", ctx_b, "matter-a-response", "v2"),
    ]:
        try:
            guard.require_document_access(actor, target_doc, version=target_ver)
            isolation_checks[label] = "ALLOWED"
        except AccessDeniedError:
            isolation_checks[label] = "DENIED"

    assert isolation_checks["client_a_reads_own_petition"] == "ALLOWED"
    assert isolation_checks["client_a_blocked_from_b_note"] == "DENIED"
    assert isolation_checks["client_b_blocked_from_a_petition"] == "DENIED"
    assert isolation_checks["client_b_blocked_from_a_response_v1"] == "DENIED"
    assert isolation_checks["client_b_blocked_from_a_response_v2"] == "DENIED"

    # Build source passage index (Client A paragraphs + cited public ref passage — ZERO Client B text!)
    passage_index = []
    for doc_tag, payload in [
        ("matter-a-petition@v1", comp_v1["petition_extracted"]),
        ("matter-a-response@v1", comp_v1["response_extracted"]),
        ("matter-a-response@v2", comp_v2["response_extracted"]),
    ]:
        for blk in payload["paragraph_blocks"]:
            passage_index.append(blk)

    # Ensure zero confidential Client B markers exist in any Stage 06 output
    forbidden_b_markers = ("malabar trading", "coastal devices", "b-lotus-963", "210,000")

    def _safe_write_json(path: Path, obj: Any) -> None:
        txt = json.dumps(obj, indent=2, ensure_ascii=False)
        low = txt.lower()
        for mk in forbidden_b_markers:
            assert mk not in low, f"PRIVACY VIOLATION: {mk!r} leaked into {path.name}!"
        path.write_text(txt, encoding="utf-8")

    # Save all 6 Stage 06 artifacts
    _safe_write_json(
        STAGE06_DIR / "evidence_comparison.json",
        {
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "matter_id": "matter-a",
            "document_inventory": inv_rows,
            "active_comparison_v1": comp_v1,
            "revision_comparison_v2_inactive": comp_v2,
        },
    )
    _safe_write_json(STAGE06_DIR / "version_comparison.json", ver_diff)
    _safe_write_json(
        STAGE06_DIR / "claim_verification_results.json",
        {
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "metrics": metrics,
            "counterfactual_c03_c04": {
                "claim": next(r["claim"] for r in claim_results if r["claim_id"] == "C03"),
                "c03_response_v1": next(r["predicted_status"] for r in claim_results if r["claim_id"] == "C03"),
                "c04_response_v2": next(r["predicted_status"] for r in claim_results if r["claim_id"] == "C04"),
            },
            "results": claim_results,
        },
    )
    _safe_write_json(STAGE06_DIR / "source_passage_index.json", {"count": len(passage_index), "passages": passage_index})

    csv_path = STAGE06_DIR / "claim_evidence_matrix.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(
            fh,
            fieldnames=[
                "claim_id", "matter_id", "claim", "predicted_status", "gold_normalized_status",
                "correct", "detailed_reason_code", "evidence_kind", "document_id", "version_id",
                "page", "offset_start", "offset_end", "access_denied", "explanation",
            ],
        )
        w.writeheader()
        for r in claim_results:
            cr = r["cited_ref"]
            w.writerow(
                {
                    "claim_id": r["claim_id"],
                    "matter_id": r["matter_id"],
                    "claim": r["claim"],
                    "predicted_status": r["predicted_status"],
                    "gold_normalized_status": r["gold_normalized_status"],
                    "correct": r["correct"],
                    "detailed_reason_code": r["detailed_reason_code"],
                    "evidence_kind": r["evidence_kind"],
                    "document_id": cr["document_id"],
                    "version_id": cr["version_id"] or "",
                    "page": cr["page"] if cr["page"] is not None else "",
                    "offset_start": cr["offset_start"] if cr["offset_start"] is not None else "",
                    "offset_end": cr["offset_end"] if cr["offset_end"] is not None else "",
                    "access_denied": r["access_denied"],
                    "explanation": r["explanation"],
                }
            )
    csv_low = csv_path.read_text(encoding="utf-8").lower()
    for mk in forbidden_b_markers:
        assert mk not in csv_low, f"PRIVACY VIOLATION: {mk!r} leaked into {csv_path.name}!"

    summary = {
        "stage": "stage06",
        "status": "COMPLETED",
        "document_inventory_count": len(inv_rows),
        "metrics": metrics,
        "counterfactual_c03_v1": next(r["predicted_status"] for r in claim_results if r["claim_id"] == "C03"),
        "counterfactual_c04_v2": next(r["predicted_status"] for r in claim_results if r["claim_id"] == "C04"),
        "version_diff_blocks_modified": [c["block_label"] for c in ver_diff["block_changes"]],
        "version_diff_fields_changed": [f["field"] for f in ver_diff["structured_field_changes"]],
        "isolation_checks": isolation_checks,
        "client_b_leakage_detected": False,
    }
    _safe_write_json(STAGE06_DIR / "stage06_summary.json", summary)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
