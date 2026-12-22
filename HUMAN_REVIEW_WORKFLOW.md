# VAIDH — Stage 05 Human Review Workflow

This workflow lets a human reviewer safely inspect and verify all **70** Stage 05 relevance pairs **without** modifying the original dataset, original review sheet, frozen checkpoints, Stage 03 candidate pools, or public evaluation results.

*(See also [MANUAL_REVIEW_GUIDE.md](MANUAL_REVIEW_GUIDE.md) for legal relevance judgment criteria.)*

---

## 1. Files Involved

| File | Role | Edit? |
| --- | --- | --- |
| `artifacts/stage05/dataset/manual_review_sheet.csv` | Original untouched sheet (`70` rows, `PENDING`) | **NO (read-only)** |
| `artifacts/stage05/dataset/all_pairs.jsonl` | Source JSONL with exact offsets & full passages | **NO (read-only)** |
| **`artifacts/stage05/dataset/manual_review_working_copy.csv`** | **Your editable review copy** (includes `full_passage_text` + blank reviewer fields) | **YES** |
| `scripts/prepare_human_review_copy.py` | Creates `manual_review_working_copy.csv` safely | Script only |
| `scripts/validate_human_review.py` | Read-only validator enforcing schema, valid values & override notes | Script only |

---

## 2. Columns to Leave Unchanged vs Edit

### Do NOT Edit (Protected by Validator)
- `row_id`, `question_id`, `split_role`, `pair_kind`, `proposed_label`, `question`
- `document_id`, `case_family_id`, `offset_start`, `offset_end`
- `passage_preview`, `full_passage_text` (exact untruncated passage — max length `1,821` chars!)
- `reason`, `verification_method`, `human_confirmed` (original column left `PENDING`)

### Editable Columns (Currently **Blank** — Zero Pre-Filled Decisions)

| Column | Allowed Values | Rule |
| --- | --- | --- |
| **`reviewer_decision`** | `RELEVANT` / `NOT_RELEVANT` / `NEEDS_DISCUSSION` | Required for every row. Judge from `question` + `full_passage_text` (not just the 450-char preview). |
| **`reviewer_confirmed`** | `TRUE` / `FALSE` | Set `TRUE` **only** after you personally read the full passage and confirm your decision. |
| **`reviewer_notes`** | Free text | **Mandatory** whenever: (a) overriding `proposed_label` (`1` → `NOT_RELEVANT` or `0` → `RELEVANT`), or (b) marking `NEEDS_DISCUSSION`. Recommended on borderline `hard_negative` rows. |

*(Tip: Open in Excel / LibreOffice Calc / VS Code CSV viewer with UTF-8 encoding. Save as UTF-8 CSV without altering quotes or row IDs.)*

---

## 3. Known Data Note While Reviewing
- Rows `RR-005, RR-010, ..., RR-070` (`easy_negative` across all 14 questions) currently share the same distant negative document **`sc-fe54c077efe58bec`** (`family-190a6e673f57dd04`). You may note whether you want distinct per-question easy negatives before any future retrain.
- Do **not** count `NEEDS_DISCUSSION` toward the assignment's `≥60` binary checked-pairs minimum.

---

## 4. Validate Your Completed Review (Read-Only)

From `VAIDH PROJECT` inside `.venv`:

```powershell
# Check schema, immutable columns, valid decisions/confirmations & override notes:
.\.venv\Scripts\python.exe scripts/validate_human_review.py

# Also enforce >= 60 confirmed TRUE binary decisions (RELEVANT / NOT_RELEVANT):
.\.venv\Scripts\python.exe scripts/validate_human_review.py --check-min-60
```

Expected behavior:
- **Before review (now):** **Fails validation** cleanly because all 70 `reviewer_decision` and `reviewer_confirmed` cells are blank — proving nothing was auto-confirmed!
- **After review:** Prints `VALIDATION PASSED.` only when all immutable columns are untouched, all decisions/confirmations are valid, and every override/`NEEDS_DISCUSSION` includes non-empty `reviewer_notes`.

---

## 5. After Validation Passes
Stop and review the summary output before creating a **new** reviewed JSONL dataset or deciding whether to replace the shared `easy_negative` passage and retrain Stage 05. Never overwrite the original `all_pairs.jsonl` or `manual_review_sheet.csv`.
