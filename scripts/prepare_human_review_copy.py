"""Create a safe, separate human-review working copy without altering original Stage 05 files.

Outputs:
  artifacts/stage05/dataset/manual_review_working_copy.csv

Guarantees:
- Original `manual_review_sheet.csv` and `all_pairs.jsonl` are opened strictly read-only.
- Preserves all 16 original columns and proposed labels verbatim.
- Adds `full_passage_text` (exact untruncated passage from `all_pairs.jsonl`).
- Adds empty editable fields: `reviewer_decision`, `reviewer_confirmed`, `reviewer_notes`.
- Never pre-fills human decisions or marks any pair as human-reviewed.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from configs.settings import ARTIFACTS_DIR
from vaidh.utils.hashing import sha256_file

DATASET_DIR = ARTIFACTS_DIR / "stage05" / "dataset"
ORIG_CSV = DATASET_DIR / "manual_review_sheet.csv"
ALL_PAIRS_JSONL = DATASET_DIR / "all_pairs.jsonl"
WORKING_CSV = DATASET_DIR / "manual_review_working_copy.csv"


def build_working_copy(
    *,
    orig_csv: Path = ORIG_CSV,
    all_pairs_jsonl: Path = ALL_PAIRS_JSONL,
    output_csv: Path = WORKING_CSV,
) -> dict[str, object]:
    """Generate `manual_review_working_copy.csv` preserving original files untouched."""
    if output_csv.resolve() == orig_csv.resolve():
        raise ValueError("Refusing to overwrite the original manual_review_sheet.csv!")

    orig_sha_before = sha256_file(orig_csv)
    pairs_by_id: dict[str, dict[str, object]] = {}
    for line in all_pairs_jsonl.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        pairs_by_id[str(row["row_id"])] = row

    with orig_csv.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        orig_cols = list(reader.fieldnames or [])
        orig_rows = list(reader)

    added_cols = [
        "full_passage_text",
        "reviewer_decision",
        "reviewer_confirmed",
        "reviewer_notes",
    ]
    out_cols = orig_cols + [c for c in added_cols if c not in orig_cols]

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=out_cols)
        writer.writeheader()
        for row in orig_rows:
            rid = row["row_id"]
            if rid not in pairs_by_id:
                raise KeyError(f"row_id '{rid}' not found in {all_pairs_jsonl}")
            src = pairs_by_id[rid]
            # Verify immutable source alignment
            if (
                src["document_id"] != row["document_id"]
                or src["case_family_id"] != row["case_family_id"]
                or str(src["offset_start"]) != str(row["offset_start"])
                or str(src["offset_end"]) != str(row["offset_end"])
            ):
                raise ValueError(f"Metadata mismatch between CSV and all_pairs.jsonl for {rid}")

            out_row = dict(row)
            out_row["full_passage_text"] = src["passage"]
            # Strictly unpopulated editable human fields — zero pre-filled decisions!
            out_row["reviewer_decision"] = ""
            out_row["reviewer_confirmed"] = ""
            out_row["reviewer_notes"] = ""
            writer.writerow(out_row)

    orig_sha_after = sha256_file(orig_csv)
    assert orig_sha_before == orig_sha_after, "Original CSV checksum changed unexpectedly!"

    return {
        "output_csv": str(output_csv),
        "rows_written": len(orig_rows),
        "original_columns_preserved": len(orig_cols),
        "total_columns": len(out_cols),
        "added_columns": added_cols,
        "original_csv_sha256_unchanged": orig_sha_after,
    }


if __name__ == "__main__":
    summary = build_working_copy()
    print(json.dumps(summary, indent=2))
