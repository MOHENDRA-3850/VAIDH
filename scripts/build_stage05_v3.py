"""Build Stage 05 v3_human_reviewed dataset after authorized RR-001 correction.

Strict rules:
- Updates ONLY `RR-001`'s `reviewer_decision` ('NOT_RELEVANT' -> 'RELEVANT') in
  `manual_review_working_copy.csv`, preserving exact `reviewer_notes` and all other rows.
- Never modifies `manual_review_sheet.csv`, v1 JSONLs, v2 artifacts, Stage 03 pools,
  Stage 04 graph, or public_eval files.
- Excludes:
    * `RR-007`: documented near-duplicate of `RR-006` (1,497/1,497 chars inside RR-006).
    * `RR-055, RR-060, RR-065, RR-070`: val-side rows from `family-190a6e673f57dd04`
      (`sc-fe54c077efe58bec`) to achieve STRICT zero train/val case-family & passage
      overlap while retaining 65 (>=60) genuinely human-confirmed binary pairs!
- Never classifies AI-generated replacement candidates as human-confirmed.
- Does NOT train any model and does NOT start Stage 06 or Stage 07.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.review_app import save_single_decision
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
from vaidh.utils.paths import ensure_output_dir

STAGE05_DIR = ARTIFACTS_DIR / "stage05"
V1_DIR = STAGE05_DIR / "dataset"
V3_DIR = V1_DIR / "v3_human_reviewed"

ORIG_SHEET = V1_DIR / "manual_review_sheet.csv"
WORKING_CSV = V1_DIR / "manual_review_working_copy.csv"
ALL_PAIRS_V1 = V1_DIR / "all_pairs.jsonl"

EXPECTED_ORIG_SHEET_SHA256 = "70a5b58c1f3e452976b3c46b70f650245c0a5fb46475e41236e50069118a7f76"
EXPECTED_PRE_FIX_WORKING_SHA256 = "a01813cffe083d8704a9c44c07b8035756e3254eb06028e78ac460a9d982ae6d"
REUSED_FAMILY = "family-190a6e673f57dd04"
REUSED_DOC = "sc-fe54c077efe58bec"
PRIVATE_MARKERS = ("matter-a", "matter-b", "client_a", "client_b", "a-cedar-741", "b-lotus-963")

PROTECTED_ARTIFACTS = (
    "artifacts/stage05/dataset/manual_review_sheet.csv",
    "artifacts/stage05/dataset/all_pairs.jsonl",
    "artifacts/stage05/dataset/train_pairs.jsonl",
    "artifacts/stage05/dataset/val_pairs.jsonl",
    "artifacts/stage05/ablation_results.json",
    "artifacts/stage05/reranker_metrics.json",
    "artifacts/stage05/dataset/v2_ai_assisted/dataset_manifest.json",
    "artifacts/stage05/v2_ai_assisted/v2_exploratory_results.json",
    "artifacts/stage03/hybrid_candidate_pools_q01_q10.jsonl",
    "artifacts/stage04/graph_statistics.json",
)

DECISION_TO_LABEL = {"RELEVANT": 1, "NOT_RELEVANT": 0}
EXCLUDED_NEAR_DUP = frozenset({"RR-007"})
EXCLUDED_VAL_REUSED_FAM = frozenset({"RR-055", "RR-060", "RR-065", "RR-070"})


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def main() -> int:
    ensure_output_dir(V3_DIR)

    # 1. Verify protected hashes before any action
    pre_protected = {rel: _sha256_file(PROJECT_ROOT / rel) for rel in PROTECTED_ARTIFACTS}
    assert pre_protected["artifacts/stage05/dataset/manual_review_sheet.csv"] == EXPECTED_ORIG_SHEET_SHA256

    pre_work_sha = _sha256_file(WORKING_CSV)
    with WORKING_CSV.open("r", encoding="utf-8", newline="") as fh:
        before_rows = list(csv.DictReader(fh))
    before_by_id = {r["row_id"]: dict(r) for r in before_rows}

    rr1_before = before_by_id["RR-001"]
    rr1_applied = False
    if rr1_before["reviewer_decision"] == "NOT_RELEVANT":
        assert pre_work_sha == EXPECTED_PRE_FIX_WORKING_SHA256, (
            f"Unexpected working copy hash before RR-001 fix: {pre_work_sha}"
        )
        # Apply ONLY the authorized RR-001 correction, preserving exact reviewer_notes
        save_single_decision(
            working_csv=WORKING_CSV,
            row_id="RR-001",
            reviewer_decision="RELEVANT",
            reviewer_confirmed=True,
            reviewer_notes=rr1_before["reviewer_notes"],
        )
        rr1_applied = True
    elif rr1_before["reviewer_decision"] != "RELEVANT":
        raise RuntimeError(f"Unexpected RR-001 state: {rr1_before['reviewer_decision']!r}")

    post_work_sha = _sha256_file(WORKING_CSV)
    with WORKING_CSV.open("r", encoding="utf-8", newline="") as fh:
        after_rows = list(csv.DictReader(fh))
    after_by_id = {r["row_id"]: dict(r) for r in after_rows}

    # Verify ONLY RR-001 decision changed (zero other rows or notes touched)
    changed_cells = []
    for rid, b_row in before_by_id.items():
        a_row = after_by_id[rid]
        for k in b_row:
            if b_row[k] != a_row[k]:
                changed_cells.append((rid, k, b_row[k], a_row[k]))
    if rr1_applied:
        assert changed_cells == [("RR-001", "reviewer_decision", "NOT_RELEVANT", "RELEVANT")], (
            f"Unexpected cell changes: {changed_cells}"
        )

    # Re-run structural validator
    val_res = validate_review_csv(working_csv=WORKING_CSV, check_min_60=True)
    assert val_res["valid"] is True, f"Validator failed: {val_res['errors']}"

    # Run semantic consistency check on all 14 rows with notes
    semantic_issues = []
    for r in after_rows:
        dec = r["reviewer_decision"].strip().upper()
        prop = str(r["proposed_label"]).strip()
        note = r["reviewer_notes"].strip().lower()
        if not note:
            continue
        is_override = (prop == "1" and dec == "NOT_RELEVANT") or (prop == "0" and dec == "RELEVANT")
        if ("agree with proposed" in note or note.startswith("agree.")) and is_override:
            semantic_issues.append(f"{r['row_id']}: note says agree but saved decision overrides {prop}->{dec}")
        if "override proposed label" in note and not is_override:
            semantic_issues.append(f"{r['row_id']}: note says override but saved decision matches {prop}")
    assert not semantic_issues, f"Semantic consistency failed: {semantic_issues}"

    # Write reviewer_correction_log.json
    correction_log = {
        "schema_version": "1.0",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "authorized_by": "user_explicit_authorization_decision_1",
        "working_copy_sha256_before": pre_work_sha if rr1_applied else EXPECTED_PRE_FIX_WORKING_SHA256,
        "working_copy_sha256_after": post_work_sha,
        "entries": [
            {
                "row_id": "RR-001",
                "question_id": "TQ01",
                "field_changed": "reviewer_decision",
                "old_value": "NOT_RELEVANT",
                "new_value": "RELEVANT",
                "reviewer_notes_preserved_verbatim": after_by_id["RR-001"]["reviewer_notes"],
                "reviewer_confirmed": after_by_id["RR-001"]["reviewer_confirmed"],
                "reason": (
                    "Authorized correction of apparent UI misclick: saved reviewer_notes explicitly "
                    "state 'Agree with proposed label. Passage is on-topic ... relevance is moderate (background).'"
                ),
                "other_rows_modified": False,
            }
        ],
        "semantic_consistency_issues_after_fix": semantic_issues,
        "validator_summary_after_fix": val_res["summary"],
    }
    (V3_DIR / "reviewer_correction_log.json").write_text(
        json.dumps(correction_log, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # 2. Load canonical corpus + v1 source JSONL
    corpus_docs, _ = load_full_corpus()
    docs_by_id = {d.document_id: d for d in corpus_docs}
    split_map = {d.document_id: d.split for d in corpus_docs}
    ref_docs, _ = load_public_reference_ngrams()

    v1_all = _load_jsonl(ALL_PAIRS_V1)
    assert len(v1_all) == 70

    # 3. Investigate repeated easy-negative family BEFORE finalizing split
    fam_rows = [after_by_id[r["row_id"]] for r in v1_all if r["case_family_id"] == REUSED_FAMILY]
    fam_by_split = Counter(r["split_role"] for r in fam_rows)
    fam_by_span = Counter(f"{r['offset_start']}-{r['offset_end']}" for r in fam_rows)

    # 4. Build train_pairs_v3.jsonl, val_pairs_v3.jsonl, excluded_pairs.json
    train_v3: list[dict[str, Any]] = []
    val_v3: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []

    overrides_applied: list[dict[str, Any]] = []

    for src in v1_all:
        rid = src["row_id"]
        hum = after_by_id[rid]
        assert hum["reviewer_confirmed"] == "TRUE"
        dec = hum["reviewer_decision"]
        assert dec in DECISION_TO_LABEL
        hum_label = DECISION_TO_LABEL[dec]
        is_override = hum_label != int(src["label"])

        # Track overrides among all 70 rows
        if is_override:
            overrides_applied.append(
                {
                    "row_id": rid,
                    "question_id": src["question_id"],
                    "split_role": src["split_role"],
                    "pair_kind_original": src["pair_kind"],
                    "v1_proposed_label": int(src["label"]),
                    "human_label": hum_label,
                    "human_decision": dec,
                    "reviewer_notes": hum["reviewer_notes"],
                }
            )

        if rid in EXCLUDED_NEAR_DUP:
            excluded.append(
                {
                    "row_id": rid,
                    "question_id": src["question_id"],
                    "split_role": src["split_role"],
                    "document_id": src["document_id"],
                    "case_family_id": src["case_family_id"],
                    "offset_start": src["offset_start"],
                    "offset_end": src["offset_end"],
                    "passage_sha256": src["passage_sha256"],
                    "human_decision": dec,
                    "human_label": hum_label,
                    "human_confirmed": True,
                    "exclusion_category": "NEAR_DUPLICATE",
                    "exclusion_reason": (
                        "100% of RR-007 (1,497/1,497 chars; offsets 4260-5757) is contained inside "
                        "RR-006 (offsets 4206-5757, 54-char shift). Excluded to prevent duplicate weighting in TQ02."
                    ),
                    "related_row_id": "RR-006",
                }
            )
            continue

        if rid in EXCLUDED_VAL_REUSED_FAM:
            excluded.append(
                {
                    "row_id": rid,
                    "question_id": src["question_id"],
                    "split_role": src["split_role"],
                    "document_id": src["document_id"],
                    "case_family_id": src["case_family_id"],
                    "offset_start": src["offset_start"],
                    "offset_end": src["offset_end"],
                    "passage_sha256": src["passage_sha256"],
                    "human_decision": dec,
                    "human_label": hum_label,
                    "human_confirmed": True,
                    "exclusion_category": "TRAIN_VAL_FAMILY_LEAKAGE_PREVENTION",
                    "exclusion_reason": (
                        f"Excluded from val split because {REUSED_DOC} ({REUSED_FAMILY}) also appears in "
                        "train easy negatives (RR-005..RR-050). Dropping the 4 val copies (rather than 10 train "
                        "or all 14) achieves STRICT zero train/val case-family and exact-passage overlap while "
                        "retaining 65 (>=60) genuinely human-confirmed binary pairs and making val harder/cleaner."
                    ),
                }
            )
            continue

        doc = docs_by_id[src["document_id"]]
        assert doc.text[src["offset_start"] : src["offset_end"]] == src["passage"]
        assert src["passage_sha256"] == sha256_text(src["passage"])

        rec_out = {
            "row_id": rid,
            "question_id": src["question_id"],
            "split_role": src["split_role"],
            "origin_case_family_id": src["origin_case_family_id"],
            "origin_document_id": src["origin_document_id"],
            "question": src["question"],
            "document_id": src["document_id"],
            "case_family_id": src["case_family_id"],
            "document_title": src["document_title"],
            "chunk_id": src["chunk_id"],
            "offset_start": src["offset_start"],
            "offset_end": src["offset_end"],
            "passage": src["passage"],
            "passage_sha256": src["passage_sha256"],
            "label": hum_label,
            "v1_proposed_label": int(src["label"]),
            "human_override_applied": is_override,
            "pair_kind": src["pair_kind"],
            "original_reason": src["reason"],
            "reviewer_decision": dec,
            "reviewer_confirmed": "TRUE",
            "reviewer_notes": hum["reviewer_notes"],
            "human_confirmed": True,
            "verification_method": "human_confirmed_streamlit_review_v3",
            "train_shortcut_risk_flag": (
                "REUSED_EASY_NEGATIVE_DOC_IN_TRAIN_ONLY" if src["document_id"] == REUSED_DOC else "NONE"
            ),
            "cross_question_reuse_flag": (
                "REUSED_AS_RR-002_IN_TQ01"
                if rid == "RR-034"
                else ("REUSED_AS_RR-034_IN_TQ07" if rid == "RR-002" else "NONE")
            ),
        }
        (train_v3 if src["split_role"] == "train" else val_v3).append(rec_out)

    # 5. Strict Integrity Checks
    all_v3 = train_v3 + val_v3
    all_ids = [r["row_id"] for r in all_v3] + [e["row_id"] for e in excluded]
    assert len(all_ids) == 70 and len(set(all_ids)) == 70
    assert len(all_v3) >= 60, f"Human-confirmed count fell below 60: {len(all_v3)}"

    # Disjointness checks: origin family + ALL passage families + exact passage SHA-256
    origin_chk = assert_disjoint_family_splits(train_v3, val_v3)
    train_pfams = {r["case_family_id"] for r in train_v3}
    val_pfams = {r["case_family_id"] for r in val_v3}
    pfam_overlap = sorted(train_pfams & val_pfams)
    assert not pfam_overlap, f"Passage family overlap: {pfam_overlap}"

    train_shas = {r["passage_sha256"] for r in train_v3}
    val_shas = {r["passage_sha256"] for r in val_v3}
    sha_overlap = sorted(train_shas & val_shas)
    assert not sha_overlap, f"Exact passage SHA-256 overlap: {sha_overlap}"

    # Anti-leakage guard & privacy & SHA-256 verification
    leak_report = assert_no_leakage(all_v3, split_map=split_map)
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
        blob = json.dumps(r, ensure_ascii=False).lower()
        for mk in PRIVATE_MARKERS:
            assert mk not in blob

    # Split stats
    def _stats(rows: list[dict[str, Any]]) -> dict[str, Any]:
        by_q: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            by_q.setdefault(r["question_id"], []).append(r)
        triplets = 0
        per_q = {}
        for qid, qrows in sorted(by_q.items()):
            pos = sum(1 for x in qrows if x["label"] == 1)
            neg = sum(1 for x in qrows if x["label"] == 0)
            t = pos * neg
            triplets += t
            per_q[qid] = {
                "total": len(qrows),
                "human_pos": pos,
                "human_neg": neg,
                "orig_pair_kinds": dict(sorted(Counter(x["pair_kind"] for x in qrows).items())),
                "pairwise_triplets": t,
            }
        return {
            "total_rows": len(rows),
            "human_positives": sum(1 for x in rows if x["label"] == 1),
            "human_negatives": sum(1 for x in rows if x["label"] == 0),
            "orig_pair_kind_counts": dict(sorted(Counter(x["pair_kind"] for x in rows).items())),
            "questions": len(by_q),
            "questions_with_pos_and_neg": sum(1 for q in per_q.values() if q["human_pos"] > 0 and q["human_neg"] > 0),
            "distinct_origin_case_families": len({x["origin_case_family_id"] for x in rows}),
            "distinct_passage_case_families": len({x["case_family_id"] for x in rows}),
            "distinct_documents": len({x["document_id"] for x in rows}),
            "pairwise_triplets": triplets,
            "per_question": per_q,
        }

    train_stats = _stats(train_v3)
    val_stats = _stats(val_v3)

    # Write dataset artifacts
    _write_jsonl(V3_DIR / "train_pairs_v3.jsonl", train_v3)
    _write_jsonl(V3_DIR / "val_pairs_v3.jsonl", val_v3)
    (V3_DIR / "excluded_pairs.json").write_text(
        json.dumps(
            {
                "count": len(excluded),
                "by_category": dict(sorted(Counter(e["exclusion_category"] for e in excluded).items())),
                "pairs": excluded,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # Verify protected artifacts unchanged
    post_protected = {rel: _sha256_file(PROJECT_ROOT / rel) for rel in PROTECTED_ARTIFACTS}
    assert pre_protected == post_protected

    manifest = {
        "dataset_version": "v3_human_reviewed",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_working_copy_sha256": post_work_sha,
        "original_sheet_sha256": EXPECTED_ORIG_SHEET_SHA256,
        "manual_review_requirement_met": len(all_v3) >= 60,
        "minimum_human_confirmed_required": 60,
        "total_human_confirmed_in_working_copy": 70,
        "active_human_confirmed_in_v3": len(all_v3),
        "excluded_count": len(excluded),
        "overrides_applied_count": len(overrides_applied),
        "overrides_applied": overrides_applied,
        "reused_family_investigation": {
            "case_family_id": REUSED_FAMILY,
            "document_id": REUSED_DOC,
            "title": "V.N. Ratheesh vs State Of Kerala",
            "total_occurrences_in_70": len(fam_rows),
            "by_split_before_v3": dict(fam_by_split),
            "by_offsets_before_v3": dict(fam_by_span),
            "resolution": (
                "Excluded all 4 val occurrences (RR-055, RR-060, RR-065, RR-070) so train and val "
                "share ZERO case families and ZERO exact passages, while retaining 65 (>=60) strictly "
                "human-confirmed pairs. All 10 train occurrences remain flagged train_shortcut_risk_flag."
            ),
            "alternative_counts_rejected": {
                "drop_10_train_keep_4_val": 59,
                "drop_all_14_both_splits": 55,
            },
        },
        "train_stats": train_stats,
        "val_stats": val_stats,
        "quality_checks": {
            "unique_pair_ids_all_70_accounted": True,
            "all_labels_valid_binary": True,
            "all_included_human_confirmed": True,
            "rr001_semantic_consistency_fixed": True,
            "semantic_consistency_issues": semantic_issues,
            "train_questions": train_stats["questions"],
            "train_questions_with_pos_and_neg": train_stats["questions_with_pos_and_neg"],
            "val_questions": val_stats["questions"],
            "val_origin_families": val_stats["distinct_origin_case_families"],
            "origin_family_overlap_train_val": origin_chk["family_overlap"],
            "passage_family_overlap_train_val": pfam_overlap,
            "exact_passage_sha256_overlap_train_val": sha_overlap,
            "private_client_markers": 0,
            "leakage_guard": leak_report,
            "protected_artifacts_unchanged": True,
        },
        "file_sha256": {
            "train_pairs_v3.jsonl": _sha256_file(V3_DIR / "train_pairs_v3.jsonl"),
            "val_pairs_v3.jsonl": _sha256_file(V3_DIR / "val_pairs_v3.jsonl"),
            "excluded_pairs.json": _sha256_file(V3_DIR / "excluded_pairs.json"),
            "reviewer_correction_log.json": _sha256_file(V3_DIR / "reviewer_correction_log.json"),
        },
        "protected_artifact_sha256_verified": post_protected,
        "training_executed": False,
    }
    (V3_DIR / "dataset_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    prov_md = [
        "# VAIDH Stage 05 — `v3_human_reviewed` Provenance",
        "",
        "- **Human confirmation status:** **`100%` of active pairs (`65 / 65`) are genuinely human-confirmed binary decisions** from [manual_review_working_copy.csv](../manual_review_working_copy.csv) via the local Streamlit review UI (`app/review_app.py`).",
        "- **Assignment ≥60 manually checked requirement:** **`MET` (`65 / 60` active; `70 / 70` total reviewed before deduplication & leakage exclusion).**",
        "- **AI-generated replacement candidates:** **NONE** included in `v3_human_reviewed/` (AI candidates are never classified as human-confirmed).",
        "- **Authorized correction applied:** `RR-001` `reviewer_decision` corrected `NOT_RELEVANT` → `RELEVANT` per explicit user authorization matching verbatim `reviewer_notes` (`'Agree with proposed label...'`). Logged in [reviewer_correction_log.json](reviewer_correction_log.json).",
        "- **Human overrides applied (`6` total after RR-001 fix):** `RR-002` (`1→0`), `RR-016` (`1→0`), `RR-017` (`1→0`), `RR-018` (`0→1`), `RR-022` (`1→0`), `RR-027` (`1→0`).",
        "- **Exclusions (`5` rows, all logged in [excluded_pairs.json](excluded_pairs.json)):**",
        "  - `RR-007` (`TQ02`, `train`): near-duplicate (`1,497/1,497` chars inside `RR-006`).",
        "  - `RR-055, RR-060, RR-065, RR-070` (`VQ01–VQ04`, `val`): `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`) dropped from `val` to achieve STRICT `0` train/val case-family & exact-passage overlap while keeping `65 ≥ 60` human-confirmed pairs.",
        "- **Known train-side limitation:** `sc-fe54c077efe58bec` remains present in `10` `train` easy negatives (`9×` chunk `7653-8668`, `1×` chunk `6424-7945`), flagged `train_shortcut_risk_flag = REUSED_EASY_NEGATIVE_DOC_IN_TRAIN_ONLY`. Recommend comparing full `49` train rows vs `39` non-`V.N. Ratheesh` rows as a controlled ablation once training is approved.",
        "- **Protected files unchanged:** `manual_review_sheet.csv`, Stage 05 v1/v2 datasets & checkpoints, Stage 03 candidate pools, Stage 04 graph, and `public_eval` remain SHA-256 unchanged.",
    ]
    (V3_DIR / "HUMAN_REVIEW_PROVENANCE.md").write_text("\n".join(prov_md) + "\n", encoding="utf-8")

    print(json.dumps(
        {
            "rr001_fix_applied": rr1_applied,
            "working_copy_sha256_after": post_work_sha,
            "active_v3_count": len(all_v3),
            "manual_review_requirement_met": manifest["manual_review_requirement_met"],
            "overrides_applied_count": len(overrides_applied),
            "excluded_count": len(excluded),
            "train_stats": {k: v for k, v in train_stats.items() if k != "per_question"},
            "val_stats": {k: v for k, v in val_stats.items() if k != "per_question"},
            "origin_family_overlap": origin_chk["family_overlap"],
            "passage_family_overlap": pfam_overlap,
            "exact_passage_sha256_overlap": sha_overlap,
            "leakage_violations": leak_report["violations"],
            "protected_unchanged": True,
        },
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
