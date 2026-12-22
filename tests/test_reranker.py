"""Stage 05 automated tests for dataset integrity, anti-leakage guard, training,
checkpoint loading, deterministic inference, identical candidate pools & metric correctness.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from configs.settings import ARTIFACTS_DIR
from vaidh.reranker.cross_encoder_reranker import load_cross_encoder, score_pairs
from vaidh.reranker.leakage_guard import (
    EXPLICIT_BLACKLIST_DOC_IDS,
    assert_disjoint_family_splits,
    assert_no_leakage,
    check_pair_for_leakage,
    load_public_reference_ngrams,
)
from vaidh.reranker.reranker_evaluator import score_candidate_list
from vaidh.retrieval.corpus_loader import load_full_corpus

STAGE03_DIR = ARTIFACTS_DIR / "stage03"
STAGE05_DIR = ARTIFACTS_DIR / "stage05"


def _load_jsonl(path: Path) -> list[dict]:
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def test_dataset_integrity_counts_diversity_and_honest_verification_flag() -> None:
    ds_dir = STAGE05_DIR / "dataset"
    assert (ds_dir / "all_pairs.jsonl").is_file()
    assert (ds_dir / "train_pairs.jsonl").is_file()
    assert (ds_dir / "val_pairs.jsonl").is_file()
    assert (ds_dir / "manual_review_sheet.csv").is_file()

    all_rows = _load_jsonl(ds_dir / "all_pairs.jsonl")
    train_rows = _load_jsonl(ds_dir / "train_pairs.jsonl")
    val_rows = _load_jsonl(ds_dir / "val_pairs.jsonl")

    assert len(all_rows) >= 60
    assert len({r["question_id"] for r in all_rows}) >= 10
    assert len({r["origin_case_family_id"] for r in all_rows}) >= 5
    assert len({r["question_id"] for r in val_rows}) >= 3
    assert len({r["origin_case_family_id"] for r in val_rows}) >= 2

    # Hard negatives present for every single question
    by_q: dict[str, list[dict]] = {}
    for r in all_rows:
        by_q.setdefault(r["question_id"], []).append(r)
    for qid, qrows in by_q.items():
        assert any(r["label"] == 1 for r in qrows), f"{qid} missing positive"
        assert any(r["pair_kind"] == "hard_negative" for r in qrows), f"{qid} missing hard negative"

    # Must NEVER falsely claim human manual verification!
    for r in all_rows:
        assert r["verification_method"] == "ai_source_reviewed_pending_human_confirmation"
        assert r["human_confirmed"] is False

    # Exact offset verification against raw corpus
    docs, _ = load_full_corpus(strict_verify=True)
    doc_map = {d.document_id: d for d in docs}
    for r in all_rows:
        assert doc_map[r["document_id"]].text[r["offset_start"] : r["offset_end"]] == r["passage"]

    # Unique (question_id, chunk_id) pairs
    sigs = {(r["question_id"], r["chunk_id"]) for r in all_rows}
    assert len(sigs) == len(all_rows)

    # Disjoint family split check
    audit = assert_disjoint_family_splits(train_rows, val_rows)
    assert audit["family_overlap"] == []
    assert audit["question_overlap"] == []


def test_leakage_guard_blocks_kailash_nath_public_eval_and_quotes() -> None:
    docs, _ = load_full_corpus(strict_verify=True)
    split_map = {d.document_id: d.split for d in docs}
    all_rows = _load_jsonl(STAGE05_DIR / "dataset" / "all_pairs.jsonl")
    # Real dataset must pass completely
    res = assert_no_leakage(all_rows, split_map=split_map)
    assert res["violations"] == 0

    ref_docs, ref_ngrams = load_public_reference_ngrams()
    # Explicit blacklist blocks sc-a2ed0c333c005b26 (Kailash Nath)
    ok, reason = check_pair_for_leakage(
        document_id="sc-a2ed0c333c005b26",
        split="train",
        passage_text="unrelated text",
        ref_docs=ref_docs,
        ref_substrings=ref_ngrams,
    )
    assert ok is False and "explicit_blacklist" in str(reason)

    # Blocks public_eval split
    ok2, reason2 = check_pair_for_leakage(
        document_id="sc-796c056cd27c4167",
        split="public_eval",
        passage_text="unrelated",
        ref_docs=ref_docs,
        ref_substrings=ref_ngrams,
    )
    assert ok2 is False and "non_train_split" in str(reason2)

    # Blocks verbatim quoted Q02/Q03 reference passage inside an arbitrary train doc
    sample_ngram = next(iter(ref_ngrams))
    ok3, reason3 = check_pair_for_leakage(
        document_id="some-other-train-doc",
        split="train",
        passage_text=f"prefix {sample_ngram} suffix",
        ref_docs=ref_docs,
        ref_substrings=ref_ngrams,
    )
    assert ok3 is False and reason3 == "overlaps_public_reference_quote_80char"


def test_saved_checkpoints_load_and_score_deterministically() -> None:
    ablation = json.loads((STAGE05_DIR / "ablation_results.json").read_text(encoding="utf-8"))
    assert ablation["config_a_pairwise_val"]["training_mode"] == "full_weight_fine_tuning"
    assert ablation["config_b_bce_val"]["training_mode"] == "full_weight_fine_tuning"
    assert ablation["config_a_pairwise_val"]["train_examples"] > 0
    assert ablation["config_b_bce_val"]["train_examples"] > 0
    assert len(ablation["config_a_pairwise_val"]["history"]) >= 1
    assert len(ablation["config_b_bce_val"]["history"]) >= 1

    ckpt_a = STAGE05_DIR / "models" / "frozen_config_a_pairwise"
    ckpt_b = STAGE05_DIR / "models" / "frozen_config_b_bce"
    assert (ckpt_a / "training_metadata.json").is_file()
    assert (ckpt_b / "training_metadata.json").is_file()

    tok, model = load_cross_encoder(ckpt_a, local_files_only=True)
    probe = [
        ("What limit does Section 74 place on compensation?", "Section 74 restricts recovery to reasonable compensation not exceeding the named sum."),
        ("What limit does Section 74 place on compensation?", "The weather forecast predicts light rainfall tomorrow afternoon."),
    ]
    s1 = score_pairs(model, tok, probe, batch_size=2, max_length=128)
    s2 = score_pairs(model, tok, probe, batch_size=2, max_length=128)
    assert s1 == s2  # exact determinism
    assert s1[0] > s1[1]  # basic ranking correctness


def test_identical_candidate_pools_and_metrics_integrity() -> None:
    metrics = json.loads((STAGE05_DIR / "reranker_metrics.json").read_text(encoding="utf-8"))
    pools = _load_jsonl(STAGE03_DIR / "hybrid_candidate_pools_q01_q10.jsonl")
    assert len(pools) == 10
    assert len(metrics["per_question"]) == 10

    for p in pools:
        qid = p["query_id"]
        pool_ids = {c["chunk_id"] for c in p["candidates"]}
        models = metrics["per_question"][qid]["models"]
        for mname in ("pretrained_zero_shot", "config_a_pairwise_margin", "config_b_pointwise_bce"):
            scored_ids = {x["chunk_id"] for x in models[mname]["all_scores"]}
            assert scored_ids == pool_ids, f"Pool mismatch for {qid} / {mname}"

    for mname, agg in metrics["aggregate_metrics"].items():
        for mk, val in agg.items():
            assert 0.0 <= val <= 1.0, f"Invalid metric {mname}.{mk}={val}"


def test_score_candidate_list_math() -> None:
    cands = [
        {"document_id": "d_wrong", "offset_start": 0, "offset_end": 100},
        {"document_id": "d_gold", "offset_start": 10, "offset_end": 110},
    ]
    refs = [{"document_id": "d_gold", "offset_start": 20, "offset_end": 120}]
    sc = score_candidate_list(cands, refs, k=5, overlap_threshold=0.30)
    assert sc["strict_doc_recall_at_5"] == 1.0
    assert sc["strict_doc_mrr_at_5"] == 0.5
    assert sc["passage_recall_at_5"] == 1.0
    assert sc["passage_mrr_at_5"] == 0.5
