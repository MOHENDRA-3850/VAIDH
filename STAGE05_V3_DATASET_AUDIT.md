# VAIDH — Stage 05 `v3_human_reviewed` Dataset Audit

**Generated:** 2026-12-20  
**Scope:** Authorized `RR-001` correction, construction & full integrity audit of `artifacts/stage05/dataset/v3_human_reviewed/`.  
**Training Executed:** **`NO` (stopped before training as instructed — awaiting approval).**  
**Stage 06 / Stage 07:** **NOT STARTED.**  
**Assignment ≥60 Manually Checked Pairs Requirement:** **`MET` (`65 / 60` active human-confirmed pairs in v3; `70 / 70` total human-confirmed before exclusions).**

---

## 1. Decision 1 — Authorized `RR-001` Correction

- **File updated:** [artifacts/stage05/dataset/manual_review_working_copy.csv](artifacts/stage05/dataset/manual_review_working_copy.csv)
- **Single cell changed:** `RR-001` `reviewer_decision`: **`NOT_RELEVANT` → `RELEVANT`** *(matching verbatim `reviewer_notes`: `"Agree with proposed label. Passage is on-topic ... relevance is moderate (background)."`)*
- **Preserved untouched:** `RR-001` `reviewer_notes`, `reviewer_confirmed = TRUE`, all other `69` rows, and original [manual_review_sheet.csv](artifacts/stage05/dataset/manual_review_sheet.csv) (`SHA-256: 70a5b58c1f3e452976b3c46b70f650245c0a5fb46475e41236e50069118a7f76`).
- **Working copy SHA-256:** `a01813cffe083d8704a9c44c07b8035756e3254eb06028e78ac460a9d982ae6d` (pre-fix) → **`d6f8a269c91b2e63fcac386888a9485778ad9c2893ba743a521d037b1738a40b`** (post-fix).
- **Audit log:** [reviewer_correction_log.json](artifacts/stage05/dataset/v3_human_reviewed/reviewer_correction_log.json)
- **Post-fix validation:**
  - Structural (`scripts/validate_human_review.py --check-min-60`): **`VALIDATION PASSED` (`exit 0`)** — `70` unique rows, `70/70 TRUE`, **`24 RELEVANT`**, **`46 NOT_RELEVANT`**, **`6` overrides**, `0` errors.
  - Semantic consistency (all `14` rows with notes): **`0` issues**.

### Human Overrides Applied (`6` total)

| Row | Q | Split | Original `pair_kind` | `proposed` → Human | Summary of Reviewer Rationale |
| --- | --- | --- | --- | --- | --- |
| `RR-002` | `TQ01` | `train` | `positive` | `1 → 0` | Procedural history only; reused as `RR-034` under `TQ07`. |
| `RR-016` | `TQ04` | `train` | `positive` | `1 → 0` | *Pushpendra Kumar Sinha* criminal/service defense agenda note. |
| `RR-017` | `TQ04` | `train` | `positive` | `1 → 0` | *Pushpendra Kumar Sinha* factual chronology; no legal rule. |
| `RR-018` | `TQ04` | `train` | `hard_negative` | `0 → 1` | *Gujarat Electricity Board* non-party rule (partial relevance). |
| `RR-022` | `TQ05` | `train` | `positive` | `1 → 0` | *Port of Kandla* lease-termination timeline; no limitation rule. |
| `RR-027` | `TQ06` | `train` | `positive` | `1 → 0` | *BSE* affidavit pro-rata payout recital; no bye-law/time-limit rule. |

---

## 2. Decision 2 — `family-190a6e673f57dd04` Investigation & Exclusions (`5` rows)

**Repeated family:** `family-190a6e673f57dd04` (`sc-fe54c077efe58bec`, *V.N. Ratheesh vs State Of Kerala*) appeared in **`14` rows** across both splits (`10` `train` + `4` `val`; `13×` chunk `7653-8668`, `1×` chunk `6424-7945`).

| Candidate Strategy | Resulting Active Human-Confirmed Count | Zero Train/Val Family Overlap? | Meets ≥60? | Decision |
| --- | ---: | :---: | :---: | --- |
| Drop all `14` rows (both splits) | `55` | YES | **NO (`55 < 60`)** | Rejected |
| Drop `10` `train` rows, keep `4` `val` rows | `59` | YES | **NO (`59 < 60`)** | Rejected |
| **Drop `4` `val` rows (`RR-055, 060, 065, 070`)** | **`65`** | **YES (`0` overlap)** | **YES (`65 ≥ 60`)** | **SELECTED** |

### Exact Exclusions ([excluded_pairs.json](artifacts/stage05/dataset/v3_human_reviewed/excluded_pairs.json))
1. **`RR-007`** (`TQ02`, `train`, `NEAR_DUPLICATE`): `1,497/1,497` chars contained inside `RR-006` (54-char shift).
2. **`RR-055, RR-060, RR-065, RR-070`** (`VQ01–VQ04`, `val`, `TRAIN_VAL_FAMILY_LEAKAGE_PREVENTION`): eliminates `family-190a6e673f57dd04` from `val` entirely, giving strict `0` train/val family and exact-passage overlap while making `val` harder/cleaner (`2` pos + `2` hard_neg per Q; zero trivial easy negatives).

*Zero AI-generated replacement candidates were inserted into `v3_human_reviewed/`.*

---

## 3. Exact Dataset Distributions (`65` Active Human-Confirmed Pairs)

### Aggregate Summary

| Metric | `train_pairs_v3.jsonl` | `val_pairs_v3.jsonl` | Total Active v3 |
| --- | ---: | ---: | ---: |
| Total human-confirmed rows | **`49`** | **`16`** | **`65`** |
| Human positives (`label = 1`) | `15` | `8` | `23` |
| Human negatives (`label = 0`) | `34` | `8` | `42` |
| Original `pair_kind` mix | `pos=19, hard_neg=20, easy_neg=10` | `pos=8, hard_neg=8, easy_neg=0` | `pos=27, hard_neg=28, easy_neg=10` |
| Questions (with BOTH `pos` & `neg`) | **`10` (`10/10`)** | **`4` (`4/4`)** | **`14` (`14/14`)** |
| Distinct `origin_case_family_id` | **`10`** | **`4`** | **`14`** (`0` overlap) |
| Distinct passage `case_family_id` | **`24`** | **`12`** | **`36`** (`0` overlap) |
| Distinct documents | `24` | `12` | `36` |
| Pairwise `(pos, neg)` triplets | **`49`** | **`16`** | **`65`** |

### Per-Question Breakdown

| QID | Split | Total | Human Pos (`1`) | Human Neg (`0`) | Original `pair_kind`s | Triplets (`pos×neg`) |
| --- | --- | ---: | ---: | ---: | --- | ---: |
| `TQ01` | `train` | `5` | `1` | `4` | `pos=2, hard=2, easy=1` | `4` |
| `TQ02` | `train` | `4` | `1` | `3` | `pos=1, hard=2, easy=1` | `3` |
| `TQ03` | `train` | `5` | `2` | `3` | `pos=2, hard=2, easy=1` | `6` |
| `TQ04` | `train` | `5` | `1` | `4` | `pos=2, hard=2, easy=1` | `4` |
| `TQ05` | `train` | `5` | `1` | `4` | `pos=2, hard=2, easy=1` | `4` |
| `TQ06` | `train` | `5` | `1` | `4` | `pos=2, hard=2, easy=1` | `4` |
| `TQ07` | `train` | `5` | `2` | `3` | `pos=2, hard=2, easy=1` | `6` |
| `TQ08` | `train` | `5` | `2` | `3` | `pos=2, hard=2, easy=1` | `6` |
| `TQ09` | `train` | `5` | `2` | `3` | `pos=2, hard=2, easy=1` | `6` |
| `TQ10` | `train` | `5` | `2` | `3` | `pos=2, hard=2, easy=1` | `6` |
| `VQ01` | `val` | `4` | `2` | `2` | `pos=2, hard=2` | `4` |
| `VQ02` | `val` | `4` | `2` | `2` | `pos=2, hard=2` | `4` |
| `VQ03` | `val` | `4` | `2` | `2` | `pos=2, hard=2` | `4` |
| `VQ04` | `val` | `4` | `2` | `2` | `pos=2, hard=2` | `4` |

---

## 4. Integrity Checks & Test Results

| Check / Test | Result |
| --- | --- |
| Unique pair IDs accounting for all `70` v1 rows | **PASSED** (`65` active + `5` excluded = `70`) |
| All labels valid binary (`0`/`1`) & `human_confirmed = True` | **PASSED** (`65/65`) |
| `origin_case_family_id` overlap (`train` vs `val`) | **PASSED** (`[]` — `0`) |
| Passage `case_family_id` overlap (`train` vs `val`) | **PASSED** (`[]` — `0`) |
| Exact passage SHA-256 overlap (`train` vs `val`) | **PASSED** (`[]` — `0`) |
| Source offset & SHA-256 verification vs corpus | **PASSED** (`0` mismatches) |
| Anti-leakage guard (`public_eval`, blacklist, `449` 80-char windows) | **PASSED** (`0` violations) |
| Private Client A / Client B markers | **PASSED** (`0`) |
| Protected Stage 03, 04, 05 v1 & v2 artifacts (`10` files) | **PASSED** (`10/10` SHA-256 unchanged) |
| `scripts/validate_human_review.py --check-min-60` | **PASSED (`exit 0`, `70/70 TRUE`, `6` overrides)** |
| `pytest tests/test_stage05_v3_dataset.py -v` | **`5 passed`** |
| `pytest tests/test_stage05_v2_dataset.py -v` | `4 passed, 1 expected failure` — *`test_v1_protected_files_remain_unchanged` flagged that `manual_review_working_copy.csv` changed from blank template (`f36974ac...`) to your completed human review (`d6f8a269...`). All other protected files in that test passed.* |

*(Note: `tests/test_human_review_workflow.py` likewise asserts the pre-review blank template hash `f36974ac...` / `unreviewed == 70`; it was left untouched as historical pre-review test evidence.)*

---

## 5. Remaining Limitations to Note Before Training

1. **Train-side reused easy-negative shortcut:** `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`) remains in `10` `train` easy negatives (`9×` chunk `7653-8668`, `1×` chunk `6424-7945`), explicitly flagged `train_shortcut_risk_flag`. *(Train/val leakage is `0`, because it is completely absent from `val`.)* Recommended controlled ablation when training is approved: **`49` full train rows vs `39` train rows excluding `sc-fe54c077efe58bec`**.
2. **Class imbalance in `train`:** `15` positives (`30.6%`) vs `34` negatives (`69.4%`) after human overrides (`RR-002, 016, 017, 022, 027` flipped `1→0`; `RR-018` flipped `0→1`).
3. **Small validation split:** `val_pairs_v3.jsonl` has `16` rows across `4` questions (`2` pos + `2` hard_neg each), which is strictly cleaner than v1/v2 but still small for high-power generalization claims; `VQ01` positives (`RR-051`/`RR-052`) are LIC pleadings rather than court holdings.
4. **Cross-question reuse inside `train`:** `RR-002` (`TQ01`, human label `0`) and `RR-034` (`TQ07`, human label `0`) share `sc-f779aac6b4d00d4a:5759-7284` — now **label-consistent (`0` in both!)** and strictly inside `train`.
5. **High Court order recitals (`RR-041`/`RR-042`):** Both retained as human-confirmed `RELEVANT` in `TQ09`; note they recite the appealed HC order rather than the SC prejudice holding.

---

## 6. Files Created in This Step

1. [scripts/build_stage05_v3.py](scripts/build_stage05_v3.py)
2. [tests/test_stage05_v3_dataset.py](tests/test_stage05_v3_dataset.py)
3. [artifacts/stage05/dataset/v3_human_reviewed/train_pairs_v3.jsonl](artifacts/stage05/dataset/v3_human_reviewed/train_pairs_v3.jsonl)
4. [artifacts/stage05/dataset/v3_human_reviewed/val_pairs_v3.jsonl](artifacts/stage05/dataset/v3_human_reviewed/val_pairs_v3.jsonl)
5. [artifacts/stage05/dataset/v3_human_reviewed/excluded_pairs.json](artifacts/stage05/dataset/v3_human_reviewed/excluded_pairs.json)
6. [artifacts/stage05/dataset/v3_human_reviewed/dataset_manifest.json](artifacts/stage05/dataset/v3_human_reviewed/dataset_manifest.json)
7. [artifacts/stage05/dataset/v3_human_reviewed/reviewer_correction_log.json](artifacts/stage05/dataset/v3_human_reviewed/reviewer_correction_log.json)
8. [artifacts/stage05/dataset/v3_human_reviewed/HUMAN_REVIEW_PROVENANCE.md](artifacts/stage05/dataset/v3_human_reviewed/HUMAN_REVIEW_PROVENANCE.md)
9. [STAGE05_V3_DATASET_AUDIT.md](STAGE05_V3_DATASET_AUDIT.md)

**STOPPED before training as instructed — awaiting your approval to run final Stage 05 `v3` training, controlled ablation, and frozen `Q01–Q10` evaluation.**
