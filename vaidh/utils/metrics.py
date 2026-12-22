"""Shared evaluation metrics aligned exactly with Applied_AI_Assignment.pdf pp.10-11.

All functions preserve fixed denominators and handle zero-division explicitly.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence


def normalize_for_metric(text: str, *, collapse_whitespace: bool = True, nfc: bool = True) -> str:
    """Return a normalized copy of text for CER comparison without mutating originals."""
    out = unicodedata.normalize("NFC", text) if nfc else text
    if collapse_whitespace:
        out = " ".join(out.split())
    return out


def levenshtein_distance(ref: str, hyp: str) -> int:
    """Exact character-level Levenshtein edit distance (O(min(n, m)) memory)."""
    if ref == hyp:
        return 0
    if not ref:
        return len(hyp)
    if not hyp:
        return len(ref)
    if len(ref) < len(hyp):
        ref, hyp = hyp, ref
    prev = list(range(len(hyp) + 1))
    for i, rc in enumerate(ref, start=1):
        curr = [i] + [0] * len(hyp)
        for j, hc in enumerate(hyp, start=1):
            cost = 0 if rc == hc else 1
            curr[j] = min(
                prev[j] + 1,        # deletion
                curr[j - 1] + 1,    # insertion
                prev[j - 1] + cost, # substitution
            )
        prev = curr
    return prev[-1]


def character_error_rate(
    reference: str,
    hypothesis: str,
    *,
    collapse_whitespace: bool = False,
    nfc: bool = False,
) -> float:
    """Compute CER = (S + D + I) / len(reference). Lower is better (0.0 = exact)."""
    ref = normalize_for_metric(reference, collapse_whitespace=collapse_whitespace, nfc=nfc)
    hyp = normalize_for_metric(hypothesis, collapse_whitespace=collapse_whitespace, nfc=nfc)
    if not ref:
        return 0.0 if not hyp else 1.0
    return levenshtein_distance(ref, hyp) / len(ref)


def precision_recall_f1(tp: int, fp: int, fn: int) -> dict[str, float]:
    """Compute precision, recall, and F1 using 0.0 for undefined denominators."""
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}


def recall_at_k(ranked_ids: Sequence[str], relevant_ids: set[str], k: int = 5) -> float:
    """Document/item-level Recall@K with deduplication before taking top K."""
    if not relevant_ids:
        return 0.0
    seen: list[str] = []
    seen_set: set[str] = set()
    for item in ranked_ids:
        if item not in seen_set:
            seen.append(item)
            seen_set.add(item)
        if len(seen) >= k:
            break
    hits = sum(1 for item in seen if item in relevant_ids)
    return hits / len(relevant_ids)


def mrr_at_k(ranked_ids: Sequence[str], relevant_ids: set[str], k: int = 5) -> float:
    """Reciprocal Rank@K with deduplication before taking top K."""
    if not relevant_ids:
        return 0.0
    seen: set[str] = set()
    rank = 0
    for item in ranked_ids:
        if item in seen:
            continue
        seen.add(item)
        rank += 1
        if rank > k:
            break
        if item in relevant_ids:
            return 1.0 / rank
    return 0.0


def claim_metrics(gold_labels: Sequence[str], pred_labels: Sequence[str]) -> dict[str, float | int]:
    """Score Task 4.1 claims per PDF p.11.

    Expected normalized values: 'supported', 'unsupported', or 'needs review'.
    'needs review' stays in total denominator and is NOT counted as correct.
    """
    if len(gold_labels) != len(pred_labels):
        raise ValueError("gold_labels and pred_labels must have equal length.")
    total = len(gold_labels)
    tp = fp = tn = fn = needs_review = 0
    total_sup = total_unsup = 0
    for g, p in zip(gold_labels, pred_labels):
        if g == "supported":
            total_sup += 1
        elif g == "unsupported":
            total_unsup += 1
        if p == "needs review":
            needs_review += 1
            continue
        if g == "supported" and p == "supported":
            tp += 1
        elif g == "unsupported" and p == "unsupported":
            tn += 1
        elif g == "unsupported" and p == "supported":
            fp += 1
        elif g == "supported" and p == "unsupported":
            fn += 1
    accuracy = (tp + tn) / total if total > 0 else 0.0
    far = fp / total_unsup if total_unsup > 0 else 0.0
    return {
        "total": total,
        "total_supported": total_sup,
        "total_unsupported": total_unsup,
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "needs_review": needs_review,
        "accuracy": accuracy,
        "false_acceptance_rate": far,
        "supported_accepted": tp,
    }


def macro_f1_fixed_classes(
    gold_ids: Sequence[int],
    pred_ids: Sequence[int],
    num_classes: int = 12,
) -> dict[str, object]:
    """Compute equal-weighted macro-F1 across all fixed classes (0 for undefined F1)."""
    if len(gold_ids) != len(pred_ids):
        raise ValueError("gold_ids and pred_ids must have equal length.")
    per_class: dict[int, dict[str, float | int]] = {}
    f1_sum = 0.0
    for cls in range(num_classes):
        tp = sum(1 for g, p in zip(gold_ids, pred_ids) if g == cls and p == cls)
        fp = sum(1 for g, p in zip(gold_ids, pred_ids) if g != cls and p == cls)
        fn = sum(1 for g, p in zip(gold_ids, pred_ids) if g == cls and p != cls)
        support = sum(1 for g in gold_ids if g == cls)
        prf = precision_recall_f1(tp, fp, fn)
        per_class[cls] = {
            "support": support,
            "tp": tp,
            "fp": fp,
            "fn": fn,
            **prf,
        }
        f1_sum += prf["f1"]
    return {
        "macro_f1": f1_sum / num_classes if num_classes > 0 else 0.0,
        "num_classes": num_classes,
        "per_class": per_class,
    }
