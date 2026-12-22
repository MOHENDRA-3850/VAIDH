# VAIDH — Manual Review Guide for Task 3 Relevance Pairs

**Target Sheet:** `artifacts/stage05/dataset/manual_review_sheet.csv` (`70` rows — **`PENDING`** human review)  
**Full Passage Text & Exact Offsets:** `artifacts/stage05/dataset/all_pairs.jsonl` (matched by `row_id`)  
**Rule:** **Do NOT overwrite** the original `manual_review_sheet.csv` or `proposed_label` column. Save your reviewed copy as a **separate file**, e.g. `artifacts/stage05/dataset/manual_review_sheet_reviewed.csv`.

---

## 1. How to Judge Each Row (Binary Relevance: `1` vs `0`)

Read the `question` and the passage (check `all_pairs.jsonl` if the `450`-char `passage_preview` cuts off before the relevant holding!):

- **Label `1` (Relevant):** The passage **directly addresses, answers, qualifies, or provides legal reasoning/rules for** the question's specific legal issue — **even if it argues against a party's preferred outcome**.
- **Label `0` (Irrelevant / Hard Negative):** The passage talks about a *different* legal issue, procedural posture, statute, or unrelated dispute — **even if it shares keywords** (e.g., `"arbitration"`, `"limitation"`, `"contract"`, `"compensation"`, `"30 days"`).

### Quick Reference Example (Assignment PDF p.6)
- Question: *"Can the buyer delay payment until its internal approval is complete?"*
  - **`1` (Relevant):** *"The agreement required payment within 30 days of delivery. The buyer's internal approval was not a condition for payment."*
  - **`0` (Hard Negative):** *"The contractor had 30 days to seek approval for a change in the delivery schedule."* (Shares words `"30 days"`, `"approval"`, `"delivery"`, but answers a different issue!)

---

## 2. How to Record Your Decisions in the Copy CSV

For every row you personally read against the source passage:

| Column | What to Enter |
| --- | --- |
| `human_confirmed` | Change `PENDING` → **`YES`** once you have personally read the question + passage and verified the label. Leave `PENDING` for any row you have not checked. |
| `human_label_override` | Leave **blank** if you agree with `proposed_label`. Enter **`0`** or **`1`** if you disagree and want to flip the label. |
| `human_notes` | Brief note explaining any override, edge case, ambiguity, or confirmation (especially for `hard_negative` rows!). |

Do **not** edit: `row_id`, `question_id`, `split_role`, `pair_kind`, `proposed_label`, `document_id`, `case_family_id`, `offset_start`, `offset_end`, or `verification_method`.

---

## 3. Known Items to Watch During Review

1. **Duplicate `easy_negative` Document (`sc-fe54c077efe58bec`):**  
   Read-only audit confirmed all 14 questions (`TQ01–TQ10` and `VQ01–VQ04`) currently share the same `easy_negative` passage from `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`, rows `RR-005, RR-010, ..., RR-070`). Flag whether you want distinct per-question easy negatives before any future retrain.
2. **Minimum Assignment Requirement (PDF p.5–6):**  
   At least **60** genuinely human-checked pairs across **≥10** distinct questions and **≥5** `train` case families (with **≥3** validation questions from **≥2** held-out families, each having both `1` and `0` labels). With `70` total rows, you must confirm at least **60** (ideally all **70**).
3. **Preview Length:**  
   `passage_preview` shows the first `450` characters. Always inspect the full passage in `all_pairs.jsonl` (or `data/clean_corpus/documents.jsonl` at `[offset_start:offset_end]`) before overriding borderline rows.
4. **Anti-Leakage Check:**  
   All `70` rows already passed automated anti-leakage checks (`0` `dev`/`public_eval`/statute rows, `sc-a2ed0c333c005b26` and `sc-74f1b1c23655d62b` excluded, `0` 80-char overlap with Q01–Q10 reference quotes).

---

## 4. After Review (Next Step — Not Executed Yet)
Once `manual_review_sheet_reviewed.csv` has **≥60** `human_confirmed == YES` rows:
1. Build a corrected dataset file without overwriting the original `all_pairs.jsonl`.
2. Replace the shared `easy_negative` document (`sc-fe54c077efe58bec`) with distinct train/val-disjoint negative families.
3. Re-run Stage 05 training/evaluation only upon explicit approval.
