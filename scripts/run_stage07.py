"""Stage 07 runner: Task 4.2 Meeting Semantic-Role Audit, Fine-Tuning, Eval & Client A Minutes.

Produces under `artifacts/stage07/`:
  - dataset_audit.json
  - label_distribution.json
  - preprocessing_manifest.json
  - baseline_metrics.json
  - training_history.json
  - model_selection.json
  - public_eval_metrics.json
  - confusion_matrix.json
  - per_class_metrics.csv
  - structured_client_a_minutes.json
  - structured_client_a_minutes.md
  - models/finetuned_contextual/

Strictly preserves 80/10/10 splits. NEVER uses `public_eval` (incl. `matter-a-meeting`)
for training, hyperparameter tuning, or checkpoint selection! Enforces Client A ownership
on structured minutes.
"""

from __future__ import annotations

import argparse
import csv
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

from configs.settings import ARTIFACTS_DIR, set_global_seed
from vaidh.meeting_analysis.classifier import (
    DEFAULT_ENCODER_NAME,
    evaluate_predictions,
    load_contextual_classifier,
    predict_contextual,
    predict_tfidf,
    train_and_eval_tfidf_baseline,
    train_contextual_classifier,
)
from vaidh.meeting_analysis.dataset_audit import audit_meeting_dataset, load_label_schema
from vaidh.meeting_analysis.minutes_generator import generate_client_a_minutes, render_minutes_markdown
from vaidh.meeting_analysis.preprocessing import load_split_examples
from vaidh.security.access_control import AccessContext, AccessDeniedError, AccessGuard
from vaidh.storage.database import VaidhDatabase
from vaidh.utils.logging_config import configure_logging
from vaidh.utils.paths import ensure_output_dir, read_text_exact, resolve_data_path

STAGE07_DIR = ARTIFACTS_DIR / "stage07"
MODELS_DIR = STAGE07_DIR / "models"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Stage 07 Task 4.2 pipeline.")
    parser.add_argument("--base-model", default=DEFAULT_ENCODER_NAME)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--max-length", type=int, default=96)
    parser.add_argument("--lr", type=float, default=5e-5)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    log = configure_logging(name="stage07_meetings", log_file="stage07_meetings.log")
    ensure_output_dir(MODELS_DIR)
    set_global_seed(args.seed)
    t_total = time.perf_counter()

    # 1. Task 07-A: Dataset Audit
    audit = audit_meeting_dataset()
    assert audit["audit_passed"] is True, f"Meeting dataset audit failed: {audit}"
    (STAGE07_DIR / "dataset_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    (STAGE07_DIR / "label_distribution.json").write_text(
        json.dumps(audit["label_distribution_by_split"], indent=2), encoding="utf-8"
    )
    log.info("Dataset audit passed: meetings=%s spans=%s", audit["meeting_counts_by_split"], audit["span_counts_by_split"])

    # 2. Task 07-B: Contextual Preprocessing
    train_ex = load_split_examples("train", prev_window_chars=120, next_window_chars=100)
    dev_ex = load_split_examples("dev", prev_window_chars=120, next_window_chars=100)
    eval_ex = load_split_examples("public_eval", prev_window_chars=120, next_window_chars=100)
    assert len(train_ex) == 3893 and len(dev_ex) == 316 and len(eval_ex) == 337

    preproc_manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "prev_window_chars": 120,
        "next_window_chars": 100,
        "max_length": args.max_length,
        "input_template": "[speaker] <prev_context> [TARGET] <exact_span> [/TARGET] <next_context>",
        "excluded_fields": ["label", "origin", "original_turn_id", "split", "references"],
        "split_span_counts": {"train": len(train_ex), "dev": len(dev_ex), "public_eval": len(eval_ex)},
        "meeting_overlap": audit["meeting_overlap_between_splits"],
        "sample_input_train_0": train_ex[0].model_input_text,
    }
    (STAGE07_DIR / "preprocessing_manifest.json").write_text(json.dumps(preproc_manifest, indent=2), encoding="utf-8")

    # 3. Task 07-C: TF-IDF + LogisticRegression Baseline (fit train -> eval dev)
    tfidf_vec, tfidf_clf, tfidf_info = train_and_eval_tfidf_baseline(train_ex, dev_ex, seed=args.seed)
    log.info("TF-IDF baseline dev macro-F1=%.4f acc=%.4f", tfidf_info["dev_metrics"]["macro_f1"], tfidf_info["dev_metrics"]["accuracy"])

    # 4. Task 07-D: Fine-tune compact pretrained contextual encoder (train -> select strictly on dev!)
    ft_dir = MODELS_DIR / "finetuned_contextual"
    ft_meta = train_contextual_classifier(
        train_examples=train_ex,
        dev_examples=dev_ex,
        save_dir=ft_dir,
        base_model=args.base_model,
        epochs=args.epochs,
        batch_size=args.batch_size,
        lr=args.lr,
        max_length=args.max_length,
        seed=args.seed,
        use_class_weights=True,
        local_files_only=True,
    )
    log.info(
        "Contextual fine-tuning done (%.1fs): init_dev_f1=%.4f best_dev_f1=%.4f (ep %d) peak_ram=%.1f MiB",
        ft_meta["total_elapsed_seconds"],
        ft_meta["initial_dev_metrics"]["macro_f1"],
        ft_meta["best_dev_metrics"]["macro_f1"],
        ft_meta["hyperparams"]["best_epoch"],
        ft_meta["ram_peak_mib"],
    )

    (STAGE07_DIR / "baseline_metrics.json").write_text(
        json.dumps(
            {
                "tfidf_logistic_baseline_dev": tfidf_info,
                "initial_unfinetuned_contextual_dev": ft_meta["initial_dev_metrics"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (STAGE07_DIR / "training_history.json").write_text(
        json.dumps(
            {
                "base_model": args.base_model,
                "training_mode": ft_meta["training_mode"],
                "hyperparams": ft_meta["hyperparams"],
                "history": ft_meta["history"],
                "ram_start_mib": ft_meta["ram_start_mib"],
                "ram_peak_mib": ft_meta["ram_peak_mib"],
                "ram_end_mib": ft_meta["ram_end_mib"],
                "total_elapsed_seconds": ft_meta["total_elapsed_seconds"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # Model Selection strictly on DEV macro-F1 (freeze BEFORE public_eval!)
    dev_candidates = [
        ("finetuned_contextual", ft_meta["best_dev_metrics"]["macro_f1"], ft_meta["best_dev_metrics"]["accuracy"]),
        ("tfidf_logistic_baseline", tfidf_info["dev_metrics"]["macro_f1"], tfidf_info["dev_metrics"]["accuracy"]),
        ("initial_unfinetuned_contextual", ft_meta["initial_dev_metrics"]["macro_f1"], ft_meta["initial_dev_metrics"]["accuracy"]),
    ]
    dev_candidates.sort(key=lambda x: (-x[1], -x[2], x[0]))
    selected_name = dev_candidates[0][0]
    selection_doc = {
        "frozen_utc": datetime.now(timezone.utc).isoformat(),
        "selection_metric": "dev macro_f1 (12-class equal average, zero_division=0); NEVER public_eval",
        "selected_model": selected_name,
        "selected_checkpoint_dir": str(ft_dir) if selected_name == "finetuned_contextual" else None,
        "dev_ranking": [
            {"model": n, "dev_macro_f1": f1, "dev_accuracy": acc} for n, f1, acc in dev_candidates
        ],
        "public_eval_accessed_before_freeze": False,
    }
    (STAGE07_DIR / "model_selection.json").write_text(json.dumps(selection_doc, indent=2), encoding="utf-8")

    # 5. Task 07-E: Single Frozen Evaluation on the 10 public_eval meetings (337 spans)
    eval_gold = [ex.label_id for ex in eval_ex]
    tfidf_eval_preds = predict_tfidf(tfidf_vec, tfidf_clf, eval_ex)
    tfidf_eval_metrics = evaluate_predictions(eval_gold, tfidf_eval_preds)

    # Initial un-fine-tuned model with identical architecture/head/seed/context
    init_tok, init_model = load_contextual_classifier(args.base_model, seed=args.seed, local_files_only=True)
    init_eval_preds, _ = predict_contextual(init_model, init_tok, eval_ex, batch_size=32, max_length=args.max_length)
    init_eval_metrics = evaluate_predictions(eval_gold, init_eval_preds)
    del init_model, init_tok

    # Fine-tuned contextual checkpoint
    ft_tok, ft_model = load_contextual_classifier(ft_dir, seed=args.seed, local_files_only=True)
    ft_eval_preds, ft_eval_confs = predict_contextual(ft_model, ft_tok, eval_ex, batch_size=32, max_length=args.max_length)
    ft_eval_metrics = evaluate_predictions(eval_gold, ft_eval_preds)

    pub_eval_doc = {
        "evaluated_utc": datetime.now(timezone.utc).isoformat(),
        "public_eval_meetings": 10,
        "public_eval_spans": len(eval_ex),
        "tuned_on_public_eval": False,
        "selected_model_on_dev": selected_name,
        "models": {
            "tfidf_logistic_baseline": tfidf_eval_metrics,
            "initial_unfinetuned_contextual": init_eval_metrics,
            "finetuned_contextual": ft_eval_metrics,
        },
    }
    (STAGE07_DIR / "public_eval_metrics.json").write_text(json.dumps(pub_eval_doc, indent=2), encoding="utf-8")

    # Confusion matrix & per_class_metrics.csv for fine-tuned contextual model
    (STAGE07_DIR / "confusion_matrix.json").write_text(
        json.dumps(
            {
                "model": "finetuned_contextual",
                "labels": ft_eval_metrics["confusion_matrix_labels"],
                "matrix_rows_gold_cols_pred": ft_eval_metrics["confusion_matrix"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    _, _, id_to_name = load_label_schema()
    with (STAGE07_DIR / "per_class_metrics.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(
            fh,
            fieldnames=["class_id", "label_name", "support", "tp", "fp", "fn", "precision", "recall", "f1"],
        )
        w.writeheader()
        for label_name, stats in ft_eval_metrics["per_class"].items():
            w.writerow(
                {
                    "class_id": stats["class_id"],
                    "label_name": label_name,
                    "support": stats["support"],
                    "tp": stats["tp"],
                    "fp": stats["fp"],
                    "fn": stats["fn"],
                    "precision": round(float(stats["precision"]), 4),
                    "recall": round(float(stats["recall"]), 4),
                    "f1": round(float(stats["f1"]), 4),
                }
            )

    # 6. Task 07-F: Structured Client A Minutes from PREDICTED roles ONLY
    ca_examples = [ex for ex in eval_ex if ex.meeting_id == "matter-a-meeting"]
    ca_indices = [i for i, ex in enumerate(eval_ex) if ex.meeting_id == "matter-a-meeting"]
    ca_pred_names = [id_to_name[ft_eval_preds[i]] for i in ca_indices]
    ca_confs = [ft_eval_confs[i] for i in ca_indices]
    ca_text = read_text_exact(resolve_data_path("data/meetings/client_a_meeting.txt"))

    db = VaidhDatabase(ARTIFACTS_DIR / "vaidh.db")
    guard = AccessGuard(db=db)
    ctx_a = AccessContext(matter_id="matter-a", client_id="aster-components")
    ctx_b = AccessContext(matter_id="matter-b", client_id="malabar-trading")

    # Verify Client B CANNOT generate/read Client A meeting minutes!
    client_b_blocked = False
    try:
        generate_client_a_minutes(
            full_transcript_text=ca_text,
            examples=ca_examples,
            predicted_label_names=ca_pred_names,
            confidences=ca_confs,
            actor_context=ctx_b,
            guard=guard,
        )
    except AccessDeniedError:
        client_b_blocked = True
    assert client_b_blocked is True

    minutes = generate_client_a_minutes(
        full_transcript_text=ca_text,
        examples=ca_examples,
        predicted_label_names=ca_pred_names,
        confidences=ca_confs,
        actor_context=ctx_a,
        guard=guard,
    )
    (STAGE07_DIR / "structured_client_a_minutes.json").write_text(
        json.dumps(minutes, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (STAGE07_DIR / "structured_client_a_minutes.md").write_text(
        render_minutes_markdown(minutes), encoding="utf-8"
    )

    summary = {
        "stage": "stage07",
        "status": "COMPLETED",
        "base_model": args.base_model,
        "selected_model_on_dev": selected_name,
        "client_b_minutes_access_blocked": client_b_blocked,
        "total_pipeline_seconds": round(time.perf_counter() - t_total, 2),
        "dev_macro_f1": {
            "tfidf_logistic_baseline": tfidf_info["dev_metrics"]["macro_f1"],
            "initial_unfinetuned_contextual": ft_meta["initial_dev_metrics"]["macro_f1"],
            "finetuned_contextual": ft_meta["best_dev_metrics"]["macro_f1"],
        },
        "public_eval_macro_f1": {
            "tfidf_logistic_baseline": tfidf_eval_metrics["macro_f1"],
            "initial_unfinetuned_contextual": init_eval_metrics["macro_f1"],
            "finetuned_contextual": ft_eval_metrics["macro_f1"],
        },
        "public_eval_accuracy": {
            "tfidf_logistic_baseline": tfidf_eval_metrics["accuracy"],
            "initial_unfinetuned_contextual": init_eval_metrics["accuracy"],
            "finetuned_contextual": ft_eval_metrics["accuracy"],
        },
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
