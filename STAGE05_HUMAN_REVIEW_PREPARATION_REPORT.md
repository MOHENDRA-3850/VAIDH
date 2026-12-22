# VAIDH — Stage 05 Human Review Preparation Report

**Date:** 2026-12-20  
**Scope:** Stage 05 Human Review Automation and Stage 06 Readiness (Phases 1–5)  
**Stage 05 Overall Status:** **`PARTIALLY COMPLETED`** *(Engineering, experiments, AI-assisted triage, easy-negative audit, and Streamlit review UI are complete; **≥60 genuine human confirmations are still PENDING**.)*  
**Stage 06 / Stage 07:** **NOT STARTED**  
**Model Retraining:** **NOT PERFORMED**

---

## 1. Clear Status Separation

| Category | Status | Exact Count / Detail |
| --- | --- | --- |
| **AI-assisted review completed** *(NOT human review)* | **COMPLETED** | `70 / 70` pairs individually assessed from full question + full passage text → [ai_review_results.csv](artifacts/stage05/dataset/ai_review_results.csv) |
| **Confirmed human decisions** | **PENDING** | **`0 / 70`** (`reviewer_confirmed = TRUE`: `0`; original `human_confirmed = PENDING`: `70`) |
| **Human review pending** | **PENDING** | **`70 / 70`** pairs remain blank in [manual_review_working_copy.csv](artifacts/stage05/dataset/manual_review_working_copy.csv) |
| **Assignment ≥60 manually checked threshold** | **NOT YET MET** | `0 / 60` binary confirmed human decisions (`validate_human_review.py --check-min-60` exits `1`) |
| **Unresolved / flagged cases for human attention** | **OPEN** | `36 / 70` `requires_human_attention = TRUE` (`5` `NEEDS_DISCUSSION`, `14` reused easy negatives, `17` fact/argument/HC-order/overlap/subtle cases) |
| **Easy-negative reuse audit** | **COMPLETED** *(NOT auto-replaced)* | `sc-fe54c077efe58bec` reused `14 / 14` times across train & val (`13` identical chunk `7653-8668`, `1` chunk `6424-7945`); `14` distinct train-only replacement candidates prepared → [easy_negative_replacement_candidates.csv](artifacts/stage05/dataset/easy_negative_replacement_candidates.csv) |
| **Local Streamlit confirmation UI** | **COMPLETED & SMOKE-TESTED** | [app/review_app.py](app/review_app.py) — zero exceptions under `AppTest`, persists only to `manual_review_working_copy.csv` |
| **Protected sources & checkpoints** | **UNCHANGED** | Original `manual_review_sheet.csv` and `manual_review_working_copy.csv` SHA-256 verified identical; Stage 03 pools and Stage 05 checkpoints untouched |

> **Important Disclosure:** AI-assisted triage in `ai_review_results.csv` is **NOT** human review. It never sets `human_confirmed = True`, never writes to `manual_review_working_copy.csv`, and must never be counted toward the assignment's minimum **60 manually checked pairs** requirement.

---

## 2. Phase 1 — AI-Assisted Relevance Audit Summary

Every pair (`RR-001`–`RR-070`) was inspected using the complete `question` and complete `passage` text from [all_pairs.jsonl](artifacts/stage05/dataset/all_pairs.jsonl), plus programmatic checks for exact corpus offsets, `case_family_id` agreement, `train` split membership, blacklist exclusion, 80-character public reference overlap, intra-question chunk overlap, and cross-question reuse.

- **Output file:** [artifacts/stage05/dataset/ai_review_results.csv](artifacts/stage05/dataset/ai_review_results.csv) (`70` rows)
- **Columns:** `row_id`, `proposed_label`, `ai_suggested_label`, `ai_confidence`, `ai_reason`, `source_integrity_status`, `requires_human_attention`
- **Label mapping:** `RELEVANT` corresponds to `1`, `NOT_RELEVANT` to `0`, and `NEEDS_DISCUSSION` to borderline/insufficient items requiring human judgment.

| Metric | Count |
| --- | --- |
| Total rows audited | `70` |
| `source_integrity_status`: `VALID` | `37` |
| `source_integrity_status`: `VALID_WITH_NOTES` *(overlaps / reuse)* | `33` |
| `source_integrity_status`: `FAILED` | **`0`** |
| `ai_suggested_label`: `RELEVANT` | `24` |
| `ai_suggested_label`: `NOT_RELEVANT` | `41` |
| `ai_suggested_label`: `NEEDS_DISCUSSION` | **`5`** |
| `ai_confidence`: `HIGH` / `MEDIUM` / `LOW` | `49` / `16` / `5` |
| `agrees_with_proposed` (`1↔RELEVANT`, `0↔NOT_RELEVANT`) | `65` |
| `needs_discussion_or_diff` | **`5`** |
| `requires_human_attention`: `TRUE` / `FALSE` | **`36`** / `34` |

### Key Unresolved / Flagged Cases

1. **`NEEDS_DISCUSSION` (5 rows, highest priority for human review):**
   - `RR-016` & `RR-017` (`TQ04`, `proposed=1`, `sc-b054af6aaabcea54`): *Pushpendra Kumar Sinha* concerns an officer's criminal/service defense regarding an agenda note prepared for JSEB/RPCL — no general holding on when correspondence binds a PSU to arbitration or payment.
   - `RR-018` (`TQ04`, `proposed=0`, `sc-8dc1834aef48911f`): *Gujarat Electricity Board* holds a statutory licence's arbitration clause binds only parties to it and cannot be invoked against the non-party Board — borderline partial relevance.
   - `RR-022` (`TQ05`, `proposed=1`, `sc-737608da632f41d1`): Pure factual timeline of lease termination and 1980 injunction suit dismissed for non-prosecution — no limitation rule or holding.
   - `RR-027` (`TQ06`, `proposed=1`, `sc-71a194b827fe7b96`): Affidavit recital on pro-rata payout of Rs. 53,56,159/- and Customer Protection Fund — no arbitration rule or claim-filing time limit.
2. **Near-Duplicate / Overlapping Positive Chunks (programmatically verified):**
   - `RR-006` / `RR-007` (`TQ02`): **`1,497` chars overlap** (54-char shift; `100%` of `RR-007` is inside `RR-006`) — recommend deduplicating before any future retrain.
   - Other intra-question overlaps: `RR-061`/`RR-062` (`803`), `RR-041`/`RR-042` (`696`), `RR-031`/`RR-032` (`589`), `RR-036`/`RR-037` (`503`), `RR-011`/`RR-012` (`397`), `RR-051`/`RR-052` (`379`), `RR-066`/`RR-067` (`348`), `RR-001`/`RR-002` (`281`).
3. **Cross-Question Chunk Reuse:**
   - `RR-002` (`TQ01`, `proposed=1`) and `RR-034` (`TQ07`, `proposed=0`) share the exact passage `sc-f779aac6b4d00d4a:5759-7284`. Valid label per question, flagged for human awareness.
4. **Fact / Argument / High Court Order Positives (polarity or sufficiency risk):**
   - `RR-001`, `RR-002` (`TQ01`), `RR-006`, `RR-007` (`TQ02`), `RR-021` (`TQ05` — court says s.120 unnecessary to examine), `RR-026` (`TQ06` — omits time limit), `RR-031`, `RR-032` (`TQ07` — party contentions), `RR-041`, `RR-042` (`TQ09` — High Court's appealed ruling, not SC's prejudice-requirement holding!), `RR-046`, `RR-047` (`TQ10` — facts/show-cause notice), `RR-051`, `RR-052` (`VQ01` — LIC's pleading, not court ruling).
5. **Subtle Hard Negatives Flagged for Brief Check:** `RR-014` (`TQ03`, *Binapani Dei*), `RR-044` (`TQ09`, *A.L. Kalara* salary stoppage).

---

## 3. Phase 2 — Easy-Negative Reuse Audit & Replacement Candidates

- **Reused document:** `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`, *V.N. Ratheesh vs State Of Kerala*, 2006-07-06, criminal appeal against acquittal)
- **Exact reuse count:** **14 / 14** `easy_negative` rows across **both** `train` (`TQ01–TQ10`) and `val` (`VQ01–VQ04`):
  - Offsets `7653-8668`: **13 / 14** rows (`RR-005, 015, 020, 025, 030, 035, 040, 045, 050, 055, 060, 065, 070`)
  - Offsets `6424-7945`: **1 / 14** row (`RR-010`)
- **Material quality impact:** High shortcut-learning risk (a model can trivially learn to down-rank `V.N. Ratheesh` boilerplate) plus **easy-negative passage/family overlap between `train` and `val`**.
- **Output file:** [artifacts/stage05/dataset/easy_negative_replacement_candidates.csv](artifacts/stage05/dataset/easy_negative_replacement_candidates.csv)
- **Replacement pool verified:**
  - `155` eligible unused `train`-split judgment documents found (excluding `dev`, `public_eval`, `shared_public_reference`, blacklisted `sc-a2ed0c333c005b26` & `sc-74f1b1c23655d62b`, public reference docs, and every doc/family already in `all_pairs.jsonl`).
  - **14** distinct candidate documents from **14** distinct case families selected (1 per question `TQ01–TQ10`, `VQ01–VQ04`), skipping boilerplate counsel appearance headers (`RR-050` adjusted cleanly to offsets `6088-7072`).
  - All 14 passed `check_pair_for_leakage()` (`PASS`), exact offset slicing checks, and `0` target-question keyword hits in excerpt/title.
  - **`applied_automatically = FALSE`** on all 14 rows (no existing pair was replaced).

---

## 4. Phase 3 — Local Streamlit Human Confirmation Interface

- **File:** [app/review_app.py](app/review_app.py)
- **Launch command (from `VAIDH PROJECT`):**
  ```powershell
  .\.venv\Scripts\streamlit.exe run app/review_app.py
  ```
- **Features implemented:**
  - Live progress metrics (`Total Pairs`, `Confirmed Binary (TRUE)` vs `/ 60`, `Unreviewed`, `NEEDS_DISCUSSION`, `Overrides vs Proposed`) with explicit `NOT YET MET` status below 60.
  - Sidebar filter (`All (70)`, `Unreviewed`, `Needs Human Attention`, `AI NEEDS_DISCUSSION`, `Easy Negative Reuse`) and Prev/Next/Jump navigation.
  - Displays full `question`, **untruncated** `full_passage_text`, `document_id`, `case_family_id`, exact offsets, `proposed_label`, original rationale, AI triage panel (`ai_suggested_label`, `ai_confidence`, `ai_reason`, `source_integrity_status`, `requires_human_attention`), and read-only replacement suggestion reference for `easy_negative` rows.
  - Explicit decision form (`""` / `RELEVANT` / `NOT_RELEVANT` / `NEEDS_DISCUSSION`), mandatory `reviewer_notes` for overrides & `NEEDS_DISCUSSION`, explicit confirmation checkbox (unchecked by default — never auto-confirmed), atomic persistence **only** to `manual_review_working_copy.csv`.
  - Enforces privacy guard blocking `matter-a`, `matter-b`, `client_a`, `client_b`, `A-CEDAR-741`, `B-LOTUS-963`.

---

## 5. Phase 4 — Validation & Test Evidence

| Check | Result |
| --- | --- |
| `py_compile` (`app/review_app.py`, `tests/test_human_review_workflow.py`) | **PASSED** (`exit 0`) |
| `pytest tests/test_human_review_workflow.py -v` | **`7 passed in 0.81s`** |
| Streamlit `AppTest.from_file('app/review_app.py').run()` | **PASSED** — `0` exceptions; rendered `70` total, `0 / 60` confirmed, `70` unreviewed, `RR-001` |
| `scripts/validate_human_review.py --check-min-60` | **EXITED `1` (honest failure)** — `141` issues (`70` blank decisions, `70` blank confirmations, `0/60` confirmed) |
| `manual_review_sheet.csv` SHA-256 | `70a5b58c1f3e452976b3c46b70f650245c0a5fb46475e41236e50069118a7f76` *(unchanged)* |
| `manual_review_working_copy.csv` SHA-256 | `f36974ac8edccaeabfc8a3e65d27709cda14674a6887eb9d9dce9be76f36f014` *(unchanged)* |

---

## 6. Files Created

1. [artifacts/stage05/dataset/ai_review_results.csv](artifacts/stage05/dataset/ai_review_results.csv)
2. [artifacts/stage05/dataset/easy_negative_replacement_candidates.csv](artifacts/stage05/dataset/easy_negative_replacement_candidates.csv)
3. [app/review_app.py](app/review_app.py)
4. [tests/test_human_review_workflow.py](tests/test_human_review_workflow.py)
5. [STAGE05_HUMAN_REVIEW_PREPARATION_REPORT.md](STAGE05_HUMAN_REVIEW_PREPARATION_REPORT.md)

*(No original assignment files, `manual_review_sheet.csv`, `manual_review_working_copy.csv`, `all_pairs.jsonl`, Stage 03 frozen candidate pools, Stage 05 checkpoints, or public evaluation results were modified.)*

---

## 7. Remaining Human Actions Before Stage 06 / Any Retrain

1. Launch the local Streamlit review UI (`.\.venv\Scripts\streamlit.exe run app/review_app.py`).
2. Personally inspect the question + full passage for each pair — prioritizing the `5` `NEEDS_DISCUSSION` rows (`RR-016, RR-017, RR-018, RR-022, RR-027`), the near-duplicate `RR-006`/`RR-007`, and the `HC`/pleading/fact-only positives.
3. Explicitly record decisions, notes (mandatory for overrides / `NEEDS_DISCUSSION`), and tick `reviewer_confirmed = TRUE` for at least **60** binary pairs (ideally all `70`).
4. Run `.\.venv\Scripts\python.exe scripts/validate_human_review.py --check-min-60` and confirm exit code `0`.
5. Decide whether to apply the `14` replacement easy-negative candidates and deduplicate `RR-006`/`RR-007` in a **new** reviewed dataset file before authorizing any Stage 05 retrain or proceeding to Stage 06.
