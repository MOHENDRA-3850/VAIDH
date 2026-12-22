"""Stage 05 v2 (AI-Assisted) Dataset Builder, Quality Gate & Exploratory Reranker Runner.

HONESTY & INTEGRITY GUARANTEES:
- Strictly READ-ONLY with respect to v1 datasets (`all_pairs.jsonl`, `train_pairs.jsonl`,
  `val_pairs.jsonl`), original review CSVs, Stage 03 frozen candidate pools, Stage 05
  frozen checkpoints, and `public_eval` (Q01-Q10 is NEVER accessed or tuned on).
- Every retained/replaced label in v2 is explicitly stamped:
    verification_method = "ai_assisted_v2_pending_human_confirmation"
    human_confirmed = False
    reviewer_confirmed = "PENDING"
- AI-assisted labels are NOT manually verified. The assignment requirement of >=60
  genuinely human-confirmed pairs remains UNMET (0/60).
- Never starts Stage 06 or Stage 07.

Usage:
  .\\.venv\\Scripts\\python.exe scripts/run_stage05_v2.py --build-only
  .\\.venv\\Scripts\\python.exe scripts/run_stage05_v2.py --train
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
import faiss  # noqa: E402, F401

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from configs.settings import ARTIFACTS_DIR, RERANKER_BASE_MODEL, set_global_seed
from vaidh.reranker.leakage_guard import (
    EXPLICIT_BLACKLIST_DOC_IDS,
    assert_disjoint_family_splits,
    assert_no_leakage,
    check_pair_for_leakage,
    load_public_reference_ngrams,
)
from vaidh.retrieval.corpus_loader import load_full_corpus
from vaidh.utils.hashing import sha256_text
from vaidh.utils.logging_config import configure_logging
from vaidh.utils.paths import ensure_output_dir

STAGE05_DIR = ARTIFACTS_DIR / "stage05"
V1_DATASET_DIR = STAGE05_DIR / "dataset"
V2_DATASET_DIR = V1_DATASET_DIR / "v2_ai_assisted"
V2_RUN_DIR = STAGE05_DIR / "v2_ai_assisted"

REUSED_EASY_NEG_DOC = "sc-fe54c077efe58bec"
PRIVATE_MARKERS = ("matter-a", "matter-b", "client_a", "client_b", "a-cedar-741", "b-lotus-963")

PROTECTED_V1_FILES = (
    "artifacts/stage05/dataset/all_pairs.jsonl",
    "artifacts/stage05/dataset/train_pairs.jsonl",
    "artifacts/stage05/dataset/val_pairs.jsonl",
    "artifacts/stage05/dataset/manual_review_sheet.csv",
    "artifacts/stage05/dataset/manual_review_working_copy.csv",
    "artifacts/stage05/ablation_results.json",
    "artifacts/stage05/reranker_metrics.json",
    "artifacts/stage03/hybrid_candidate_pools_q01_q10.jsonl",
)

# Exact audited correction decisions for the 37 items in proposed_dataset_corrections.json
UNRESOLVED_HOLD_IDS: frozenset[str] = frozenset({"RR-016", "RR-017", "RR-018", "RR-022", "RR-027"})
EXCLUDED_DUPLICATE_IDS: frozenset[str] = frozenset({"RR-007"})
POLARITY_RISK_IDS: frozenset[str] = frozenset({"RR-041", "RR-042"})
OPTIONAL_DEFER_IDS: frozenset[str] = frozenset({"RR-008", "RR-059", "RR-064"})
SUBTLE_HNEG_FLAG_IDS: frozenset[str] = frozenset({"RR-014", "RR-044"})

UPDATED_REASONS: dict[str, str] = {
    "RR-001": "AI-assisted v2: On-topic Khardah Co. appeal setup reciting Calcutta HC setting aside award over illegal forward jute contract and Clause 14; procedural/facts only (omits SC holding).",
    "RR-002": "AI-assisted v2: Khardah Co. procedural history (s.33 Arbitration Act application alleging contract/award void); omits SC holding. Overlaps RR-001 (281 chars); exact passage reused as hard_negative RR-034 under TQ07.",
    "RR-006": "AI-assisted v2: Deep Industries summary of appealed Gujarat HC Art. 227 order and appellant counsel argument on ss.5/37; omits SC holding. Near-duplicate RR-007 excluded.",
    "RR-021": "AI-assisted v2: Port of Kandla para 27 referencing s.120 Major Ports Act 6-month limitation, though Court explicitly finds it unnecessary to decide s.120 here.",
    "RR-026": "AI-assisted v2: BSE vs Jaya I. Shah explaining Bye-law 316, Rule 53, Defaulters' Committee, and Exchange arbitration; omits claim-filing time limits.",
    "RR-031": "AI-assisted v2: Bhawarlal Bhandari remand posture and appellant contention on executing court going behind award decree on limitation; party submission only (omits SC holding).",
    "RR-032": "AI-assisted v2: Bhawarlal Bhandari competing appellant/respondent arguments on late 4-year award filing and limitation; party submissions only (omits SC holding).",
    "RR-041": "AI-assisted v2 [POLARITY RISK]: UP State Textile Corp. reciting appealed HIGH COURT ruling that non-payment of subsistence allowance vitiated enquiry (NOT SC prejudice-requirement holding).",
    "RR-042": "AI-assisted v2 [POLARITY RISK]: Continuation of appealed HIGH COURT Art. 21 rationale holding non-payment invalidated enquiry report (NOT SC prejudice-requirement holding).",
    "RR-046": "AI-assisted v2: Gotan Lime Stone para 3 FACTS (100% shareholding sale for Rs. 160 crores after lease transfer); factual background only (omits SC corporate-veil holding).",
    "RR-047": "AI-assisted v2: Gotan Lime Stone paras 4-6 show-cause notice, company reply, and Rule 15 cancellation order; lower-authority record only (omits SC ruling).",
    "RR-051": "AI-assisted v2: Amar Krishna Ghose vs LIC defense pleading claiming exclusive tribunal jurisdiction over controlled-business salary claim (truncated before s.41); party assertion only.",
    "RR-052": "AI-assisted v2: Amar Krishna Ghose vs LIC defense pleading invoking s.41 exclusive tribunal jurisdiction and s.11(1) Central Govt jurisdiction; party assertion only.",
}


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def _snapshot_protected_hashes() -> dict[str, str]:
    return {rel: _sha256_file(PROJECT_ROOT / rel) for rel in PROTECTED_V1_FILES}


def build_v2_dataset() -> dict[str, Any]:
    """Audit all 37 corrections and write the versioned `v2_ai_assisted/` dataset."""
    ensure_output_dir(V2_DATASET_DIR)

    # Snapshot protected v1/Stage 03 hashes before doing anything
    pre_hashes = _snapshot_protected_hashes()

    # Load corpus & splits via canonical loader
    corpus_docs, _ = load_full_corpus()
    docs_by_id = {d.document_id: d for d in corpus_docs}
    split_map = {d.document_id: d.split for d in corpus_docs}
    ref_docs, ref_substrings = load_public_reference_ngrams()

    # Load v1 sources read-only
    all_v1 = _load_jsonl(V1_DATASET_DIR / "all_pairs.jsonl")
    train_v1 = _load_jsonl(V1_DATASET_DIR / "train_pairs.jsonl")
    val_v1 = _load_jsonl(V1_DATASET_DIR / "val_pairs.jsonl")
    assert len(all_v1) == 70 and len(train_v1) == 50 and len(val_v1) == 20

    with (V1_DATASET_DIR / "ai_review_recommendations.csv").open("r", encoding="utf-8", newline="") as fh:
        rec_by_id = {r["row_id"]: r for r in csv.DictReader(fh)}
    with (V1_DATASET_DIR / "easy_negative_replacement_candidates.csv").open("r", encoding="utf-8", newline="") as fh:
        repl_by_id = {r["row_id"]: r for r in csv.DictReader(fh)}
    proposal = json.loads((V1_DATASET_DIR / "proposed_dataset_corrections.json").read_text(encoding="utf-8"))
    assert len(proposal["corrections"]) == 37

    # Track non-easy-neg existing docs/families to guarantee zero collision with replacements
    retained_existing_docs = {
        r["document_id"]
        for r in all_v1
        if r["row_id"] not in EXCLUDED_DUPLICATE_IDS
        and r["row_id"] not in UNRESOLVED_HOLD_IDS
        and r["row_id"] not in repl_by_id
    }
    retained_existing_fams = {
        r["case_family_id"]
        for r in all_v1
        if r["row_id"] not in EXCLUDED_DUPLICATE_IDS
        and r["row_id"] not in UNRESOLVED_HOLD_IDS
        and r["row_id"] not in repl_by_id
    } | {r["origin_case_family_id"] for r in all_v1}

    train_v2: list[dict[str, Any]] = []
    val_v2: list[dict[str, Any]] = []
    unresolved_pairs: list[dict[str, Any]] = []
    correction_log: list[dict[str, Any]] = []

    for row in all_v1:
        rid = row["row_id"]
        rec = rec_by_id[rid]
        split_role = row["split_role"]

        # 1. Near-duplicate exclusion (RR-007)
        if rid in EXCLUDED_DUPLICATE_IDS:
            correction_log.append(
                {
                    "row_id": rid,
                    "question_id": row["question_id"],
                    "split_role": split_role,
                    "v2_status": "EXCLUDED_NEAR_DUPLICATE",
                    "v1_document_id": row["document_id"],
                    "v1_offsets": f"{row['offset_start']}-{row['offset_end']}",
                    "reason": "100% of RR-007 (1,497/1,497 chars; 4260-5757) is contained inside RR-006 (4206-5757; 54-char shift). Removed to prevent duplicate weighting in TQ02.",
                    "related_row_id": "RR-006",
                    "reviewer_confirmed": "PENDING",
                }
            )
            continue

        # 2. Unresolved / ambiguous hold (RR-016, RR-017, RR-018, RR-022, RR-027)
        if rid in UNRESOLVED_HOLD_IDS:
            held = dict(row)
            held.update(
                {
                    "v2_status": "HELD_UNRESOLVED_NO_BINARY_LABEL_FORCED",
                    "v1_proposed_label": row["label"],
                    "label": None,  # Explicitly do NOT force binary label
                    "ai_recommended_label": rec["ai_recommended_label"],
                    "ai_confidence": rec["confidence"],
                    "legal_evidence_type": rec["legal_evidence_type"],
                    "hold_reason": rec["relevance_reason"],
                    "verification_method": "ai_assisted_v2_pending_human_confirmation",
                    "human_confirmed": False,
                    "reviewer_confirmed": "PENDING",
                }
            )
            unresolved_pairs.append(held)
            correction_log.append(
                {
                    "row_id": rid,
                    "question_id": row["question_id"],
                    "split_role": split_role,
                    "v2_status": "HELD_UNRESOLVED",
                    "v1_label": row["label"],
                    "v2_label": None,
                    "reason": rec["relevance_reason"],
                    "reviewer_confirmed": "PENDING",
                }
            )
            continue

        # 3. Easy-negative replacement (14 rows)
        if rid in repl_by_id:
            rep = repl_by_id[rid]
            new_did = rep["candidate_document_id"]
            new_doc = docs_by_id[new_did]
            assert new_doc.split == "train", f"Replacement {new_did} is not train split!"
            assert new_did not in EXPLICIT_BLACKLIST_DOC_IDS and new_did not in ref_docs
            assert new_did not in retained_existing_docs, f"Replacement {new_did} collides with retained doc!"
            assert new_doc.case_family_id not in retained_existing_fams, (
                f"Replacement family {new_doc.case_family_id} collides!"
            )

            off_s = int(rep["candidate_offset_start"])
            off_e = int(rep["candidate_offset_end"])
            new_passage = new_doc.text[off_s:off_e]
            assert len(new_passage) >= 500
            lk_ok, lk_reason = check_pair_for_leakage(
                document_id=new_did,
                split=new_doc.split,
                passage_text=new_passage,
                ref_docs=ref_docs,
                ref_substrings=ref_substrings,
            )
            assert lk_ok, f"Replacement {rid}->{new_did} failed leakage guard: {lk_reason}"

            new_chunk_id = f"rc-v2-{sha256_text(f'{new_did}:{off_s}:{off_e}')[:16]}"
            new_row = {
                "row_id": rid,
                "question_id": row["question_id"],
                "split_role": split_role,
                "origin_case_family_id": row["origin_case_family_id"],
                "origin_document_id": row["origin_document_id"],
                "question": row["question"],
                "document_id": new_did,
                "case_family_id": new_doc.case_family_id,
                "document_title": new_doc.title,
                "chunk_id": new_chunk_id,
                "offset_start": off_s,
                "offset_end": off_e,
                "passage": new_passage,
                "passage_sha256": sha256_text(new_passage),
                "label": 0,
                "pair_kind": "easy_negative",
                "reason": (
                    f"AI-assisted v2 replacement for reused {REUSED_EASY_NEG_DOC}: distinct train-split "
                    f"judgment '{new_doc.title}' ({new_did}), verified unrelated to {row['question_id']}."
                ),
                "legal_evidence_type": "UNRELATED_EASY_NEGATIVE_REPLACED",
                "polarity_risk_flag": "NONE",
                "cross_question_reuse_flag": "NONE",
                "replaced_from": {
                    "document_id": row["document_id"],
                    "case_family_id": row["case_family_id"],
                    "offset_start": row["offset_start"],
                    "offset_end": row["offset_end"],
                },
                "verification_method": "ai_assisted_v2_pending_human_confirmation",
                "human_confirmed": False,
                "reviewer_confirmed": "PENDING",
            }
            (train_v2 if split_role == "train" else val_v2).append(new_row)
            correction_log.append(
                {
                    "row_id": rid,
                    "question_id": row["question_id"],
                    "split_role": split_role,
                    "v2_status": "REPLACED_EASY_NEGATIVE",
                    "v1_document_id": row["document_id"],
                    "v1_case_family_id": row["case_family_id"],
                    "v1_offsets": f"{row['offset_start']}-{row['offset_end']}",
                    "v2_document_id": new_did,
                    "v2_case_family_id": new_doc.case_family_id,
                    "v2_offsets": f"{off_s}-{off_e}",
                    "reason": "Replaced reused sc-fe54c077efe58bec (14x train/val shortcut) with unique train-only judgment verified unrelated in full-text audit.",
                    "reviewer_confirmed": "PENDING",
                }
            )
            continue

        # 4. Retained pairs (with updated honest rationales/flags where audited)
        doc = docs_by_id[row["document_id"]]
        assert doc.text[row["offset_start"] : row["offset_end"]] == row["passage"]

        new_reason = UPDATED_REASONS.get(rid, row["reason"])
        status = "RETAINED_WITH_UPDATED_METADATA" if rid in UPDATED_REASONS else "RETAINED"
        if rid == "RR-034":
            status = "RETAINED_WITH_CROSS_Q_REUSE_FLAG"
        elif rid in SUBTLE_HNEG_FLAG_IDS:
            status = "RETAINED_WITH_SUBTLE_HNEG_FLAG"
        elif rid in OPTIONAL_DEFER_IDS:
            status = "RETAINED_DEFERRED_OPTIONAL_HNEG_NOTE"

        retained = dict(row)
        retained.update(
            {
                "reason": new_reason,
                "legal_evidence_type": rec["legal_evidence_type"],
                "ai_confidence": rec["confidence"],
                "polarity_risk_flag": "HIGH_APPEALED_HC_ORDER" if rid in POLARITY_RISK_IDS else "NONE",
                "cross_question_reuse_flag": (
                    "REUSED_AS_RR-002_IN_TQ01"
                    if rid == "RR-034"
                    else ("REUSED_AS_RR-034_IN_TQ07" if rid == "RR-002" else "NONE")
                ),
                "needs_human_attention": rec["needs_human_attention"],
                "verification_method": "ai_assisted_v2_pending_human_confirmation",
                "human_confirmed": False,
                "reviewer_confirmed": "PENDING",
            }
        )
        (train_v2 if split_role == "train" else val_v2).append(retained)
        correction_log.append(
            {
                "row_id": rid,
                "question_id": row["question_id"],
                "split_role": split_role,
                "v2_status": status,
                "v1_label": row["label"],
                "v2_label": row["label"],
                "document_id": row["document_id"],
                "offsets": f"{row['offset_start']}-{row['offset_end']}",
                "reason": (
                    "Updated template rationale to accurately reflect legal evidence type."
                    if rid in UPDATED_REASONS
                    else (
                        "Valid hard negative for TQ07; cross-question reuse with RR-002 (within train only) explicitly flagged."
                        if rid == "RR-034"
                        else (
                            "Retained as-is; optional stronger hard negative deferred pending human review."
                            if rid in OPTIONAL_DEFER_IDS
                            else "Retained unchanged; source offsets and label consistent in AI-assisted check."
                        )
                    )
                ),
                "reviewer_confirmed": "PENDING",
            }
        )

    # --- Phase 3: Strict Dataset Quality Checks ---
    all_v2 = train_v2 + val_v2
    row_ids_all = [r["row_id"] for r in all_v2] + [r["row_id"] for r in unresolved_pairs]
    assert len(row_ids_all) == 69, f"Expected 69 (64 active + 5 held; RR-007 excluded), got {len(row_ids_all)}"
    assert len(set(row_ids_all)) == 69, "Duplicate row_id detected!"

    # Family separation: BOTH origin_case_family_id AND ALL passage case_family_id!
    origin_disjoint = assert_disjoint_family_splits(train_v2, val_v2)
    train_passage_fams = {r["case_family_id"] for r in train_v2}
    val_passage_fams = {r["case_family_id"] for r in val_v2}
    # Check passage-level family overlap (note: check both easy_neg and hard_neg/pos!)
    passage_fam_overlap = sorted(train_passage_fams & val_passage_fams)
    assert not passage_fam_overlap, f"Passage-level train/val family overlap detected: {passage_fam_overlap}"

    # Zero exact passage duplication across train and val
    train_shas = {r["passage_sha256"] for r in train_v2}
    val_shas = {r["passage_sha256"] for r in val_v2}
    assert not (train_shas & val_shas), "Exact passage duplication across train and val!"

    # Zero reused sc-fe54c077efe58bec anywhere in active v2
    assert all(r["document_id"] != REUSED_EASY_NEG_DOC for r in all_v2)

    # Anti-leakage guard on every active pair
    leak_report = assert_no_leakage(all_v2, split_map=split_map)

    # Exact offset verification & zero private markers & honest confirmation flags
    for r in all_v2:
        doc = docs_by_id[r["document_id"]]
        assert doc.text[r["offset_start"] : r["offset_end"]] == r["passage"], f"Offset mismatch {r['row_id']}"
        assert r["passage_sha256"] == sha256_text(r["passage"])
        assert r["label"] in (0, 1)
        assert r["human_confirmed"] is False
        assert r["reviewer_confirmed"] == "PENDING"
        blob = json.dumps(r, ensure_ascii=False).lower()
        for mk in PRIVATE_MARKERS:
            assert mk not in blob, f"Private marker {mk!r} in {r['row_id']}"

    # Verify protected v1 hashes unchanged
    post_hashes = _snapshot_protected_hashes()
    assert pre_hashes == post_hashes, "Protected file hash changed during v2 build!"

    # Compute exact Phase 4 statistics
    def _split_stats(rows: list[dict[str, Any]]) -> dict[str, Any]:
        by_q: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            by_q.setdefault(r["question_id"], []).append(r)
        triplets = 0
        q_breakdown = {}
        for qid, qrows in sorted(by_q.items()):
            pos = sum(1 for x in qrows if x["label"] == 1)
            neg = sum(1 for x in qrows if x["label"] == 0)
            q_triplets = pos * neg
            triplets += q_triplets
            q_breakdown[qid] = {
                "total": len(qrows),
                "positives": pos,
                "hard_negatives": sum(1 for x in qrows if x["pair_kind"] == "hard_negative"),
                "easy_negatives": sum(1 for x in qrows if x["pair_kind"] == "easy_negative"),
                "pairwise_triplets": q_triplets,
            }
        return {
            "total_rows": len(rows),
            "positives": sum(1 for x in rows if x["label"] == 1),
            "hard_negatives": sum(1 for x in rows if x["pair_kind"] == "hard_negative"),
            "easy_negatives": sum(1 for x in rows if x["pair_kind"] == "easy_negative"),
            "questions": len(by_q),
            "questions_with_positive_and_negative": sum(
                1 for qb in q_breakdown.values() if qb["positives"] > 0 and (qb["hard_negatives"] + qb["easy_negatives"]) > 0
            ),
            "distinct_origin_case_families": len({x["origin_case_family_id"] for x in rows}),
            "distinct_passage_case_families": len({x["case_family_id"] for x in rows}),
            "distinct_documents": len({x["document_id"] for x in rows}),
            "pairwise_triplets": triplets,
            "per_question": q_breakdown,
        }

    train_stats = _split_stats(train_v2)
    val_stats = _split_stats(val_v2)

    # Write v2 dataset artifacts
    _write_jsonl(V2_DATASET_DIR / "train_pairs_v2.jsonl", train_v2)
    _write_jsonl(V2_DATASET_DIR / "val_pairs_v2.jsonl", val_v2)
    (V2_DATASET_DIR / "unresolved_pairs.json").write_text(
        json.dumps(
            {
                "disclosure": "Held out from v2 binary training/validation. No binary label forced.",
                "count": len(unresolved_pairs),
                "pairs": unresolved_pairs,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (V2_DATASET_DIR / "correction_log.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "disclosure": "AI-assisted v2 correction log. NOT human review. Original v1 files untouched.",
                "total_v1_rows": 70,
                "status_counts": dict(sorted(Counter(c["v2_status"] for c in correction_log).items())),
                "entries": correction_log,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    manifest = {
        "dataset_version": "v2_ai_assisted",
        "disclosure": (
            "AI-assisted corrected dataset ONLY. NOT human-confirmed. "
            "Assignment requirement of >=60 genuinely human-checked pairs remains UNMET (0/60)."
        ),
        "human_confirmed_count": 0,
        "minimum_human_confirmed_required": 60,
        "manual_review_requirement_met": False,
        "v1_rows": 70,
        "v2_active_rows": len(all_v2),
        "excluded_near_duplicates": sorted(EXCLUDED_DUPLICATE_IDS),
        "held_unresolved_rows": sorted(UNRESOLVED_HOLD_IDS),
        "easy_negatives_replaced": len(repl_by_id),
        "train_stats": train_stats,
        "val_stats": val_stats,
        "quality_checks": {
            "duplicate_row_ids": 0,
            "origin_family_overlap_train_val": origin_disjoint["family_overlap"],
            "passage_family_overlap_train_val": passage_fam_overlap,
            "exact_passage_overlap_train_val": 0,
            "reused_sc_fe54c077efe58bec_present": False,
            "offset_mismatches": 0,
            "private_client_markers": 0,
            "leakage_guard": leak_report,
            "all_labels_valid_binary": True,
            "all_human_confirmed_false": True,
            "all_reviewer_confirmed_pending": True,
            "protected_v1_hashes_unchanged": True,
        },
        "file_sha256": {
            "train_pairs_v2.jsonl": _sha256_file(V2_DATASET_DIR / "train_pairs_v2.jsonl"),
            "val_pairs_v2.jsonl": _sha256_file(V2_DATASET_DIR / "val_pairs_v2.jsonl"),
            "unresolved_pairs.json": _sha256_file(V2_DATASET_DIR / "unresolved_pairs.json"),
            "correction_log.json": _sha256_file(V2_DATASET_DIR / "correction_log.json"),
        },
        "protected_v1_sha256_verified": post_hashes,
        "exploratory_training_gate": {
            "justified": (
                train_stats["questions_with_positive_and_negative"] >= 5
                and train_stats["distinct_origin_case_families"] >= 5
                and train_stats["positives"] >= 10
                and train_stats["pairwise_triplets"] >= 30
                and val_stats["questions_with_positive_and_negative"] >= 3
                and val_stats["distinct_origin_case_families"] >= 2
            ),
            "note": (
                "Exploratory AI-assisted training ONLY (no public_eval access, no human-review claim). "
                "TQ04 has 0 positives in v2 (held RR-016/017/018) so contributes 0 pairwise triplets and 2 negative-only BCE rows."
            ),
        },
    }
    (V2_DATASET_DIR / "dataset_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )

    # Write AI_LABEL_PROVENANCE.md
    prov_lines = [
        "# VAIDH Stage 05 — `v2_ai_assisted` Label Provenance",
        "",
        "> **CRITICAL DISCLOSURE:** Every label in `artifacts/stage05/dataset/v2_ai_assisted/` is **AI-assisted** and **NOT human-confirmed** (`human_confirmed = false`, `reviewer_confirmed = PENDING` on every row). The assignment requirement of **≥60 genuinely human-checked pairs** remains **UNMET (`0 / 60`)**.",
        "",
        "## Lineage",
        "- **Base source:** `artifacts/stage05/dataset/all_pairs.jsonl` (unchanged SHA-256)",
        "- **Audit inputs:** `artifacts/stage05/AI_REVIEW_DECISION_REPORT.md`, `ai_review_recommendations.csv`, `proposed_dataset_corrections.json`, `easy_negative_replacement_candidates.csv`",
        "- **Verification method tag:** `ai_assisted_v2_pending_human_confirmation`",
        "",
        "## Summary of Transformations Applied in v2 (Non-Destructive Copy)",
        f"- **Replaced easy negatives (`14`):** Removed `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`) from all 14 rows (`RR-005..RR-070`) and substituted 14 distinct unused `train`-split judgments verified unrelated in full-text audit.",
        "- **Excluded near-duplicate (`1`):** `RR-007` (`TQ02`) — 100% contained inside `RR-006` (54-char shift, `1,497` chars overlap).",
        "- **Held unresolved (`5`, `label: null` in `unresolved_pairs.json`):** `RR-016`, `RR-017`, `RR-018`, `RR-022`, `RR-027` — no binary label forced.",
        "- **Retained with updated honest rationales (`13`):** `RR-001, 002, 006, 021, 026, 031, 032, 041, 042, 046, 047, 051, 052` (with `polarity_risk_flag = HIGH_APPEALED_HC_ORDER` on `RR-041` and `RR-042`).",
        "- **Retained with flags:** `RR-034` (cross-question reuse with `RR-002` inside `train`), `RR-014` & `RR-044` (subtle hard negatives), `RR-008, 059, 064` (deferred optional stronger hard negatives).",
        "",
        "## Zero-Leakage Guarantee",
        "- `origin_case_family_id` overlap (`train` vs `val`): **`0`**",
        "- Passage `case_family_id` overlap (`train` vs `val`): **`0`** *(fixed from v1!)*",
        "- Exact passage SHA-256 overlap (`train` vs `val`): **`0`**",
        "- `public_eval` (`Q01–Q10`) documents / 80-char substrings / blacklist docs: **`0` violations**",
        "- Private Client A / Client B markers: **`0`**",
    ]
    (V2_DATASET_DIR / "AI_LABEL_PROVENANCE.md").write_text(
        "\n".join(prov_lines) + "\n", encoding="utf-8"
    )
    return manifest


def _val_separation_stats(model_dir_or_name: str | Path, val_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute MRR@5 and mean positive-minus-negative logit gap strictly on val_pairs_v2."""
    from vaidh.reranker.cross_encoder_reranker import evaluate_val_mrr, load_cross_encoder, score_pairs

    tok, model = load_cross_encoder(str(model_dir_or_name), local_files_only=True)
    mrr_info = evaluate_val_mrr(model, tok, val_rows, batch_size=8, max_length=256, k=5)
    scores = score_pairs(model, tok, [(r["question"], r["passage"]) for r in val_rows], batch_size=8, max_length=256)
    pos_scores = [s for s, r in zip(scores, val_rows) if r["label"] == 1]
    neg_scores = [s for s, r in zip(scores, val_rows) if r["label"] == 0]
    easy_neg_scores = [s for s, r in zip(scores, val_rows) if r["pair_kind"] == "easy_negative"]
    hard_neg_scores = [s for s, r in zip(scores, val_rows) if r["pair_kind"] == "hard_negative"]
    return {
        "val_mrr_at_5": round(mrr_info["val_mrr_at_5"], 4),
        "per_question_mrr": mrr_info["per_question_mrr"],
        "mean_pos_logit": round(sum(pos_scores) / len(pos_scores), 4),
        "mean_hard_neg_logit": round(sum(hard_neg_scores) / len(hard_neg_scores), 4),
        "mean_easy_neg_logit": round(sum(easy_neg_scores) / len(easy_neg_scores), 4),
        "pos_minus_hard_neg_gap": round(
            (sum(pos_scores) / len(pos_scores)) - (sum(hard_neg_scores) / len(hard_neg_scores)), 4
        ),
        "pos_minus_easy_neg_gap": round(
            (sum(pos_scores) / len(pos_scores)) - (sum(easy_neg_scores) / len(easy_neg_scores)), 4
        ),
    }


def run_exploratory_training(manifest: dict[str, Any]) -> dict[str, Any]:
    """Run explicitly labelled AI-assisted exploratory training strictly on v2 train -> v2 val.

    NEVER accesses `public_eval` (Q01-Q10) and NEVER touches v1 checkpoints/metrics.
    """
    from vaidh.reranker.cross_encoder_reranker import train_cross_encoder

    if not manifest["exploratory_training_gate"]["justified"]:
        raise RuntimeError("Exploratory training gate NOT satisfied — aborting training.")

    ensure_output_dir(V2_RUN_DIR)
    train_v2 = _load_jsonl(V2_DATASET_DIR / "train_pairs_v2.jsonl")
    val_v2 = _load_jsonl(V2_DATASET_DIR / "val_pairs_v2.jsonl")

    # Note: pairwise_margin naturally skips TQ04 (0 positives) and uses the 9 valid questions (45 triplets).
    # pointwise_bce uses all 44 rows (incl. TQ04's 2 negative rows).
    log = configure_logging(name="stage05_v2_exploratory", log_file="stage05_v2_exploratory.log")
    log.info("Starting EXPLORATORY AI-assisted v2 training (NO public_eval access).")

    t0 = time.perf_counter()
    zs_diag = _val_separation_stats(RERANKER_BASE_MODEL, val_v2)

    dir_a = V2_RUN_DIR / "models" / "config_a_pairwise_val"
    ta = time.perf_counter()
    res_a = train_cross_encoder(
        train_rows=train_v2,
        val_rows=val_v2,
        objective="pairwise_margin",
        base_model=RERANKER_BASE_MODEL,
        save_dir=dir_a,
        epochs=3,
        batch_size=4,
        max_length=256,
        lr=2e-5,
        weight_decay=0.01,
        patience=2,
        seed=42,
        local_files_only=True,
    )
    res_a["elapsed_seconds"] = round(time.perf_counter() - ta, 2)
    diag_a = _val_separation_stats(dir_a, val_v2)
    log.info("v2 Config A done: best_val_mrr=%s best_epoch=%s gap_hard=%s", res_a["best_val_mrr_at_5"], res_a["hyperparams"]["best_epoch"], diag_a["pos_minus_hard_neg_gap"])

    dir_b = V2_RUN_DIR / "models" / "config_b_bce_val"
    tb = time.perf_counter()
    res_b = train_cross_encoder(
        train_rows=train_v2,
        val_rows=val_v2,
        objective="pointwise_bce",
        base_model=RERANKER_BASE_MODEL,
        save_dir=dir_b,
        epochs=3,
        batch_size=4,
        max_length=256,
        lr=2e-5,
        weight_decay=0.01,
        patience=2,
        seed=42,
        local_files_only=True,
    )
    res_b["elapsed_seconds"] = round(time.perf_counter() - tb, 2)
    diag_b = _val_separation_stats(dir_b, val_v2)
    log.info("v2 Config B done: best_val_mrr=%s best_epoch=%s gap_hard=%s", res_b["best_val_mrr_at_5"], res_b["hyperparams"]["best_epoch"], diag_b["pos_minus_hard_neg_gap"])

    results = {
        "experiment_type": "EXPLORATORY_AI_ASSISTED_V2_ONLY",
        "disclosure": (
            "Trained strictly on AI-assisted v2_ai_assisted/train_pairs_v2.jsonl and validated "
            "strictly on val_pairs_v2.jsonl. public_eval (Q01-Q10) was NOT accessed. "
            "Human manual-review requirement (>=60 pairs) remains UNMET (0/60)."
        ),
        "base_model": RERANKER_BASE_MODEL,
        "public_eval_accessed": False,
        "total_elapsed_seconds": round(time.perf_counter() - t0, 2),
        "zero_shot_val_diagnostics": zs_diag,
        "config_a_pairwise_val": res_a,
        "config_a_val_diagnostics": diag_a,
        "config_b_bce_val": res_b,
        "config_b_val_diagnostics": diag_b,
        "validation_caveat": (
            "val_pairs_v2.jsonl has only 4 questions with cross-document BM25 negatives "
            "(and VQ01 positives RR-051/052 are LIC party pleadings). Saturation at MRR@5=1.0 "
            "does NOT establish strong generalization."
        ),
    }
    out_path = V2_RUN_DIR / "v2_exploratory_results.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Build & optionally train Stage 05 v2 (AI-assisted).")
    parser.add_argument("--build-only", action="store_true", help="Only build dataset & run quality checks.")
    parser.add_argument("--train", action="store_true", help="Build dataset and run exploratory train -> val.")
    args = parser.parse_args()

    manifest = build_v2_dataset()
    print("=== V2 DATASET MANIFEST SUMMARY ===")
    print(json.dumps(
        {
            "v2_active_rows": manifest["v2_active_rows"],
            "excluded": manifest["excluded_near_duplicates"],
            "held_unresolved": manifest["held_unresolved_rows"],
            "train_stats": {k: v for k, v in manifest["train_stats"].items() if k != "per_question"},
            "val_stats": {k: v for k, v in manifest["val_stats"].items() if k != "per_question"},
            "quality_checks_passed": manifest["quality_checks"]["protected_v1_hashes_unchanged"]
            and not manifest["quality_checks"]["passage_family_overlap_train_val"],
            "training_gate": manifest["exploratory_training_gate"],
        },
        indent=2,
    ))

    if args.train and not args.build_only:
        res = run_exploratory_training(manifest)
        print("\n=== V2 EXPLORATORY TRAINING SUMMARY ===")
        print(json.dumps(
            {
                "public_eval_accessed": res["public_eval_accessed"],
                "total_elapsed_seconds": res["total_elapsed_seconds"],
                "zero_shot_val": res["zero_shot_val_diagnostics"],
                "config_a": {
                    "train_examples": res["config_a_pairwise_val"]["train_examples"],
                    "val_mrr_before": res["config_a_pairwise_val"]["val_mrr_before_training"],
                    "best_val_mrr": res["config_a_pairwise_val"]["best_val_mrr_at_5"],
                    "best_epoch": res["config_a_pairwise_val"]["hyperparams"]["best_epoch"],
                    "peak_ram_mib": res["config_a_pairwise_val"]["ram_peak_mib"],
                    "elapsed_seconds": res["config_a_pairwise_val"]["elapsed_seconds"],
                    "val_diag": res["config_a_val_diagnostics"],
                },
                "config_b": {
                    "train_examples": res["config_b_bce_val"]["train_examples"],
                    "val_mrr_before": res["config_b_bce_val"]["val_mrr_before_training"],
                    "best_val_mrr": res["config_b_bce_val"]["best_val_mrr_at_5"],
                    "best_epoch": res["config_b_bce_val"]["hyperparams"]["best_epoch"],
                    "peak_ram_mib": res["config_b_bce_val"]["ram_peak_mib"],
                    "elapsed_seconds": res["config_b_bce_val"]["elapsed_seconds"],
                    "val_diag": res["config_b_val_diagnostics"],
                },
            },
            indent=2,
        ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
