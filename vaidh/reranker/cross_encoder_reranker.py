"""Fine-tunable cross-encoder reranker (`cross-encoder/ms-marco-MiniLM-L-6-v2`).

Supports:
- Real gradient fine-tuning (all weights updated with AdamW on CPU).
- Single-factor objective ablation:
    - 'pairwise_margin': MarginRankingLoss(margin=1.0) over (pos, neg) pairs per question
    - 'pointwise_bce':   BCEWithLogitsLoss over individual (question, passage, label) rows
- Zero-shot pretrained inference evaluation (`pretrained_zero_shot`) for comparison.
- Early stopping strictly on family-held-out validation MRR@5 (never public_eval!).
- Reproducible seeds, deterministic inference, checkpoint save/load, RSS RAM telemetry.
"""

from __future__ import annotations

import gc
import json
import os
import random
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import psutil
import torch
import torch.nn as nn
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from configs.settings import RERANKER_BASE_MODEL, set_global_seed
from vaidh.utils.metrics import mrr_at_k
from vaidh.utils.paths import assert_not_inside_data_root


def current_rss_mib() -> float:
    return psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)


def load_cross_encoder(
    model_name_or_path: str | Path = RERANKER_BASE_MODEL,
    *,
    local_files_only: bool = True,
) -> tuple[Any, Any]:
    """Load tokenizer and sequence-classification model (num_labels=1) onto CPU."""
    tokenizer = AutoTokenizer.from_pretrained(
        str(model_name_or_path), local_files_only=local_files_only
    )
    model = AutoModelForSequenceClassification.from_pretrained(
        str(model_name_or_path),
        num_labels=1,
        local_files_only=local_files_only,
    )
    model.to("cpu")
    return tokenizer, model


@torch.no_grad()
def score_pairs(
    model: Any,
    tokenizer: Any,
    pairs: list[tuple[str, str]],
    *,
    batch_size: int = 8,
    max_length: int = 256,
) -> list[float]:
    """Deterministic inference returning raw scalar relevance logits for (query, passage) pairs."""
    if not pairs:
        return []
    model.eval()
    scores: list[float] = []
    for start in range(0, len(pairs), batch_size):
        batch = pairs[start : start + batch_size]
        qs = [p[0] for p in batch]
        ps = [p[1] for p in batch]
        enc = tokenizer(
            qs,
            ps,
            padding=True,
            truncation=True,
            max_length=max_length,
            return_tensors="pt",
        )
        logits = model(**enc).logits.view(-1)
        scores.extend(float(v) for v in logits.cpu().numpy())
    return scores


def evaluate_val_mrr(
    model: Any,
    tokenizer: Any,
    val_rows: list[dict[str, Any]],
    *,
    batch_size: int = 8,
    max_length: int = 256,
    k: int = 5,
) -> dict[str, Any]:
    """Compute question-averaged MRR@K on the family-held-out validation split."""
    raw_scores = score_pairs(
        model,
        tokenizer,
        [(r["question"], r["passage"]) for r in val_rows],
        batch_size=batch_size,
        max_length=max_length,
    )
    grouped: dict[str, list[tuple[float, dict[str, Any]]]] = defaultdict(list)
    for row, sc in zip(val_rows, raw_scores):
        grouped[row["question_id"]].append((sc, row))

    mrrs: list[float] = []
    per_q: dict[str, float] = {}
    for qid in sorted(grouped):
        items = sorted(grouped[qid], key=lambda x: (-x[0], x[1]["row_id"]))
        ranked_ids = [r["row_id"] for _, r in items]
        relevant_ids = {r["row_id"] for _, r in items if r["label"] == 1}
        val_mrr = mrr_at_k(ranked_ids, relevant_ids, k=k)
        mrrs.append(val_mrr)
        per_q[qid] = round(val_mrr, 4)
    return {
        "val_mrr_at_5": sum(mrrs) / len(mrrs) if mrrs else 0.0,
        "per_question_mrr": per_q,
    }


def _build_pairwise_triplets(train_rows: list[dict[str, Any]]) -> list[tuple[str, str, str]]:
    """Build (question, positive_passage, negative_passage) triplets per question."""
    by_q: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in train_rows:
        by_q[r["question_id"]].append(r)
    triplets: list[tuple[str, str, str]] = []
    for qid in sorted(by_q):
        pos = [r for r in by_q[qid] if r["label"] == 1]
        neg = [r for r in by_q[qid] if r["label"] == 0]
        for p in pos:
            for n in neg:
                triplets.append((p["question"], p["passage"], n["passage"]))
    return triplets


def train_cross_encoder(
    *,
    train_rows: list[dict[str, Any]],
    val_rows: list[dict[str, Any]] | None,
    objective: str,  # 'pairwise_margin' | 'pointwise_bce'
    base_model: str = RERANKER_BASE_MODEL,
    save_dir: Path,
    epochs: int = 4,
    batch_size: int = 4,
    lr: float = 2e-5,
    weight_decay: float = 0.01,
    max_length: int = 256,
    seed: int = 42,
    margin: float = 1.0,
    patience: int = 2,
    local_files_only: bool = True,
) -> dict[str, Any]:
    """Fine-tune all weights of the compact cross-encoder with deterministic CPU training."""
    if objective not in ("pairwise_margin", "pointwise_bce"):
        raise ValueError(f"Unsupported objective: {objective}")

    set_global_seed(seed)
    rng = random.Random(seed)
    ram_start = current_rss_mib()
    ram_peak = ram_start

    tokenizer, model = load_cross_encoder(base_model, local_files_only=local_files_only)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=weight_decay)

    bce_loss_fn = nn.BCEWithLogitsLoss()
    margin_loss_fn = nn.MarginRankingLoss(margin=margin)

    # Record initial validation MRR@5 (before any weight updates)
    val_before = (
        evaluate_val_mrr(model, tokenizer, val_rows, batch_size=8, max_length=max_length)
        if val_rows
        else None
    )

    best_val_mrr = -1.0
    best_epoch = 0
    best_state: dict[str, torch.Tensor] | None = None
    no_improve = 0
    history: list[dict[str, Any]] = []

    triplets = _build_pairwise_triplets(train_rows) if objective == "pairwise_margin" else []
    pointwise = list(train_rows) if objective == "pointwise_bce" else []

    for epoch in range(1, epochs + 1):
        model.train()
        total_loss = 0.0
        steps = 0

        if objective == "pairwise_margin":
            rng.shuffle(triplets)
            for start in range(0, len(triplets), batch_size):
                batch = triplets[start : start + batch_size]
                qs = [t[0] for t in batch]
                pos_ps = [t[1] for t in batch]
                neg_ps = [t[2] for t in batch]
                enc_pos = tokenizer(
                    qs, pos_ps, padding=True, truncation=True, max_length=max_length, return_tensors="pt"
                )
                enc_neg = tokenizer(
                    qs, neg_ps, padding=True, truncation=True, max_length=max_length, return_tensors="pt"
                )
                optimizer.zero_grad()
                s_pos = model(**enc_pos).logits.view(-1)
                s_neg = model(**enc_neg).logits.view(-1)
                target = torch.ones_like(s_pos)
                loss = margin_loss_fn(s_pos, s_neg, target)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()
                total_loss += float(loss.item())
                steps += 1
                ram_peak = max(ram_peak, current_rss_mib())
        else:
            rng.shuffle(pointwise)
            for start in range(0, len(pointwise), batch_size):
                batch = pointwise[start : start + batch_size]
                qs = [r["question"] for r in batch]
                ps = [r["passage"] for r in batch]
                ys = torch.tensor([float(r["label"]) for r in batch], dtype=torch.float32)
                enc = tokenizer(
                    qs, ps, padding=True, truncation=True, max_length=max_length, return_tensors="pt"
                )
                optimizer.zero_grad()
                logits = model(**enc).logits.view(-1)
                loss = bce_loss_fn(logits, ys)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()
                total_loss += float(loss.item())
                steps += 1
                ram_peak = max(ram_peak, current_rss_mib())

        mean_loss = total_loss / max(steps, 1)
        epoch_rec: dict[str, Any] = {
            "epoch": epoch,
            "train_loss": round(mean_loss, 6),
            "steps": steps,
            "rss_mib": round(current_rss_mib(), 2),
        }

        if val_rows:
            val_res = evaluate_val_mrr(model, tokenizer, val_rows, batch_size=8, max_length=max_length)
            epoch_rec["val_mrr_at_5"] = round(val_res["val_mrr_at_5"], 4)
            epoch_rec["val_per_question_mrr"] = val_res["per_question_mrr"]
            if val_res["val_mrr_at_5"] > best_val_mrr:
                best_val_mrr = val_res["val_mrr_at_5"]
                best_epoch = epoch
                best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
                no_improve = 0
            else:
                no_improve += 1
        else:
            best_epoch = epoch
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

        history.append(epoch_rec)
        if val_rows and no_improve >= patience:
            break

    if best_state is not None:
        model.load_state_dict(best_state)

    target_dir = assert_not_inside_data_root(save_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(target_dir)
    tokenizer.save_pretrained(target_dir)

    meta = {
        "base_model": base_model,
        "training_mode": "full_weight_fine_tuning",
        "objective": objective,
        "hyperparams": {
            "epochs_requested": epochs,
            "best_epoch": best_epoch,
            "batch_size": batch_size,
            "lr": lr,
            "weight_decay": weight_decay,
            "max_length": max_length,
            "margin": margin if objective == "pairwise_margin" else None,
            "seed": seed,
            "patience": patience,
        },
        "train_examples": len(triplets) if objective == "pairwise_margin" else len(pointwise),
        "val_mrr_before_training": round(val_before["val_mrr_at_5"], 4) if val_before else None,
        "best_val_mrr_at_5": round(best_val_mrr, 4) if val_rows else None,
        "history": history,
        "ram_start_mib": round(ram_start, 2),
        "ram_peak_mib": round(ram_peak, 2),
        "ram_end_mib": round(current_rss_mib(), 2),
    }
    (target_dir / "training_metadata.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    del model, tokenizer, optimizer, best_state
    gc.collect()
    return meta
