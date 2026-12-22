"""Stage 05 runner: Task 3 supervised cross-encoder reranker, ablation & frozen Q01-Q10 eval.

Strict scientific protocol:
1. Build 70-pair dataset (14 distinct questions, 14 safe `train` case families:
   10 train families / 50 pairs + 4 val families / 20 pairs) with hard negatives.
   Export `manual_review_sheet.csv` explicitly labeled `ai_source_reviewed_pending_human_confirmation`.
2. Enforce strict anti-leakage guard (excludes dev, public_eval, shared_public_reference,
   `sc-a2ed0c333c005b26`, `sc-74f1b1c23655d62b`, and any 80-char normalized ref substring).
3. Run controlled single-factor ablation on `train` -> `val` MRR@5 ONLY:
     - Config A: `pairwise_margin` (MarginRankingLoss, margin=1.0)
     - Config B: `pointwise_bce`   (BCEWithLogitsLoss)
   Identical architecture (`cross-encoder/ms-marco-MiniLM-L-6-v2`), seed, lr, batch_size, epochs.
4. Select preferred config strictly by validation MRR@5 (NEVER public_eval!).
5. Freeze both trained ablation checkpoints (and also evaluate full-weight-retrained
   preferred? No: follow PDF p.5 literally — retrain BOTH Config A and Config B on all
   train-family pairs using each run's val-selected best epoch, freeze BOTH before Q01-Q10!).
6. Evaluate identical Stage 03 frozen top-20 Hybrid pools for Q01-Q10:
     Hybrid Baseline vs Pretrained Zero-Shot vs Frozen Config A vs Frozen Config B.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
import faiss  # noqa: E402, F401

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from configs.settings import ARTIFACTS_DIR, RERANKER_BASE_MODEL, set_global_seed
from vaidh.reranker.cross_encoder_reranker import train_cross_encoder
from vaidh.reranker.dataset_builder import build_reranker_dataset
from vaidh.reranker.reranker_evaluator import evaluate_models_on_frozen_pools
from vaidh.retrieval.corpus_loader import load_full_corpus
from vaidh.retrieval.retrieval_chunker import RetrievalChunk
from vaidh.utils.logging_config import configure_logging
from vaidh.utils.paths import ensure_output_dir

STAGE03_DIR = ARTIFACTS_DIR / "stage03"
STAGE05_DIR = ARTIFACTS_DIR / "stage05"


def _load_stage03_chunks() -> list[RetrievalChunk]:
    path = STAGE03_DIR / "retrieval_chunks.jsonl"
    rows = [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return [
        RetrievalChunk(
            chunk_id=r["chunk_id"],
            document_id=r["document_id"],
            case_family_id=r["case_family_id"],
            document_type=r["document_type"],
            title=r["title"],
            court=r["court"],
            decision_date=r["decision_date"],
            year=r["year"],
            split=r["split"],
            scope=r["scope"],
            matter_id=r["matter_id"],
            chunk_index=r["chunk_index"],
            offset_start=r["offset_start"],
            offset_end=r["offset_end"],
            text=r["text"],
            word_count=r["word_count"],
            doc_text_sha256=r["doc_text_sha256"],
            page_numbers=tuple(r["page_numbers"]),
        )
        for r in rows
    ]


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def run_stage05(out_dir: Path = STAGE05_DIR) -> dict[str, Any]:
    set_global_seed(42)
    logger = configure_logging("stage05")
    ensure_output_dir(out_dir)
    t0 = time.perf_counter()

    # 1. Load read-only corpus & Stage 03 chunks (never modifies Stage 03!)
    documents, _ = load_full_corpus(strict_verify=True)
    chunks = _load_stage03_chunks()

    # 2. Curate 70-pair safe train/val dataset + manual_review_sheet.csv
    ds_dir = out_dir / "dataset"
    ds_summary = build_reranker_dataset(documents=documents, all_chunks=chunks, out_dir=ds_dir)
    logger.info(
        f"Dataset built: {ds_summary['total_pairs']} pairs "
        f"({ds_summary['train_pairs']} train / {ds_summary['val_pairs']} val), "
        f"{ds_summary['distinct_questions']} questions, "
        f"{ds_summary['distinct_origin_case_families']} families, "
        f"{ds_summary['hard_negative_pairs']} hard negatives. "
        f"Verification status: {ds_summary['verification_status']}."
    )

    train_rows = _load_jsonl(ds_dir / "train_pairs.jsonl")
    val_rows = _load_jsonl(ds_dir / "val_pairs.jsonl")
    all_rows = _load_jsonl(ds_dir / "all_pairs.jsonl")

    # 3. Controlled single-factor ablation (train -> val MRR@5 ONLY)
    common_hp = {
        "base_model": RERANKER_BASE_MODEL,
        "epochs": 4,
        "batch_size": 4,
        "lr": 2e-5,
        "weight_decay": 0.01,
        "max_length": 256,
        "seed": 42,
        "patience": 2,
        "local_files_only": True,
    }

    logger.info("Training Ablation Config A (pairwise_margin loss)...")
    t_a = time.perf_counter()
    meta_a_val = train_cross_encoder(
        train_rows=train_rows,
        val_rows=val_rows,
        objective="pairwise_margin",
        save_dir=out_dir / "models" / "ablation_a_pairwise_val",
        **common_hp,
    )
    meta_a_val["elapsed_sec"] = round(time.perf_counter() - t_a, 2)
    logger.info(
        f"Config A val done in {meta_a_val['elapsed_sec']}s: "
        f"val_mrr_before={meta_a_val['val_mrr_before_training']}, "
        f"best_val_mrr={meta_a_val['best_val_mrr_at_5']} (epoch {meta_a_val['hyperparams']['best_epoch']})."
    )

    logger.info("Training Ablation Config B (pointwise_bce loss)...")
    t_b = time.perf_counter()
    meta_b_val = train_cross_encoder(
        train_rows=train_rows,
        val_rows=val_rows,
        objective="pointwise_bce",
        save_dir=out_dir / "models" / "ablation_b_bce_val",
        **common_hp,
    )
    meta_b_val["elapsed_sec"] = round(time.perf_counter() - t_b, 2)
    logger.info(
        f"Config B val done in {meta_b_val['elapsed_sec']}s: "
        f"val_mrr_before={meta_b_val['val_mrr_before_training']}, "
        f"best_val_mrr={meta_b_val['best_val_mrr_at_5']} (epoch {meta_b_val['hyperparams']['best_epoch']})."
    )

    # Select winner strictly on validation MRR@5 (never public_eval!)
    if meta_a_val["best_val_mrr_at_5"] >= meta_b_val["best_val_mrr_at_5"]:
        selected_config = "config_a_pairwise_margin"
    else:
        selected_config = "config_b_pointwise_bce"

    # 4. Retrain BOTH configurations on all safe training-family pairs (train + val families,
    #    ZERO public_eval!) using each run's val-selected epoch count, then FREEZE both!
    frozen_a_dir = out_dir / "models" / "frozen_config_a_pairwise"
    frozen_b_dir = out_dir / "models" / "frozen_config_b_bce"

    logger.info("Retraining & freezing Config A on all 70 safe train-corpus pairs...")
    meta_a_frozen = train_cross_encoder(
        train_rows=all_rows,
        val_rows=None,
        objective="pairwise_margin",
        save_dir=frozen_a_dir,
        base_model=RERANKER_BASE_MODEL,
        epochs=max(1, meta_a_val["hyperparams"]["best_epoch"]),
        batch_size=4,
        lr=2e-5,
        weight_decay=0.01,
        max_length=256,
        seed=42,
        patience=2,
        local_files_only=True,
    )

    logger.info("Retraining & freezing Config B on all 70 safe train-corpus pairs...")
    meta_b_frozen = train_cross_encoder(
        train_rows=all_rows,
        val_rows=None,
        objective="pointwise_bce",
        save_dir=frozen_b_dir,
        base_model=RERANKER_BASE_MODEL,
        epochs=max(1, meta_b_val["hyperparams"]["best_epoch"]),
        batch_size=4,
        lr=2e-5,
        weight_decay=0.01,
        max_length=256,
        seed=42,
        patience=2,
        local_files_only=True,
    )

    ablation_summary = {
        "changed_factor": "training_objective (pairwise_margin_loss vs pointwise_bce_loss)",
        "fixed_factors": {
            "base_model": RERANKER_BASE_MODEL,
            "training_mode": "full_weight_fine_tuning",
            "learning_rate": 2e-5,
            "batch_size": 4,
            "max_length": 256,
            "seed": 42,
            "weight_decay": 0.01,
            "dataset": "train_pairs.jsonl (50) -> val_pairs.jsonl (20)",
        },
        "selection_criterion": "family-held-out validation MRR@5 (public_eval NEVER used for selection)",
        "selected_config": selected_config,
        "reference_method_paper": "Nogueira & Cho (2019) Passage Re-ranking with BERT; Burges et al. (2005) RankNet pairwise ranking.",
        "config_a_pairwise_val": meta_a_val,
        "config_b_bce_val": meta_b_val,
        "config_a_frozen": meta_a_frozen,
        "config_b_frozen": meta_b_frozen,
    }
    (out_dir / "ablation_results.json").write_text(
        json.dumps(ablation_summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # 5. Final frozen evaluation on IDENTICAL Stage 03 top-20 Hybrid pools (Q01-Q10)
    logger.info("Evaluating frozen models on identical Stage 03 top-20 Hybrid pools (Q01-Q10)...")
    eval_report = evaluate_models_on_frozen_pools(
        pools_path=STAGE03_DIR / "hybrid_candidate_pools_q01_q10.jsonl",
        model_specs=[
            ("pretrained_zero_shot", RERANKER_BASE_MODEL),
            ("config_a_pairwise_margin", frozen_a_dir),
            ("config_b_pointwise_bce", frozen_b_dir),
        ],
        local_files_only=True,
    )
    eval_report["selected_config_on_validation"] = selected_config
    eval_report["dataset_verification_status"] = ds_summary["verification_status"]
    eval_report["total_stage05_elapsed_sec"] = round(time.perf_counter() - t0, 2)

    (out_dir / "reranker_metrics.json").write_text(
        json.dumps(eval_report, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    logger.info(f"Stage 05 COMPLETE in {eval_report['total_stage05_elapsed_sec']}s!")
    logger.info(f"Aggregate metrics: {json.dumps(eval_report['aggregate_metrics'])}")
    return eval_report


if __name__ == "__main__":
    res = run_stage05()
    print("\n=== STAGE 05 AGGREGATE METRICS (Q01-Q10, FROZEN 20-POOLS) ===")
    print(json.dumps(res["aggregate_metrics"], indent=2))
    print("Selected on val MRR@5:", res["selected_config_on_validation"])
    print("Total elapsed (s):", res["total_stage05_elapsed_sec"])
