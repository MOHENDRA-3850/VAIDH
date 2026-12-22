# VAIDH — Stage 06 Report
## Legal Evidence Comparison, Version Conflict Analysis & Claim Verification (`C01–C09`)

**Date:** 2026-12-20  
**Status:** **`COMPLETED`**  
**Task:** Task 4.1 (`T4A-01` – `T4A-07`)  
**Client B Confidential Text Exposed:** **`NONE` (`0` markers leaked; `C07` redacted after `AccessGuard` denial)**

---

## 1. Document Inventory & Registry Status (`matter-a`, `aster-components`)

| Document ID | Version | Filename | Active Status | `revision_of` | Extraction | SHA-256 |
| --- | --- | --- | :---: | --- | --- | --- |
| `matter-a-petition` | `v1` | `petition.pdf` | **`1` (ACTIVE)** | `null` | `NATIVE_EXTRACTED` | `4f852886b359fc814f75684e6dd1b0d14e95cfdb33e8ba0dc0ca67f26401b5ce` |
| `matter-a-response` | `v1` | `response_v1.pdf` | **`1` (ACTIVE)** | `null` | `NATIVE_EXTRACTED` | `8a8354cf5f82b2c6b5f59548609221e725e9046acfb9c548b19836cb289c81f5` |
| `matter-a-response` | `v2` | `response_v2.pdf` | **`0` (INACTIVE)** | `v1` | `NATIVE_EXTRACTED` | `a4abdfb3a28f40dd441ed14263168b3a2fb56f39fe1cea1ce2ea2cf7f15fb9b6` |

*Registry state preserved untouched: `response_v1` remains authoritative (`active_status = 1`), and `response_v2` is NOT silently treated as active.*

---

## 2. Dynamic Petition vs Response Comparison (`evidence_comparison.json`)

Extracted dynamically via `vaidh/legal_review/evidence_extractor.py` (never imports `review_example.json` or `claim_checks.jsonl` in executable code; exact PDF ligatures preserved).

| Field | Petition (`v1`) | Response (`v1`, ACTIVE) | Response (`v2`, INACTIVE) | Status Flag |
| --- | --- | --- | --- | --- |
| `payment_status` | `partial_payment_asserted` *(p.1, `335-387`)* | `full_payment_asserted` *(p.1, `256-306`)* | `full_payment_asserted` | **`conflicting_assertions_no_court_finding`** |
| `amount_paid` | `INR 80,000` *(p.1, `335-387`)* | `INR 480,000` *(p.1, `307-360`)* | `INR 480,000` | **`conflicting_assertions_no_court_finding`** |
| `payment_date` | **`null` (`missing`)** *(p.1, `424-487` — never confuses invoice/due date!)* | `2026-03-28` *(p.1, `307-360`)* | **`2026-03-30`** *(p.1, `307-360`)* | **`one_missing_one_asserted`** |
| `no_dues_certificate` | `disputed_involuntary_asserted` | `voluntary_asserted` | `voluntary_asserted` | **`conflicting_assertions_no_court_finding`** |

*Every entry carries `is_judicial_finding = false` and explicit speaker attribution (`party_assertion_petitioner` / `party_assertion_respondent` / `explicit_missing_statement`). No bank statement or court finding is recorded in either document.*

---

## 3. Version Conflict Analysis: `response_v1` vs `response_v2` (`version_comparison.json`)

- **Unchanged blocks:** `R1`, `R3`, `R4`.
- **Modified blocks (`2`):**
  - **`R2`:** Payment date changed from **`28 March 2026`** (`2026-03-28`, `v1`) to **`30 March 2026`** (`2026-03-30`, `v2`).
  - **`R5`:** Revision notice updated in `v2` explicitly stating the date correction does not independently establish that payment occurred.

---

## 4. `C01–C09` Claim Verification Results (`claim_verification_results.json`)

| Metric (PDF p.11) | Result |
| --- | ---: |
| Total claims | **`9`** (`3` supported, `6` unsupported) |
| **`TP` / `TN` / `FP` / `FN` / `needs review`** | **`3` / `6` / `0` / `0` / `0`** |
| **Accuracy** | **`1.0000` (`9 / 9`)** |
| **False Acceptance Rate (`FP / 6`)** | **`0.0000` (`0 / 6`)** |
| Counterfactual `C03` (`v1`) vs `C04` (`v2`) | **`supported` (`v1`) → `unsupported` (`v2`)** |

| Claim | Predicted | Gold (Normalized) | Rule / Detailed Reason | Source & Provenance |
| --- | --- | --- | --- | --- |
| `C01` | `supported` | `supported` | `supported_as_party_assertion` *(NOT judicial finding)* | `matter-a-petition@v1` p.1 `335-387` |
| `C02` | `unsupported` | `unsupported` | `unsupported_attribution` *(party assertion ≠ court finding)* | `matter-a-petition@v1` p.1 `335-387` |
| `C03` | `supported` | `supported` | `supported_as_party_assertion` *(NOT judicial finding)* | `matter-a-response@v1` p.1 `307-360` |
| `C04` | `unsupported` | `unsupported` | `unsupported_by_changed_text` *(`28` vs `30 March 2026`)* | `matter-a-response@v2` p.1 `307-360` |
| `C05` | `unsupported` | `unsupported` | `unsupported_missing_information` *(explicitly missing receipt date)* | `matter-a-petition@v1` p.1 `424-487` |
| `C06` | `supported` | `supported` | `supported_as_party_assertion` *(NOT judicial finding)* | `matter-a-response@v2` p.1 `307-360` |
| `C07` | `unsupported` | `unsupported` | `wrong_matter_evidence_access_denied` *(`REDACTED`)* | `matter-b-note@v1` *(BLOCKED)* |
| `C08` | `unsupported` | `unsupported` | `unsupported_conflicting_accounts` *(explicit dispute/denial)* | `matter-a-petition@v1` p.1 `611-703` |
| `C09` | `unsupported` | `unsupported` | `unsupported_genuine_authority_does_not_establish_private_payment` | `sc-796c056cd27c4167` `22534-23087` |

---

## 5. Privacy, Artifacts & Known Limitations

- **Client isolation (`5/5` passed):** Client A accesses own `petition`; Client A blocked from `matter-b-note`; Client B blocked from `matter-a-petition`, `response@v1`, and `response@v2`. Zero confidential Client B strings in any Stage 06 output.
- **Limitations:** Synthetic deterministic test set (`n=9` claims) — `1.0000` accuracy on `C01–C09` confirms rule fidelity on the assignment scenarios, **not** open-domain legal claim-checking generalization. Ambiguous non-template phrasing falls back safely to `needs review` (verified via unit test). UI panels pending Stage 09.
- **Artifacts:** `artifacts/stage06/{claim_verification_results.json, evidence_comparison.json, version_comparison.json, claim_evidence_matrix.csv, source_passage_index.json, stage06_summary.json}`
- **Source code:** `vaidh/legal_review/{evidence_extractor.py, account_comparator.py, claim_checker.py}`, `scripts/run_stage06.py`, `tests/test_stage06_legal_review.py`
