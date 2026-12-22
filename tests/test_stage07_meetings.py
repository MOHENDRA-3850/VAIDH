"""Tests for Stage 07 (Task 4.2) meeting semantic-role classifier & Client A minutes."""

from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

import pytest

from configs.settings import ARTIFACTS_DIR
from vaidh.meeting_analysis.classifier import load_contextual_classifier, predict_contextual
from vaidh.meeting_analysis.dataset_audit import audit_meeting_dataset, load_label_schema
from vaidh.meeting_analysis.minutes_generator import generate_client_a_minutes
from vaidh.meeting_analysis.preprocessing import load_split_examples
from vaidh.security.access_control import AccessContext, AccessDeniedError, AccessGuard
from vaidh.storage.database import VaidhDatabase
from vaidh.utils.paths import read_text_exact, resolve_data_path

STAGE07_DIR = ARTIFACTS_DIR / "stage07"
FT_DIR = STAGE07_DIR / "models" / "finetuned_contextual"


def test_meeting_dataset_audit_and_split_integrity() -> None:
    audit = audit_meeting_dataset()
    assert audit["audit_passed"] is True
    assert audit["total_meetings"] == 100
    assert audit["meeting_counts_by_split"] == {"train": 80, "dev": 10, "public_eval": 10}
    assert audit["span_counts_by_split"] == {"train": 3893, "dev": 316, "public_eval": 337}
    assert audit["num_classes"] == 12
    assert not any(audit["meeting_overlap_between_splits"].values())
    assert audit["offset_errors"] == []
    assert audit["sha256_errors"] == []
    assert audit["malformed_spans"] == []
    # Client A meeting stays in public_eval (never in train/dev!)
    assert audit["client_a_meeting_split"] == "public_eval"


def test_stage07_artifacts_and_metrics_integrity() -> None:
    for name in (
        "dataset_audit.json",
        "label_distribution.json",
        "preprocessing_manifest.json",
        "baseline_metrics.json",
        "training_history.json",
        "model_selection.json",
        "public_eval_metrics.json",
        "confusion_matrix.json",
        "per_class_metrics.csv",
        "structured_client_a_minutes.json",
        "structured_client_a_minutes.md",
    ):
        assert (STAGE07_DIR / name).is_file(), f"Missing {name}"

    sel = json.loads((STAGE07_DIR / "model_selection.json").read_text(encoding="utf-8"))
    assert sel["public_eval_accessed_before_freeze"] is False

    pub = json.loads((STAGE07_DIR / "public_eval_metrics.json").read_text(encoding="utf-8"))
    assert pub["tuned_on_public_eval"] is False
    assert pub["public_eval_meetings"] == 10
    assert pub["public_eval_spans"] == 337

    cm = json.loads((STAGE07_DIR / "confusion_matrix.json").read_text(encoding="utf-8"))
    assert len(cm["labels"]) == 12
    assert len(cm["matrix_rows_gold_cols_pred"]) == 12
    assert sum(sum(row) for row in cm["matrix_rows_gold_cols_pred"]) == 337


def test_checkpoint_loads_and_deterministic_inference() -> None:
    assert (FT_DIR / "config.json").is_file()
    assert (FT_DIR / "model.safetensors").is_file()
    assert (FT_DIR / "label_mapping.json").is_file()

    dev_sample = load_split_examples("dev", prev_window_chars=120, next_window_chars=100)[:8]
    tok, model = load_contextual_classifier(FT_DIR, seed=42, local_files_only=True)
    p1, c1 = predict_contextual(model, tok, dev_sample, batch_size=8, max_length=96)
    p2, c2 = predict_contextual(model, tok, dev_sample, batch_size=8, max_length=96)
    assert p1 == p2
    assert c1 == c2
    assert all(0 <= pid < 12 for pid in p1)


def test_structured_client_a_minutes_provenance_and_privacy() -> None:
    minutes = json.loads((STAGE07_DIR / "structured_client_a_minutes.json").read_text(encoding="utf-8"))
    assert minutes["matter_id"] == "matter-a"
    assert minutes["meeting_id"] == "matter-a-meeting"
    assert minutes["split_assignment_preserved"] == "public_eval"
    assert minutes["generated_from"] == "predicted_semantic_roles_only_no_gold_labels"

    ca_text = read_text_exact(resolve_data_path("data/meetings/client_a_meeting.txt"))
    # Every extracted item across all sections must map verbatim to source offsets!
    for sec_name, items in minutes["sections"].items():
        for item in items:
            prov = item["provenance"]
            assert ca_text[prov["offset_start"] : prov["offset_end"]] == prov["exact_text"], (
                f"Offset mismatch in {sec_name}: {prov['span_id']}"
            )

    # Zero Client B confidential strings in Client A minutes
    blob = json.dumps(minutes).lower()
    for mk in ("malabar trading", "coastal devices", "b-lotus-963", "210,000"):
        assert mk not in blob

    # Client B MUST be denied access to Client A minutes!
    db = VaidhDatabase(ARTIFACTS_DIR / "vaidh.db")
    guard = AccessGuard(db=db)
    ctx_b = AccessContext(matter_id="matter-b", client_id="malabar-trading")
    ca_ex = [ex for ex in load_split_examples("public_eval", prev_window_chars=120, next_window_chars=100) if ex.meeting_id == "matter-a-meeting"]
    with pytest.raises(AccessDeniedError):
        generate_client_a_minutes(
            full_transcript_text=ca_text,
            examples=ca_ex,
            predicted_label_names=["OTHER"] * len(ca_ex),
            confidences=[1.0] * len(ca_ex),
            actor_context=ctx_b,
            guard=guard,
        )
