# VAIDH — Stage 07 Report
## Meeting Semantic-Role Model Fine-Tuning, Evaluation & Client A Structured Minutes (Task 4.2)

**Date:** 2026-12-20  
**Status:** **`COMPLETED`** *(UI view pending Stage 09)*  
**Base Contextual Model:** `cross-encoder/ms-marco-MiniLM-L-6-v2` (6 layers, 384 hidden, ~22.7M params; local cache — zero downloads)  
**Selected Model (strictly on `dev` macro-F1):** **`finetuned_contextual`** (`dev macro-F1 = 0.7604`, `public_eval macro-F1 = 0.7349`)  
**`public_eval` Accessed During Training / Selection:** **`FALSE`**

> **Note on Backbone Choice:** A timing probe under tight free RAM (`2.47 GiB` available) showed `BAAI/bge-small-en-v1.5` (12 layers, 33.4M params) stalled >15 min without completing epoch 1 under `batch_size=32`. Switching to the 2× faster, lighter cached 6-layer encoder `cross-encoder/ms-marco-MiniLM-L-6-v2` (`batch_size=16`, `max_length=96`, `peak_ram = 1075.0 MiB`) completed all 3 full-weight epochs cleanly in `1,106.3s`.

---

## 1. Dataset Audit (`dataset_audit.json`, `label_distribution.json`)

| Split | Meetings | Annotated Spans | Overlap w/ Other Splits | Offset Errors | SHA-256 Errors | Malformed Spans |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `train` | **`80`** | **`3,893`** | `0` | `0` | `0` | `0` |
| `dev` | **`10`** | **`316`** | `0` | `0` | `0` | `0` |
| `public_eval` | **`10`** | **`337`** | `0` | `0` | `0` | `0` |
| **Total** | **`100`** | **`4,546`** | **`0`** | **`0`** | **`0`** | **`0`** |

- All **`12`** semantic-role classes present across every split (`0..11`).
- **`matter-a-meeting`** (`data/meetings/client_a_meeting.txt`, `45` spans) preserved strictly in **`public_eval`** — never used in training, tuning, or checkpoint selection.

---

## 2. Preprocessing & Training Configuration (`preprocessing_manifest.json`, `training_history.json`)

- **Observable input format:** `[speaker] <prev_120_chars> [TARGET] <exact_span> [/TARGET] <next_100_chars>` (zero gold labels, `origin`, `original_turn_id`, `split`, or references!).
- **Training mode:** **`full_weight_fine_tuning`** (AdamW, `lr=5e-5`, `weight_decay=0.01`, `batch_size=16`, `max_length=96`, `epochs=3`, `seed=42`, `grad_clip=1.0`, sqrt-dampened class-weighted `CrossEntropyLoss` computed strictly from `train` counts).

| Epoch | Train Loss | Epoch Time | Process RSS | `dev` Macro-F1 | `dev` Accuracy |
| ---: | ---: | ---: | ---: | ---: | ---: |
| `0` *(initial un-fine-tuned)* | — | — | — | `0.0160` | — |
| `1` | `2.1477` | `361.0s` | `882 MiB` | `0.1875` | `0.2848` |
| `2` | `1.3177` | `366.7s` | `714 MiB` | `0.6179` | `0.6551` |
| **`3` *(selected)*** | **`0.6680`** | `366.0s` | `667 MiB` | **`0.7604`** | **`0.7500`** |

- **Peak RAM:** `1,075.0 MiB` · **Total pipeline time:** `1,122.59s` (`~18.7 min`).

---

## 3. Model Selection (`dev`) & Frozen Public Evaluation (`10` meetings / `337` spans)

| Model | `dev` Macro-F1 | `public_eval` Macro-F1 (12-class equal) | `public_eval` Accuracy | Gain vs Initial | Gain vs TF-IDF |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Initial Un-Fine-Tuned (`MiniLM-L-6`)** | `0.0160` | `0.0179` | `0.1187` | — | — |
| **TF-IDF + LogisticRegression (balanced)** | `0.5444` | `0.5110` | `0.5163` | `+0.4931` | — |
| **Fine-Tuned Contextual (`MiniLM-L-6`, ep 3)** | **`0.7604`** | **`0.7349`** | **`0.7181`** | **`+0.7170`** | **`+0.2239`** |

*Checkpoint frozen strictly from `dev` macro-F1 (`0.7604 > 0.5444 > 0.0160`) BEFORE running `public_eval`.*

---

## 4. Per-Class Performance (`per_class_metrics.csv`, `confusion_matrix.json`)

| ID | Semantic Role | Support | TP | FP | FN | Precision | Recall | F1 |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `0` | `OTHER` | `34` | `20` | `20` | `14` | `0.5000` | `0.5882` | `0.5405` |
| `1` | **`FACT`** *(weakest)* | `41` | `3` | `4` | `38` | `0.4286` | `0.0732` | **`0.1250`** |
| `2` | **`LEGAL_REFERENCE`** | `16` | `16` | `0` | `0` | `1.0000` | `1.0000` | **`1.0000`** |
| `3` | `LEGAL_INTERPRETATION` | `13` | `9` | `0` | `4` | `1.0000` | `0.6923` | `0.8182` |
| `4` | **`DOCUMENT_STATUS`** *(low prec)* | `16` | `14` | `39` | `2` | `0.2642` | `0.8750` | **`0.4058`** |
| `5` | `ACTION_ITEM` | `58` | `49` | `7` | `9` | `0.8750` | `0.8448` | `0.8596` |
| `6` | **`DECISION`** *(moderate)* | `37` | `15` | `12` | `22` | `0.5556` | `0.4054` | **`0.4688`** |
| `7` | `RECOMMENDATION` | `45` | `41` | `3` | `4` | `0.9318` | `0.9111` | `0.9213` |
| `8` | `OPEN_QUESTION` | `24` | `23` | `1` | `1` | `0.9583` | `0.9583` | `0.9583` |
| `9` | `RISK` | `14` | `13` | `5` | `1` | `0.7222` | `0.9286` | `0.8125` |
| `10` | `SCHEDULED_EVENT` | `16` | `16` | `1` | `0` | `0.9412` | `1.0000` | `0.9697` |
| `11` | `DEADLINE` | `23` | `23` | `3` | `0` | `0.8846` | `1.0000` | `0.9388` |

**Honest Error Analysis:** `8/12` classes achieved **`F1 ≥ 0.81`**, led by `LEGAL_REFERENCE` (`1.0000`), `SCHEDULED_EVENT` (`0.9697`), and `OPEN_QUESTION` (`0.9583`). The main error mode is **`FACT` (`F1 = 0.1250`, `3/41` recall) over-predicted as `DOCUMENT_STATUS` (`39` FPs, `precision = 0.2642`)**, alongside moderate `DECISION` recall (`0.4054`). Full 12×12 matrix saved in [confusion_matrix.json](artifacts/stage07/confusion_matrix.json).

---

## 5. Structured Client A Minutes (`structured_client_a_minutes.json` / `.md`)

- Generated strictly from **predicted** semantic roles on `client_a_meeting.txt` (`45` spans), **100% offset-traceable** and **protected by `AccessGuard`** (`client_b_minutes_access_blocked: true`; zero Client B markers).
- **Worked well:** `M05` Meera / `10 April 2026`; `M07` Arjun / `11 April 2026`; `M12` Arjun / `Deadline: not stated`; `M10` demand-letter proposal isolated strictly under *Proposals / Suggestions (NOT Authorised Actions)*; `M11` non-authorisation decision preserved as restriction/deferral.
- **Honest downstream errors (from predicted roles):** `M01` intro sentence mislabeled as `ACTION_ITEM` (`Owner: not stated`, `Deadline: not stated`); `M04` `"Decision: we will use..."` labeled `ACTION_ITEM`; `M09` (`"ask for a readable copy"`) labeled `DECISION` instead of `ACTION_ITEM`. Zero invented assignees, dates, or commitments!

---

## 6. Privacy, Limitations & Artifacts

- **Limitations:** MS-MARCO ranking backbone adapted to 12 dialogue roles via 3 CPU epochs (`max_length=96`); training longer (4–5 epochs) or using a general-purpose dialogue/BERT encoder on GPU should reduce `FACT → DOCUMENT_STATUS` confusion and raise `DECISION` recall.
- **Artifacts:** `artifacts/stage07/{dataset_audit.json, label_distribution.json, preprocessing_manifest.json, baseline_metrics.json, training_history.json, model_selection.json, public_eval_metrics.json, confusion_matrix.json, per_class_metrics.csv, structured_client_a_minutes.json, structured_client_a_minutes.md, models/finetuned_contextual/}`.
- **Source code:** `vaidh/meeting_analysis/{dataset_audit.py, preprocessing.py, classifier.py, minutes_generator.py}`, `scripts/run_stage07.py`, `tests/test_stage07_meetings.py`.
