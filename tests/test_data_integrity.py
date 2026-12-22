"""Stage 01 data integrity tests verifying read-only Applied_AI_Student_Pack."""

from __future__ import annotations

import json
from collections import Counter

from configs.settings import (
    EXPECTED_CORPUS_RECORDS,
    EXPECTED_CORPUS_WORDS,
    EXPECTED_DATASET_VERSION,
    EXPECTED_MEETING_SPAN_SPLITS,
    EXPECTED_MEETING_SPLITS,
    EXPECTED_SEMANTIC_LABELS,
    get_data_root,
)
from vaidh.utils.hashing import sha256_file, sha256_text
from vaidh.utils.paths import read_text_exact, resolve_data_path


def test_dataset_version_and_required_files_exist() -> None:
    root = get_data_root()
    assert root.is_dir()
    required_paths = [
        "Applied_AI_Assignment.pdf",
        "README.md",
        "DATA_FORMAT.md",
        "dataset_statistics.json",
        "file_manifest.json",
        "data/required_inputs.json",
        "data/document_manifest.json",
        "data/scenario_checks.json",
        "data/clean_corpus/documents.jsonl",
        "data/clean_corpus/splits.jsonl",
        "data/evaluation/retrieval_queries.jsonl",
        "data/evaluation/retrieval_reference_passages.jsonl",
        "data/references/claim_checks.jsonl",
        "data/references/ocr_ground_truth.jsonl",
        "data/references/review_example.json",
        "data/meetings/label_schema.json",
        "data/meetings/meeting_manifest.jsonl",
        "data/meetings/train.jsonl",
        "data/meetings/dev.jsonl",
        "data/meetings/public_eval.jsonl",
        "data/meetings/client_a_meeting.txt",
    ]
    missing = [p for p in required_paths if not resolve_data_path(p).is_file()]
    assert not missing, f"Missing required files: {missing}"

    stats = json.loads(read_text_exact(resolve_data_path("dataset_statistics.json")))
    assert stats["dataset_version"] == EXPECTED_DATASET_VERSION


def test_corpus_record_count_word_count_and_hashes() -> None:
    corpus_path = resolve_data_path("data/clean_corpus/documents.jsonl")
    records = [json.loads(line) for line in read_text_exact(corpus_path).splitlines() if line.strip()]
    assert len(records) == EXPECTED_CORPUS_RECORDS

    total_words = 0
    seen_ids: set[str] = set()
    for doc in records:
        doc_id = doc["document_id"]
        assert doc_id not in seen_ids, f"Duplicate document_id: {doc_id}"
        seen_ids.add(doc_id)
        wc = len(doc["text"].split())
        assert wc == doc["word_count"], f"Word count mismatch for {doc_id}"
        total_words += wc
        assert sha256_text(doc["text"]) == doc["text_sha256"], f"SHA mismatch for {doc_id}"

    assert total_words == EXPECTED_CORPUS_WORDS


def test_meeting_splits_and_span_offsets() -> None:
    manifest_path = resolve_data_path("data/meetings/meeting_manifest.jsonl")
    manifest = [json.loads(ln) for ln in read_text_exact(manifest_path).splitlines() if ln.strip()]
    assert len(manifest) == sum(EXPECTED_MEETING_SPLITS.values())

    for split_name, expected_meetings in EXPECTED_MEETING_SPLITS.items():
        split_path = resolve_data_path(f"data/meetings/{split_name}.jsonl")
        rows = [json.loads(ln) for ln in read_text_exact(split_path).splitlines() if ln.strip()]
        assert len(rows) == expected_meetings, f"{split_name}: expected {expected_meetings}, got {len(rows)}"

        span_count = 0
        for row in rows:
            transcript = read_text_exact(resolve_data_path(row["source_file"]))
            prev_end = -1
            for span in row["spans"]:
                span_count += 1
                start, end = span["offset_start"], span["offset_end"]
                assert start >= prev_end, f"Overlapping span in {row['meeting_id']}"
                assert transcript[start:end] == span["text"], f"Offset mismatch in {row['meeting_id']}"
                prev_end = end
        assert span_count == EXPECTED_MEETING_SPAN_SPLITS[split_name]


def test_all_12_semantic_labels_present_and_ordered() -> None:
    schema = json.loads(read_text_exact(resolve_data_path("data/meetings/label_schema.json")))
    labels = sorted(schema["labels"], key=lambda item: item["id"])
    assert len(labels) == 12
    assert [item["id"] for item in labels] == list(range(12))
    assert tuple(item["name"] for item in labels) == EXPECTED_SEMANTIC_LABELS

    valid_names = set(EXPECTED_SEMANTIC_LABELS)
    counts: Counter[str] = Counter()
    for split_name in ("train", "dev", "public_eval"):
        split_path = resolve_data_path(f"data/meetings/{split_name}.jsonl")
        for line in read_text_exact(split_path).splitlines():
            if not line.strip():
                continue
            for span in json.loads(line)["spans"]:
                assert span["label"] in valid_names
                counts[span["label"]] += 1
    assert set(counts.keys()) == valid_names


def test_original_file_manifest_checksums_unchanged() -> None:
    manifest = json.loads(read_text_exact(resolve_data_path("file_manifest.json")))
    entries = manifest["files"]
    assert len(entries) == 132

    mismatches: list[str] = []
    for entry in entries:
        rel_path = entry["path"]
        file_path = resolve_data_path(rel_path)
        if not file_path.is_file():
            mismatches.append(f"MISSING:{rel_path}")
            continue
        expected_size = entry.get("size_bytes") or entry.get("bytes") or entry.get("size")
        if expected_size is not None and file_path.stat().st_size != expected_size:
            mismatches.append(f"SIZE:{rel_path}")
            continue
        if sha256_file(file_path) != entry["sha256"]:
            mismatches.append(f"SHA256:{rel_path}")

    assert not mismatches, f"Integrity failures: {mismatches[:10]}"
