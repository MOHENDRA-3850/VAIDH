"""Final Stage 05 v3 (Human-Reviewed) Training, Controlled Ablations & Frozen Q01-Q10 Eval.

Uses ONLY the verified human-reviewed dataset in `artifacts/stage05/dataset/v3_human_reviewed/`
(65 active pairs: 49 train + 16 val; 0 train/val family overlap; 0 exact passage overlap).

Controlled experiments (seed=42, identical val_pairs_v3.jsonl, NO public_eval access during training):
  - Reference: Pretrained Zero-Shot (`cross-encoder/ms-marco-MiniLM-L-6-v2`)
  - Run A (`config_a_pairwise_full49`): `pairwise_margin` on all 49 human-reviewed train rows (49 triplets)
  - Run B (`config_b_bce_full49`): `pointwise_bce` on all 49 human-reviewed train rows (objective ablation)
  - Run C (`config_c_pairwise_no_shortcut39`): `pairwise_margin` on 39 train rows excluding 10 reused
    `sc-fe54c077efe58bec` easy negatives (34 triplets; train-side shortcut ablation)

Model selection rule (STRICTLY on `val_pairs_v3.jsonl`, frozen BEFORE Q01-Q10 evaluation):
  - Primary: highest `val_mrr_at_5`
  - Tie-breaker: largest `pos_minus_neg_gap` (`mean_pos_logit - mean_neg_logit`) on `val_pairs_v3.jsonl`

Frozen public evaluation (Q01-Q10):
  - Identical frozen Stage 03 top-20 Hybrid pools (`hybrid_candidate_pools_q01_q10.jsonl`)
  - Compares ONLY: `hybrid_baseline` vs `pretrained_zero_shot` vs `<selected_frozen_v3>`
  - Never tunes on public_eval and never modifies any protected artifact.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
import faiss  # noqa: E402, F401

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from configs.settings import ARTIFACTS_DIR, RERANKER_BASE_MODEL, set_global_seed
from vaidh.reranker.cross_encoder_reranker import (
    evaluate_val_mrr,
    load_cross_encoder,
    score_pairs,
    train_cross_encoder,
)
from vaidh.reranker.reranker_evaluator import evaluate_models_on_frozen_pools
from vaidh.utils.logging_config import configure_logging
from vaidh.utils.paths import ensure_output_dir

STAGE03_POOLS = ARTIFACTS_DIR / "stage03" / "hybrid_candidate_pools_q01_q10.jsonl"
V3_DATA_DIR = ARTIFACTS_DIR / "stage05" / "dataset" / "v3_human_reviewed"
V3_RUN_DIR = ARTIFACTS_DIR / "stage05" / "v3_human_reviewed"
MODELS_DIR = V3_RUN_DIR / "models"
REUSED_EASY_NEG_DOC = "sc-fe54c077efe58bec"

PROTECTED_PATHS = (
    "artifacts/stage03/hybrid_candidate_pools_q01_q10.jsonl",
    "artifacts/stage04/graph_statistics.json",
    "artifacts/stage05/dataset/manual_review_sheet.csv",
    "artifacts/stage05/dataset/manual_review_working_copy.csv",
    "artifacts/stage05/dataset/all_pairs.jsonl",
    "artifacts/stage05/dataset/train_pairs.jsonl",
    "artifacts/stage05/dataset/val_pairs.jsonl",
    "artifacts/stage05/ablation_results.json",
    "artifacts/stage05/reranker_metrics.json",
    "artifacts/stage05/dataset/v2_ai_assisted/dataset_manifest.json",
    "artifacts/stage05/v2_ai_assisted/v2_exploratory_results.json",
    "artifacts/stage05/dataset/v3_human_reviewed/train_pairs_v3.jsonl",
    "artifacts/stage05/dataset/v3_human_reviewed/val_pairs_v3.jsonl",
    "artifacts/stage05/dataset/v3_human_reviewed/dataset_manifest.json",
)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def _eval_val_diagnostics(model_path_or_name: str | Path, val_rows: list[dict[str, Any]]) -> dict[str, Any]:
    tok, model = load_cross_encoder(str(model_path_or_name), local_files_only=True)
    mrr_info = evaluate_val_mrr(model, tok, val_rows, batch_size=8, max_length=256, k=5)
    scores = score_pairs(
        model,
        tok,
        [(r["question"], r["passage"]) for r in val_rows],
        batch_size=8,
        max_length=256,
    )
    pos_scores = [s for s, r in zip(scores, val_rows) if r["label"] == 1]
    neg_scores = [s for s, r in zip(scores, val_rows) if r["label"] == 0]
    mean_pos = sum(pos_scores) / len(pos_scores)
    mean_neg = sum(neg_scores) / len(neg_scores)
    return {
        "val_mrr_at_5": round(mrr_info["val_mrr_at_5"], 4),
        "per_question_mrr": mrr_info["per_question_mrr"],
        "mean_pos_logit": round(mean_pos, 4),
        "mean_hard_neg_logit": round(mean_neg, 4),  # All 8 val negatives are hard_negative in v3!
        "pos_minus_neg_gap": round(mean_pos - mean_neg, 4),
        "min_pos_logit": round(min(pos_scores), 4),
        "max_neg_logit": round(max(neg_scores), 4),
        "pairwise_accuracy_on_val": round(
            sum(
                1
                for qid in sorted({r["question_id"] for r in val_rows})
                for sp, rp in zip(scores, val_rows)
                if rp["question_id"] == qid and rp["label"] == 1
                for sn, rn in zip(scores, val_rows)
                if rn["question_id"] == qid and rn["label"] == 0 and sp > sn
            )
            / max(
                1,
                sum(
                    1
                    for qid in sorted({r["question_id"] for r in val_rows})
                    for rp in val_rows
                    if rp["question_id"] == qid and rp["label"] == 1
                    for rn in val_rows
                    if rn["question_id"] == qid and rn["label"] == 0
                ),
            ),
            4,
        ),
    }


def main() -> int:
    log = configure_logging(name="stage05_v3_final", log_file="stage05_v3_final.log")
    ensure_output_dir(MODELS_DIR)

    # Snapshot all protected SHA-256 hashes before starting
    pre_hashes = {rel: _sha256_file(PROJECT_ROOT / rel) for rel in PROTECTED_PATHS}

    manifest = json.loads((V3_DATA_DIR / "dataset_manifest.json").read_text(encoding="utf-8"))
    assert manifest["manual_review_requirement_met"] is True
    assert manifest["active_human_confirmed_in_v3"] >= 60

    train_full49 = _load_jsonl(V3_DATA_DIR / "train_pairs_v3.jsonl")
    train_no_shortcut39 = [r for r in train_full49 if r["document_id"] != REUSED_EASY_NEG_DOC]
    val_v3 = _load_jsonl(V3_DATA_DIR / "val_pairs_v3.jsonl")
    assert len(train_full49) == 49
    assert len(train_no_shortcut39) == 39
    assert len(val_v3) == 16

    log.info("Stage 05 v3 final training started: train_full=%d, train_no_shortcut=%d, val=%d", len(train_full49), len(train_no_shortcut39), len(val_v3))
    t_total = time.perf_counter()

    # 1. Pretrained Zero-Shot Baseline on val_pairs_v3.jsonl
    zs_val = _eval_val_diagnostics(RERANKER_BASE_MODEL, val_v3)
    log.info("Zero-shot val_pairs_v3: MRR@5=%s gap=%s pw_acc=%s", zs_val["val_mrr_at_5"], zs_val["pos_minus_neg_gap"], zs_val["pairwise_accuracy_on_val"])

    # 2. Controlled Training & Ablations (identical seed, lr, batch_size, max_length, epochs, patience)
    common_hp = {
        "base_model": RERANKER_BASE_MODEL,
        "epochs": 3,
        "batch_size": 4,
        "lr": 2e-5,
        "weight_decay": 0.01,
        "max_length": 256,
        "patience": 2,
        "seed": 42,
        "local_files_only": True,
    }

    runs_spec = [
        ("config_a_pairwise_full49", train_full49, "pairwise_margin", "Full 49 human-reviewed train rows; pairwise margin loss"),
        ("config_b_bce_full49", train_full49, "pointwise_bce", "Objective ablation: same 49 human-reviewed train rows; pointwise BCE loss"),
        ("config_c_pairwise_no_shortcut39", train_no_shortcut39, "pairwise_margin", "Shortcut ablation: 39 train rows (excludes 10 reused sc-fe54c077efe58bec easy negatives); pairwise margin loss"),
    ]

    ablation_records: dict[str, Any] = {}
    for run_name, tr_rows, obj, desc in runs_spec:
        set_global_seed(42)
        save_dir = MODELS_DIR / run_name
        t0 = time.perf_counter()
        meta = train_cross_encoder(
            train_rows=tr_rows,
            val_rows=val_v3,
            objective=obj,
            save_dir=save_dir,
            **common_hp,
        )
        elapsed = round(time.perf_counter() - t0, 2)
        val_diag = _eval_val_diagnostics(save_dir, val_v3)
        ablation_records[run_name] = {
            "description": desc,
            "checkpoint_dir": str(save_dir),
            "elapsed_seconds": elapsed,
            "training_metadata": meta,
            "val_diagnostics": val_diag,
        }
        log.info(
            "%s done (%.1fs): ex=%d best_ep=%d val_mrr=%.4f gap=%.4f pw_acc=%.4f peak_ram=%.1f MiB",
            run_name,
            elapsed,
            meta["train_examples"],
            meta["hyperparams"]["best_epoch"],
            val_diag["val_mrr_at_5"],
            val_diag["pos_minus_neg_gap"],
            val_diag["pairwise_accuracy_on_val"],
            meta["ram_peak_mib"],
        )

    # Save ablation results BEFORE model selection / public_eval
    ablation_out = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_version": "v3_human_reviewed",
        "human_confirmed_active_pairs": 65,
        "manual_review_requirement_met": True,
        "base_model": RERANKER_BASE_MODEL,
        "common_hyperparams": common_hp,
        "public_eval_accessed_during_training_or_selection": False,
        "zero_shot_val_diagnostics": zs_val,
        "runs": ablation_records,
    }
    (V3_RUN_DIR / "ablation_results_v3.json").write_text(
        json.dumps(ablation_out, indent=2), encoding="utf-8"
    )

    # 3. Deterministic Model Selection & Freeze (STRICTLY on val_pairs_v3.jsonl!)
    ranked_candidates = sorted(
        ablation_records.items(),
        key=lambda kv: (
            -kv[1]["val_diagnostics"]["val_mrr_at_5"],
            -kv[1]["val_diagnostics"]["pairwise_accuracy_on_val"],
            -kv[1]["val_diagnostics"]["pos_minus_neg_gap"],
            kv[0],
        ),
    )
    selected_name, selected_rec = ranked_candidates[0]
    selection_doc = {
        "frozen_utc": datetime.now(timezone.utc).isoformat(),
        "selection_criterion": "Primary: val_mrr_at_5 DESC; Tie-breaker 1: val pairwise_accuracy DESC; Tie-breaker 2: val pos_minus_neg_gap DESC (NEVER public_eval).",
        "selected_model_name": selected_name,
        "selected_checkpoint_dir": selected_rec["checkpoint_dir"],
        "selected_val_diagnostics": selected_rec["val_diagnostics"],
        "zero_shot_val_diagnostics": zs_val,
        "note_vs_zero_shot": (
            "SELECTED_BEATS_OR_TIES_ZERO_SHOT_ON_VAL_GAP"
            if selected_rec["val_diagnostics"]["pos_minus_neg_gap"] >= zs_val["pos_minus_neg_gap"]
            else "NOTE_ZERO_SHOT_HAD_LARGER_VAL_LOGIT_GAP_THAN_ALL_FINE_TUNED_RUNS"
        ),
        "ranking_order_on_val": [
            {
                "run": nm,
                "val_mrr_at_5": r["val_diagnostics"]["val_mrr_at_5"],
                "pairwise_accuracy_on_val": r["val_diagnostics"]["pairwise_accuracy_on_val"],
                "pos_minus_neg_gap": r["val_diagnostics"]["pos_minus_neg_gap"],
            }
            for nm, r in ranked_candidates
        ],
        "public_eval_accessed_before_freeze": False,
    }
    (V3_RUN_DIR / "selection_and_freeze.json").write_text(
        json.dumps(selection_doc, indent=2), encoding="utf-8"
    )
    log.info("FROZEN selected model strictly from val_pairs_v3: %s (%s)", selected_name, selection_doc["note_vs_zero_shot"])

    # 4. Frozen Public Evaluation (Q01-Q10) on identical Stage 03 Hybrid top-20 pools
    eval_results = evaluate_models_on_frozen_pools(
        pools_path=STAGE03_POOLS,
        model_specs=[
            ("pretrained_zero_shot", RERANKER_BASE_MODEL),
            (f"frozen_v3_{selected_name}", selected_rec["checkpoint_dir"]),
        ],
        local_files_only=True,
    )
    eval_results["evaluation_metadata"] = {
        "evaluated_utc": datetime.now(timezone.utc).isoformat(),
        "pools_path": str(STAGE03_POOLS),
        "pools_sha256": _sha256_file(STAGE03_POOLS),
        "selected_model_name": selected_name,
        "dataset_version": "v3_human_reviewed",
        "human_confirmed_active_pairs": 65,
        "tuned_on_public_eval": False,
        "total_pipeline_elapsed_seconds": round(time.perf_counter() - t_total, 2),
    }
    (V3_RUN_DIR / "public_eval_metrics_v3.json").write_text(
        json.dumps(eval_results, indent=2), encoding="utf-8"
    )

    # 5. Verify ALL 14 protected files unchanged!
    post_hashes = {rel: _sha256_file(PROJECT_ROOT / rel) for rel in PROTECTED_PATHS}
    assert pre_hashes == post_hashes, "Protected artifact hash changed during Stage 05 v3 run!"

    summary = {
        "total_elapsed_seconds": eval_results["evaluation_metadata"]["total_pipeline_elapsed_seconds"],
        "zero_shot_val": zs_val,
        "ablation_val": {
            nm: {
                "train_examples": r["training_metadata"]["train_examples"],
                "best_epoch": r["training_metadata"]["hyperparams"]["best_epoch"],
                "peak_ram_mib": r["training_metadata"]["ram_peak_mib"],
                "elapsed_seconds": r["elapsed_seconds"],
                **r["val_diagnostics"],
            }
            for nm, r in ablation_records.items()
        },
        "selected_model": selected_name,
        "note_vs_zero_shot": selection_doc["note_vs_zero_shot"],
        "public_eval_aggregate": eval_results["aggregate_metrics"],
        "protected_artifacts_verified_unchanged": len(post_hashes),
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
