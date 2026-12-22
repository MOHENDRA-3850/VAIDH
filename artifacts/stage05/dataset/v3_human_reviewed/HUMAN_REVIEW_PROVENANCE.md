# VAIDH Stage 05 — `v3_human_reviewed` Provenance

- **Human confirmation status:** **`100%` of active pairs (`65 / 65`) are genuinely human-confirmed binary decisions** from [manual_review_working_copy.csv](../manual_review_working_copy.csv) via the local Streamlit review UI (`app/review_app.py`).
- **Assignment ≥60 manually checked requirement:** **`MET` (`65 / 60` active; `70 / 70` total reviewed before deduplication & leakage exclusion).**
- **AI-generated replacement candidates:** **NONE** included in `v3_human_reviewed/` (AI candidates are never classified as human-confirmed).
- **Authorized correction applied:** `RR-001` `reviewer_decision` corrected `NOT_RELEVANT` → `RELEVANT` per explicit user authorization matching verbatim `reviewer_notes` (`'Agree with proposed label...'`). Logged in [reviewer_correction_log.json](reviewer_correction_log.json).
- **Human overrides applied (`6` total after RR-001 fix):** `RR-002` (`1→0`), `RR-016` (`1→0`), `RR-017` (`1→0`), `RR-018` (`0→1`), `RR-022` (`1→0`), `RR-027` (`1→0`).
- **Exclusions (`5` rows, all logged in [excluded_pairs.json](excluded_pairs.json)):**
  - `RR-007` (`TQ02`, `train`): near-duplicate (`1,497/1,497` chars inside `RR-006`).
  - `RR-055, RR-060, RR-065, RR-070` (`VQ01–VQ04`, `val`): `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`) dropped from `val` to achieve STRICT `0` train/val case-family & exact-passage overlap while keeping `65 ≥ 60` human-confirmed pairs.
- **Known train-side limitation:** `sc-fe54c077efe58bec` remains present in `10` `train` easy negatives (`9×` chunk `7653-8668`, `1×` chunk `6424-7945`), flagged `train_shortcut_risk_flag = REUSED_EASY_NEGATIVE_DOC_IN_TRAIN_ONLY`. Recommend comparing full `49` train rows vs `39` non-`V.N. Ratheesh` rows as a controlled ablation once training is approved.
- **Protected files unchanged:** `manual_review_sheet.csv`, Stage 05 v1/v2 datasets & checkpoints, Stage 03 candidate pools, Stage 04 graph, and `public_eval` remain SHA-256 unchanged.
