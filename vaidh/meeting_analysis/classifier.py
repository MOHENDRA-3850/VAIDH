"""Baselines and compact pretrained contextual 12-class classifier for Stage 07.

Uses cached `BAAI/bge-small-en-v1.5` (6 layers, 384 hidden, ~33.4M params — fits CPU
RAM comfortably with zero extra downloads!) with a freshly initialized 12-label head.
"""

from __future__ import annotations

import gc
import json
import os
import random
import time
from collections import Counter
from pathlib import Path
from typing import Any

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

import numpy as np
import torch
import torch.nn as nn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from configs.settings import set_global_seed
from vaidh.meeting_analysis.dataset_audit import load_label_schema
from vaidh.meeting_analysis.preprocessing import MeetingSpanExample
from vaidh.utils.metrics import macro_f1_fixed_classes
from vaidh.utils.paths import assert_not_inside_data_root

try:
    import psutil
    def _rss_mib() -> float:
        return psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)
except Exception:  # pragma: no cover
    def _rss_mib() -> float:
        return 0.0

DEFAULT_ENCODER_NAME = "BAAI/bge-small-en-v1.5"


def evaluate_predictions(
    gold_ids: list[int],
    pred_ids: list[int],
    *,
    num_classes: int = 12,
) -> dict[str, Any]:
    """Compute exact 12-class macro-F1, accuracy, per-class P/R/F1/support, and confusion matrix."""
    _, _, id_to_name = load_label_schema()
    mf1 = macro_f1_fixed_classes(gold_ids, pred_ids, num_classes=num_classes)
    correct = sum(1 for g, p in zip(gold_ids, pred_ids) if g == p)
    accuracy = correct / len(gold_ids) if gold_ids else 0.0

    cm = [[0 for _ in range(num_classes)] for _ in range(num_classes)]
    for g, p in zip(gold_ids, pred_ids):
        cm[g][p] += 1

    per_class_named = {
        id_to_name[cid]: {
            "class_id": cid,
            **stats,
        }
        for cid, stats in sorted(mf1["per_class"].items())  # type: ignore[union-attr]
    }
    return {
        "num_samples": len(gold_ids),
        "num_classes": num_classes,
        "accuracy": round(accuracy, 4),
        "macro_f1": round(float(mf1["macro_f1"]), 4),
        "per_class": per_class_named,
        "confusion_matrix_labels": [id_to_name[i] for i in range(num_classes)],
        "confusion_matrix": cm,
    }


def train_and_eval_tfidf_baseline(
    train_examples: list[MeetingSpanExample],
    dev_examples: list[MeetingSpanExample],
    *,
    seed: int = 42,
) -> tuple[TfidfVectorizer, LogisticRegression, dict[str, Any]]:
    """Train TF-IDF + LogisticRegression baseline strictly on train, score on dev."""
    vec = TfidfVectorizer(ngram_range=(1, 2), max_features=8000, sublinear_tf=True)
    x_tr = vec.fit_transform([ex.model_input_text for ex in train_examples])
    y_tr = [ex.label_id for ex in train_examples]
    x_dev = vec.transform([ex.model_input_text for ex in dev_examples])
    y_dev = [ex.label_id for ex in dev_examples]

    clf = LogisticRegression(C=2.0, class_weight="balanced", max_iter=1000, random_state=seed)
    t0 = time.perf_counter()
    clf.fit(x_tr, y_tr)
    elapsed = round(time.perf_counter() - t0, 2)

    dev_preds = [int(p) for p in clf.predict(x_dev)]
    dev_metrics = evaluate_predictions(y_dev, dev_preds)
    return vec, clf, {
        "model_type": "tfidf_word_1_2gram_logistic_regression_balanced",
        "train_samples": len(train_examples),
        "dev_samples": len(dev_examples),
        "fit_seconds": elapsed,
        "seed": seed,
        "dev_metrics": dev_metrics,
    }


def predict_tfidf(
    vec: TfidfVectorizer,
    clf: LogisticRegression,
    examples: list[MeetingSpanExample],
) -> list[int]:
    x = vec.transform([ex.model_input_text for ex in examples])
    return [int(p) for p in clf.predict(x)]


def load_contextual_classifier(
    model_name_or_dir: str | Path,
    *,
    seed: int = 42,
    local_files_only: bool = True,
) -> tuple[Any, Any]:
    """Load tokenizer + 12-class AutoModelForSequenceClassification deterministically."""
    _, name_to_id, id_to_name = load_label_schema()
    set_global_seed(seed)
    tok = AutoTokenizer.from_pretrained(str(model_name_or_dir), local_files_only=local_files_only)
    model = AutoModelForSequenceClassification.from_pretrained(
        str(model_name_or_dir),
        num_labels=12,
        id2label=id_to_name,
        label2id=name_to_id,
        ignore_mismatched_sizes=True,
        local_files_only=local_files_only,
    )
    model.to("cpu")
    return tok, model


@torch.no_grad()
def predict_contextual(
    model: Any,
    tokenizer: Any,
    examples: list[MeetingSpanExample],
    *,
    batch_size: int = 32,
    max_length: int = 128,
) -> tuple[list[int], list[float]]:
    """Return (predicted_class_ids, max_softmax_confidences) deterministically on CPU."""
    model.eval()
    preds: list[int] = []
    confs: list[float] = []
    for i in range(0, len(examples), batch_size):
        batch = examples[i : i + batch_size]
        enc = tokenizer(
            [ex.model_input_text for ex in batch],
            padding=True,
            truncation=True,
            max_length=max_length,
            return_tensors="pt",
        )
        logits = model(**enc).logits
        probs = torch.softmax(logits, dim=-1)
        vals, idxs = torch.max(probs, dim=-1)
        preds.extend(int(v) for v in idxs.cpu().numpy())
        confs.extend(round(float(v), 4) for v in vals.cpu().numpy())
    return preds, confs


def train_contextual_classifier(
    *,
    train_examples: list[MeetingSpanExample],
    dev_examples: list[MeetingSpanExample],
    save_dir: Path,
    base_model: str = DEFAULT_ENCODER_NAME,
    epochs: int = 3,
    batch_size: int = 16,
    lr: float = 3e-5,
    weight_decay: float = 0.01,
    max_length: int = 128,
    seed: int = 42,
    use_class_weights: bool = True,
    local_files_only: bool = True,
) -> dict[str, Any]:
    """Full-weight fine-tuning of compact contextual encoder on 80 train meetings; select strictly on dev."""
    labels, name_to_id, id_to_name = load_label_schema()
    set_global_seed(seed)
    rng = random.Random(seed)

    ram_start = _rss_mib()
    ram_peak = ram_start
    t_start = time.perf_counter()

    tokenizer, model = load_contextual_classifier(
        base_model, seed=seed, local_files_only=local_files_only
    )

    # Evaluate initial un-fine-tuned baseline with identical architecture/head/seed/context
    dev_gold = [ex.label_id for ex in dev_examples]
    init_dev_preds, _ = predict_contextual(model, tokenizer, dev_examples, batch_size=32, max_length=max_length)
    init_dev_metrics = evaluate_predictions(dev_gold, init_dev_preds)

    # Class weights computed strictly from TRAIN label frequencies
    if use_class_weights:
        cnt = Counter(ex.label_id for ex in train_examples)
        n_total = len(train_examples)
        raw_w = [n_total / (12.0 * max(1, cnt.get(c, 1))) for c in range(12)]
        # Mild sqrt dampening prevents over-amplifying minority false positives
        damp_w = [w ** 0.5 for w in raw_w]
        mean_w = sum(damp_w) / 12.0
        norm_w = [w / mean_w for w in damp_w]
        class_weights_tensor = torch.tensor(norm_w, dtype=torch.float32)
        loss_fn = nn.CrossEntropyLoss(weight=class_weights_tensor)
    else:
        norm_w = [1.0] * 12
        loss_fn = nn.CrossEntropyLoss()

    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=weight_decay)

    best_dev_f1 = -1.0
    best_epoch = 0
    best_state = None
    best_dev_metrics = None
    history: list[dict[str, Any]] = []

    indices = list(range(len(train_examples)))
    for epoch in range(1, epochs + 1):
        model.train()
        rng.shuffle(indices)
        ep_loss = 0.0
        steps = 0
        ep_t0 = time.perf_counter()

        for i in range(0, len(indices), batch_size):
            batch_idx = indices[i : i + batch_size]
            batch_ex = [train_examples[j] for j in batch_idx]
            enc = tokenizer(
                [ex.model_input_text for ex in batch_ex],
                padding=True,
                truncation=True,
                max_length=max_length,
                return_tensors="pt",
            )
            targets = torch.tensor([ex.label_id for ex in batch_ex], dtype=torch.long)
            optimizer.zero_grad()
            logits = model(**enc).logits
            loss = loss_fn(logits, targets)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()

            ep_loss += float(loss.item())
            steps += 1
            ram_peak = max(ram_peak, _rss_mib())

        avg_loss = ep_loss / max(1, steps)
        dev_preds, _ = predict_contextual(model, tokenizer, dev_examples, batch_size=32, max_length=max_length)
        dev_m = evaluate_predictions(dev_gold, dev_preds)
        ram_peak = max(ram_peak, _rss_mib())

        history.append(
            {
                "epoch": epoch,
                "train_loss": round(avg_loss, 5),
                "steps": steps,
                "epoch_seconds": round(time.perf_counter() - ep_t0, 2),
                "rss_mib": round(_rss_mib(), 2),
                "dev_macro_f1": dev_m["macro_f1"],
                "dev_accuracy": dev_m["accuracy"],
            }
        )
        print(
            f"  [epoch {epoch}/{epochs}] loss={avg_loss:.4f} dev_macro_f1={dev_m['macro_f1']:.4f} "
            f"dev_acc={dev_m['accuracy']:.4f} time={time.perf_counter() - ep_t0:.1f}s rss={_rss_mib():.0f} MiB",
            flush=True,
        )
        if dev_m["macro_f1"] > best_dev_f1:
            best_dev_f1 = dev_m["macro_f1"]
            best_epoch = epoch
            best_dev_metrics = dev_m
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    if best_state is not None:
        model.load_state_dict(best_state)

    target_dir = assert_not_inside_data_root(save_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(target_dir)
    tokenizer.save_pretrained(target_dir)
    (target_dir / "label_mapping.json").write_text(
        json.dumps({"labels": labels, "name_to_id": name_to_id, "id_to_name": id_to_name}, indent=2),
        encoding="utf-8",
    )

    meta = {
        "base_model": base_model,
        "training_mode": "full_weight_fine_tuning",
        "hyperparams": {
            "epochs": epochs,
            "best_epoch": best_epoch,
            "batch_size": batch_size,
            "lr": lr,
            "weight_decay": weight_decay,
            "max_length": max_length,
            "seed": seed,
            "use_class_weights": use_class_weights,
            "class_weights_sqrt_dampened": [round(w, 4) for w in norm_w],
        },
        "train_samples": len(train_examples),
        "dev_samples": len(dev_examples),
        "initial_dev_metrics": init_dev_metrics,
        "best_dev_metrics": best_dev_metrics,
        "history": history,
        "total_elapsed_seconds": round(time.perf_counter() - t_start, 2),
        "ram_start_mib": round(ram_start, 2),
        "ram_peak_mib": round(ram_peak, 2),
        "ram_end_mib": round(_rss_mib(), 2),
    }
    (target_dir / "training_metadata.json").write_text(
        json.dumps(meta, indent=2), encoding="utf-8"
    )

    del model, tokenizer, optimizer, best_state
    gc.collect()
    return meta
