# VAIDH Stage 05 — `v2_ai_assisted` Label Provenance

> **CRITICAL DISCLOSURE:** Every label in `artifacts/stage05/dataset/v2_ai_assisted/` is **AI-assisted** and **NOT human-confirmed** (`human_confirmed = false`, `reviewer_confirmed = PENDING` on every row). The assignment requirement of **≥60 genuinely human-checked pairs** remains **UNMET (`0 / 60`)**.

## Lineage
- **Base source:** `artifacts/stage05/dataset/all_pairs.jsonl` (unchanged SHA-256)
- **Audit inputs:** `artifacts/stage05/AI_REVIEW_DECISION_REPORT.md`, `ai_review_recommendations.csv`, `proposed_dataset_corrections.json`, `easy_negative_replacement_candidates.csv`
- **Verification method tag:** `ai_assisted_v2_pending_human_confirmation`

## Summary of Transformations Applied in v2 (Non-Destructive Copy)
- **Replaced easy negatives (`14`):** Removed `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`) from all 14 rows (`RR-005..RR-070`) and substituted 14 distinct unused `train`-split judgments verified unrelated in full-text audit.
- **Excluded near-duplicate (`1`):** `RR-007` (`TQ02`) — 100% contained inside `RR-006` (54-char shift, `1,497` chars overlap).
- **Held unresolved (`5`, `label: null` in `unresolved_pairs.json`):** `RR-016`, `RR-017`, `RR-018`, `RR-022`, `RR-027` — no binary label forced.
- **Retained with updated honest rationales (`13`):** `RR-001, 002, 006, 021, 026, 031, 032, 041, 042, 046, 047, 051, 052` (with `polarity_risk_flag = HIGH_APPEALED_HC_ORDER` on `RR-041` and `RR-042`).
- **Retained with flags:** `RR-034` (cross-question reuse with `RR-002` inside `train`), `RR-014` & `RR-044` (subtle hard negatives), `RR-008, 059, 064` (deferred optional stronger hard negatives).

## Zero-Leakage Guarantee
- `origin_case_family_id` overlap (`train` vs `val`): **`0`**
- Passage `case_family_id` overlap (`train` vs `val`): **`0`** *(fixed from v1!)*
- Exact passage SHA-256 overlap (`train` vs `val`): **`0`**
- `public_eval` (`Q01–Q10`) documents / 80-char substrings / blacklist docs: **`0` violations**
- Private Client A / Client B markers: **`0`**
