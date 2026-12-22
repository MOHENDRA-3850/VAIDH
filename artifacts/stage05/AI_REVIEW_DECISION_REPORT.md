# VAIDH — Stage 05 AI-Assisted Review Decision Report

**Generated:** 2026-12-20  
**Scope:** Complete, source-grounded AI-assisted review package for all `70` relevance pairs (`RR-001`–`RR-070`) + audit of all `14` easy-negative replacement candidates.  
**CRITICAL DISCLOSURE:** **AI-assisted review is NOT human review.** Every row in [ai_review_recommendations.csv](dataset/ai_review_recommendations.csv) has `reviewer_confirmed = PENDING`. Zero human confirmations exist (`0 / 70`). The assignment requirement of **≥60 genuinely human-checked pairs** is **NOT YET MET**.

---

## 1. Executive Summary & Status Separation

| Category | Status | Exact Count / Detail |
| --- | --- | --- |
| **AI-assisted recommendations** *(NOT human review)* | **COMPLETED** | `70 / 70` complete passages checked (`24 RELEVANT`, `41 NOT_RELEVANT`, `5 NEEDS_DISCUSSION`) |
| **Human-confirmed pairs** | **PENDING** | **`0 / 70`** (`reviewer_confirmed = PENDING` on all `70` rows; `manual_review_working_copy.csv` untouched) |
| **Unresolved / needs human attention** | **OPEN** | **`36 / 70`** flagged `needs_human_attention = TRUE` (`5` ambiguous, `14` reused easy negatives, `17` overlap/fact/HC/pleading/subtle) |
| **Dataset corrections proposed** *(NOT applied)* | **PROPOSED** | **`37`** structured proposals in [proposed_dataset_corrections.json](dataset/proposed_dataset_corrections.json) (`applied = false`) |
| **Requirements still unmet** | **OPEN** | ≥60 human-confirmed binary pairs (`0/60`), fixing `sc-fe54c077efe58bec` reuse & `RR-007` near-duplicate before any retrain, Stage 06–10 |

### Distribution Breakdown
- **AI Recommended Labels:** `RELEVANT=24`, `NOT_RELEVANT=41`, `NEEDS_DISCUSSION=5`
- **Confidence:** `HIGH=49`, `MEDIUM=16`, `LOW=5`
- **Recommended Dispositions:** `EXCLUDE_DUPLICATE_OVERLAP=1`, `HOLD_NEEDS_HUMAN_DECISION=5`, `REPLACE_EASY_NEGATIVE=14`, `RETAIN_FOR_HUMAN_REVIEW=34`, `RETAIN_PRIORITY_HUMAN_CHECK=16`
- **Legal Evidence Types:** `CONTRACT_CLAUSE_AND_PARTY_SUBMISSION=1`, `CROSS_Q_REUSED_HARD_NEGATIVE=1`, `DIFFERENT_STATUTE_LIMITATION=1`, `FACTUAL_BACKGROUND_AND_AGENDA_NOTE=1`, `FACTUAL_BACKGROUND_AND_CHRONOLOGY=3`, `FACTUAL_BACKGROUND_AND_RULE_SUMMARY=1`, `HEADNOTE_HOLDING_SUMMARY=1`, `HIGH_COURT_ORDER_AND_PARTY_SUBMISSION=2`, `HIGH_COURT_ORDER_RECITAL=2`, `INQUIRY_OFFICER_REMARK=1`, `ISSUE_DISPOSITION_DECLINED=1`, `ISSUE_FRAMING_AND_RULE_EXCERPT=1`, `LOWER_AUTHORITY_ORDER_AND_REPLY=1`, `PARTY_AFFIDAVIT_RECITAL=1`, `PARTY_SUBMISSION_AND_STATUTORY_PROVISION=1`, `PARTY_SUBMISSION_BOTH_SIDES=1`, `PARTY_SUBMISSION_OR_PLEADING=2`, `PROCEDURAL_HISTORY_AND_FACTS=2`, `PROCEDURAL_HISTORY_AND_PARTY_SUBMISSION=1`, `PROCEDURAL_HISTORY_AND_SC_PRECEDENT=1`, `PROCEDURAL_HISTORY_OTHER_LEASE=1`, `RELATED_ARBITRATION_PROCEDURE=1`, `RELATED_CONTRACT_TRANSFERABILITY=1`, `RELATED_INSURANCE_TRIBUNAL_CASE=1`, `RELATED_IPC_COMPARISON=1`, `RELATED_LEASE_TRANSFER_FACTS=1`, `RELATED_LIMITATION_CONCEPT=2`, `RELATED_PRINCIPLE_DIFFERENT_FORUM=1`, `RELATED_SERVICE_RULE_EXCERPT=1`, `RELATED_SPECIFIC_PERFORMANCE_APPEAL=1`, `RELATED_SPECIFIC_PERFORMANCE_TERMS=1`, `SC_HOLDING_AND_REASONING=4`, `SC_HOLDING_CITATION=1`, `STATUTORY_PROVISION_EXCERPT=2`, `UNRELATED_CASE_PRINCIPLE=1`, `UNRELATED_CRIMINAL_PROCEDURE=1`, `UNRELATED_EASY_NEGATIVE=14`, `UNRELATED_ELECTORAL_REGISTRATION=1`, `UNRELATED_IPC_SENTENCING=1`, `UNRELATED_MUNICIPAL_BYELAW=1`, `UNRELATED_OTHER_TRIBUNAL=1`, `UNRELATED_PENSION_RULE=1`, `UNRELATED_SERVICE_RULE_HISTORY=1`, `UNRELATED_STATUTORY_CONSTRUCTION=1`, `UNRELATED_STATUTORY_DISCUSSION=1`, `UNRELATED_SUSPENSION_ORDER=1`

---

## 2. Diagnostic Issue Catalog (Task E)

### E1. Positive Passages Likely NOT Actually Relevant / Lacking Legal Rule (`proposed=1`)
- **`RR-016`** (`TQ04`, `sc-b054af6aaabcea54`): Officer's agenda note inside a criminal/service defense case — states no rule on when correspondence binds a PSU.
- **`RR-017`** (`TQ04`, `sc-b054af6aaabcea54`): Factual chronology of JSEB/RPCL extension meetings and letters — no judicial holding.
- **`RR-022`** (`TQ05`, `sc-737608da632f41d1`): Pure 1977–1985 lease-termination timeline — zero limitation rule or statutory period.
- **`RR-027`** (`TQ06`, `sc-71a194b827fe7b96`): Affidavit recital of Rs. 53,56,159/- pro-rata payout — no arbitration governance rule or claim time limit.

### E2. Negative Passages Possibly Actually Relevant (`proposed=0`)
- **`RR-018`** (`TQ04`, `sc-8dc1834aef48911f`): *Gujarat Electricity Board* explicitly holds an arbitration clause in a statutory licence binds only parties to it and cannot be invoked against the non-party Board — arguably partially answers when arbitration binds a public sector body (marked `NEEDS_DISCUSSION`).
- *Subtle negatives checked and kept `NOT_RELEVANT` (`MEDIUM`, flagged for brief human check):* **`RR-014`** (`TQ03`, *Binapani Dei* Rule 13 Explanation) and **`RR-044`** (`TQ09`, *A.L. Kalara* enquiry officer remark on total salary stoppage).

### E3. Questionable Proposed Labels (`5` `NEEDS_DISCUSSION` + `2` polarity-risk HC recitals)
- `RR-016`, `RR-017`, `RR-018`, `RR-022`, `RR-027` (detailed above).
- **`RR-041` & `RR-042`** (`TQ09`, `sc-2844eb1ef658b157`): Both recite the **High Court's appealed ruling** that non-payment vitiated the enquiry — NOT the Supreme Court's prejudice-requirement holding. High polarity-confusion risk.

### E4. Reused Passages, Overlapping Chunks & Family Reuse
- **Easy-negative reuse (`14/14` rows across `train` & `val`):** `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`, *V.N. Ratheesh vs State Of Kerala*): chunk `7653-8668` reused **`13x`** (`RR-005, 015, 020, 025, 030, 035, 040, 045, 050, 055, 060, 065, 070`); chunk `6424-7945` used **`1x`** (`RR-010`). Violates strict passage/family disjointness between `train` and `val`.
- **Near-duplicate positive chunk:** **`RR-006` / `RR-007`** (`TQ02`, `sc-2a0201a6338e4e2f`): **`1,497` chars overlap** (54-char shift; `100%` of `RR-007` is inside `RR-006`). Recommend excluding `RR-007`.
- **Other intra-question positive overlaps (programmatically verified):** `RR-061`/`RR-062` (`803` chars), `RR-041`/`RR-042` (`696`), `RR-031`/`RR-032` (`589`), `RR-036`/`RR-037` (`503`), `RR-011`/`RR-012` (`397`), `RR-051`/`RR-052` (`379`), `RR-066`/`RR-067` (`348`), `RR-001`/`RR-002` (`281`).
- **Cross-question chunk reuse:** **`RR-002`** (`TQ01`, `proposed=1`) and **`RR-034`** (`TQ07`, `proposed=0`) share `sc-f779aac6b4d00d4a:5759-7284`.

### E5. Passages That Are Only Party Assertions, Facts, or Procedural/Lower-Court Recitals
- **Facts / Procedural History only (`7`):** `RR-001`, `RR-002`, `RR-016`, `RR-017`, `RR-022`, `RR-026` (mixed rule summary), `RR-046`.
- **Party Submissions / Pleadings / Affidavits (`5`):** `RR-027` (affidavit), `RR-031` (appellant contention), `RR-032` (both sides' arguments), `RR-051` & `RR-052` (LIC defense pleading).
- **Appealed HC / Lower Authority Orders (`5`):** `RR-006`, `RR-007` (Gujarat HC + counsel), `RR-041`, `RR-042` (High Court order appealed to SC), `RR-047` (show-cause notice + reply + Rule 15 order).
- **Court Declines to Decide Issue (`1`):** `RR-021` (Port of Kandla says s.120 Major Ports Act is `'unnecessary to examine'`).

### E6. Holdings / Evidence-Type Mismatches in Original Sheet Rationales
- None of the passages are mis-parsed raw text, **but** the generic template rationales in `manual_review_sheet.csv` over-claim *'Directly discusses/addresses [legal rule]'* on **`13` positive passages** (`RR-001, 002, 006, 021, 026, 031, 032, 041, 042, 046, 047, 051, 052`) plus the `4` questionable positives (`RR-016, 017, 022, 027`). Notably, **`RR-041`/`RR-042`** treat an *appealed High Court holding* as if it stated the Supreme Court's prejudice-requirement rule, and **`RR-051`/`RR-052`** treat *LIC's party pleading* as settled jurisdiction law. **`RR-056`** is a headnote summarizing a holding (valid, paired with operative body text `RR-057`).

---

## 3. Audit of 14 Easy-Negative Replacement Candidates (Task F — Full Excerpts Checked)

All 14 candidate passages from [easy_negative_replacement_candidates.csv](dataset/easy_negative_replacement_candidates.csv) were read in **full** directly from the clean corpus (`data/clean_corpus/documents.jsonl`). **None** were applied automatically (`applied_automatically = FALSE`). All 14 are `train`-split judgments, distinct across both `document_id` and `case_family_id`, excluded from `all_pairs.jsonl` and blacklists, and `PASS` the anti-leakage guard.

| Row | Q | Split | Candidate Doc ID | Family ID | Title (Date) | Offsets | Legal Relevance Risk Audit |
| --- | --- | --- | --- | --- | --- | --- | --- |
| RR-005 | TQ01 | train | `sc-012e230ed552c956` | `family-c571e9f6cbbf53eb` | State Of Punjab And Ors. vs Gamdoor Singh (1997-08-05) | `2046-3102` | **`SAFE_RECOMMENDED`** — States Reorganisation Act s.115(7) service conditions. Zero relevance to forward-contract arbitration. |
| RR-010 | TQ02 | train | `sc-02cb57b113ddae02` | `family-33e1f2303dc90777` | U.P. Sales Tax Service Association vs Taxation Bar Association, Agra & Ors (1995-09-01) | `11046-12184` | **`SAFE_RECOMMENDED_MINOR_NOTE`** — Contempt/scandalising court or tribunal (U.P. Sales Tax Service Assn). Zero relevance to Art. 227 arbitration; minor generic mention of 'judicial review' / 'quasi-judicial authority'. |
| RR-015 | TQ03 | train | `sc-05ba6395aafad5d9` | `family-b25b63a33569035a` | Sompal Singh vs Sunil Rathi & Anr (2004-11-03) | `5576-6694` | **`SAFE_RECOMMENDED`** — Criminal bail cancellation / U.P. Gangsters Act (Sompal Singh). Zero relevance to compulsory retirement / Art. 311(2). |
| RR-020 | TQ04 | train | `sc-06e98281786c17f0` | `family-91d96c2fa6dbc7fc` | The State Of Punjab vs Surja Ram (1995-08-09) | `6959-8029` | **`SAFE_RECOMMENDED`** — Murder trial acquittal / eyewitness contradiction (State of Punjab vs Surja Ram). Zero relevance to PSU contractual/arbitration duties. |
| RR-025 | TQ05 | train | `sc-0e410fd32f88f37a` | `family-c81860873d9aa7cf` | Muthuramalingam & Ors vs State Rep.By Insp.Of Police (2016-12-09) | `7878-8825` | **`SAFE_RECOMMENDED`** — Criminal murder & weapon recovery Exh.29 (Muthuramalingam). Zero relevance to port lease limitation. |
| RR-030 | TQ06 | train | `sc-0ec834ea4103d039` | `family-373b4df3a16327d6` | Amrit Lal Gupta vs Smt. Budhwanti (1989-12-01) | `1220-2288` | **`SAFE_RECOMMENDED`** — Landlord-tenant residential eviction/possession (Amrit Lal Gupta). Zero relevance to stock exchange bye-laws. |
| RR-035 | TQ07 | train | `sc-0edf5ac18a05548e` | `family-4b871fdcad340555` | Binoy Kumar Mishra vs State Of Jharkhand And Anr (2017-03-31) | `16920-18063` | **`SAFE_RECOMMENDED`** — Criminal penal-statute strict construction / s.313 Cr.P.C. (Binoy Kumar Mishra). Zero relevance to executing court going behind award decree. |
| RR-040 | TQ08 | train | `sc-1092492e858b2ace` | `family-477ff05ee4f654cb` | Surya Kant Roy vs Imamul Hai Khan (1975-03-12) | `4795-5844` | **`SAFE_RECOMMENDED`** — Bihar & Orissa Mining Settlement Act — Mines Board of Health (Surya Kant Roy). Zero relevance to s.14 Limitation Act (note: unrelated to TQ10 as assigned to TQ08). |
| RR-045 | TQ09 | train | `sc-10cf092d7ab21198` | `family-b1350036e3e1e211` | State Of Gujarat And Anr vs Hon'Ble High Court Of Gujarat (1998-09-24) | `13098-14156` | **`SAFE_RECOMMENDED_MINOR_NOTE`** — Prisoners' hard labour / Art. 23 forced labour & minimum wages (State of Gujarat vs HC). Zero relevance to disciplinary enquiry subsistence allowance; minor generic phrase 'remuneration' / 'labour or service'. |
| RR-050 | TQ10 | train | `sc-121050e87c0964eb` | `family-6e808f497e685df6` | State Of Haryana Etc. Etc vs Shamsher Jang Bahadur Etc. Etc (1972-04-19) | `6088-7072` | **`SAFE_RECOMMENDED`** — Clerk reversion / promotion rules under States Reorganisation Act (State of Haryana vs Shamsher Jang Bahadur). Clean substantive excerpt (offsets 6088-7072). Zero relevance to mining lease / shareholding transfer. |
| RR-055 | VQ01 | val | `sc-122e8bffe47141a6` | `family-4190836a91a18b26` | Maharashtra Girni Kamgar Union vs S. Bhattacharji And Ors (1999-08-31) | `20662-21676` | **`SAFE_RECOMMENDED`** — BIR Act representative textile union (Maharashtra Girni Kamgar Union). Zero relevance to controlled life insurance business tribunal. |
| RR-060 | VQ02 | val | `sc-12cb93e0f0bcbd28` | `family-1af65b5a2ce293cd` | United Bank Of India vs Sh. Naresh Kumar And Ors (1996-09-18) | `4149-5269` | **`SAFE_RECOMMENDED_MINOR_NOTE`** — Bank loan recovery & authority to sign plaint (United Bank of India vs Naresh Kumar). Zero relevance to Registration Act pre-emption; minor generic phrase 'execution of relevant documents' (loan docs, not sale deed). |
| RR-065 | VQ03 | val | `sc-12cdd066553770a3` | `family-e48976dafd3838e8` | Commissioner Of Sales Tax vs Northern Railway Catering Department ... (1994-07-14) | `958-2066` | **`SAFE_RECOMMENDED`** — Sales tax on railway catering/restaurant food supply (CST vs Northern Railway). Zero relevance to IPC ss.326A/326B acid-attack offences. |
| RR-070 | VQ04 | val | `sc-136cc12d6adecfe4` | `family-dacf4706b6cc6916` | The Technological Institute Of ... vs Workmen And Ors. (1972-03-08) | `2155-3270` | **`SAFE_RECOMMENDED_MINOR_NOTE`** — Industrial Tribunal adjournments shutting out management evidence (Technological Institute vs Workmen). Zero relevance to specific performance deposit time extension; minor generic words 'award' and 'two years'. |

**Recommendation:** **All 14 candidates are safe to adopt** as replacements for `sc-fe54c077efe58bec` *in a new post-human-review dataset version* (not overwriting originals). Four rows (`RR-010`, `RR-045`, `RR-060`, `RR-070`) carry minor generic legal vocabulary notes explicitly documented above, with zero substantive legal relevance to their target questions.

---

## 4. Complete Pair-by-Pair AI Decision Matrix (`RR-001`–`RR-070`, Task D)

> Every row below reflects AI-assisted inspection of the **complete passage text**. `reviewer_confirmed = PENDING` on all `70` rows.

### RR-001 — TQ01 (`train` | `positive` | proposed=`1` → AI=`RELEVANT` | `MEDIUM`)
- **Source:** `sc-f779aac6b4d00d4a` (`family-5051b78ed81fd246`), offsets `4574-6040` (`1466` chars)
- **Question:** Can an arbitration clause survive if the underlying forward contract itself is declared illegal or void by statute?
- **Passage Summary:** Khardah Co. appeal header noting Calcutta HC set aside a Rs. 41,250 award because the jute forward contract breached the Oct 29, 1953 notification; introduces Clause 14 arbitration agreement.
- **Recommended Label:** `RELEVANT` · **Confidence:** `MEDIUM` · **Ambiguous:** `YES` · **Evidence Type:** `PROCEDURAL_HISTORY_AND_FACTS`
- **Explanation:** On-topic dispute framing from Khardah Co., but contains only appeal caption, facts, and Clause 14 summary—NOT the Supreme Court's holding on whether the arbitration clause survives illegality. The original sheet reason overstates this as directly discussing the rule.
- **Overlap / Reuse:** `OVERLAPS_RR-002(281_CHARS)` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_PRIORITY_HUMAN_CHECK` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-002 — TQ01 (`train` | `positive` | proposed=`1` → AI=`RELEVANT` | `MEDIUM`)
- **Source:** `sc-f779aac6b4d00d4a` (`family-5051b78ed81fd246`), offsets `5759-7284` (`1525` chars)
- **Question:** Can an arbitration clause survive if the underlying forward contract itself is declared illegal or void by statute?
- **Passage Summary:** Continuation of Khardah Co. facts: delivery default, arbitration under Clause 14, award filed under s.14(2), respondent's s.33 application claiming contract/award are void, Single Judge dismissal, Division Bench appeal.
- **Recommended Label:** `RELEVANT` · **Confidence:** `MEDIUM` · **Ambiguous:** `YES` · **Evidence Type:** `PROCEDURAL_HISTORY_AND_FACTS`
- **Explanation:** Topically tied to TQ01's dispute, yet strictly procedural history omitting the SC holding. Overlaps RR-001 by 281 chars and is reused verbatim as hard_negative RR-034 under TQ07.
- **Overlap / Reuse:** `OVERLAPS_RR-001(281_CHARS); CROSS_Q_REUSE(RR-034)` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_PRIORITY_HUMAN_CHECK` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-003 — TQ01 (`train` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-649bcb272dd36a69` (`family-bfe866159cbd524f`), offsets `12883-14389` (`1506` chars)
- **Question:** Can an arbitration clause survive if the underlying forward contract itself is declared illegal or void by statute?
- **Passage Summary:** Indian Thermal Power excerpt analyzing s.43A Electricity (Supply) Act and distinguishing statutory contracts from mutually agreed terms.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_STATUTORY_DISCUSSION`
- **Explanation:** Shares lexical terms ('contract', 'statute', 'notification') but never discusses arbitration clauses or illegal forward contracts. Valid hard negative.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-004 — TQ01 (`train` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-2b81e6d39b3451b3` (`family-c05fc5abaaa2c70a`), offsets `66395-67786` (`1391` chars)
- **Question:** Can an arbitration clause survive if the underlying forward contract itself is declared illegal or void by statute?
- **Passage Summary:** A.L. Kalara excerpt referencing Dr. S.B. Dutt (arbitrator cannot enforce personal-service contract under Specific Relief Act) and public-employment reinstatement/natural justice contentions.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_CASE_PRINCIPLE`
- **Explanation:** Strong hard negative: shares 'arbitrator', 'award', 'contract', and 'void', yet addresses personal-service enforcement and public employment termination rather than forward-contract illegality.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-005 — TQ01 (`train` | `easy_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`), offsets `7653-8668` (`1015` chars)
- **Question:** Can an arbitration clause survive if the underlying forward contract itself is declared illegal or void by statute?
- **Passage Summary:** V.N. Ratheesh criminal appeal against acquittal (standard of review for setting aside acquittal; bail bonds cancelled).
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_EASY_NEGATIVE`
- **Explanation:** Unrelated criminal judgment. However, document sc-fe54c077efe58bec is reused across all 14 easy negatives (13x identical chunk 7653-8668) spanning train and val; replace with distinct train-only candidate sc-012e230ed552c956.
- **Overlap / Reuse:** `REUSED_EASY_NEG_CHUNK(13x_TRAIN_VAL)` · **Leakage:** `PASS_PUBLIC_REF_CHECK; NOTE_TRAIN_VAL_EASY_NEG_FAMILY_OVERLAP`
- **Suggested Action:** `REPLACE_EASY_NEGATIVE` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-006 — TQ02 (`train` | `positive` | proposed=`1` → AI=`RELEVANT` | `MEDIUM`)
- **Source:** `sc-2a0201a6338e4e2f` (`family-8d7e404719b57e7b`), offsets `4206-5757` (`1551` chars)
- **Question:** When can a High Court exercise supervisory jurisdiction under Article 227 over orders passed in arbitration proceedings?
- **Passage Summary:** Deep Industries excerpt summarizing Gujarat HC's Art. 227 order setting aside Ahmedabad City Civil Court s.17 stay, followed by appellant counsel Mukul Rohatgi's argument on ss.5 and 37 Arbitration Act.
- **Recommended Label:** `RELEVANT` · **Confidence:** `MEDIUM` · **Ambiguous:** `YES` · **Evidence Type:** `HIGH_COURT_ORDER_AND_PARTY_SUBMISSION`
- **Explanation:** Directly concerns Art. 227 review of arbitration orders, but contains only the appealed HC summary and appellant's submission—NOT the SC's legal holding/test. Heavily overlaps RR-007 (1,497 chars).
- **Overlap / Reuse:** `NEAR_DUPLICATE_OF_RR-007(1497_CHARS)` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_PRIORITY_HUMAN_CHECK` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-007 — TQ02 (`train` | `positive` | proposed=`1` → AI=`RELEVANT` | `LOW`)
- **Source:** `sc-2a0201a6338e4e2f` (`family-8d7e404719b57e7b`), offsets `4260-5757` (`1497` chars)
- **Question:** When can a High Court exercise supervisory jurisdiction under Article 227 over orders passed in arbitration proceedings?
- **Passage Summary:** Near-identical shifted window of Deep Industries starting 54 chars after RR-006 ('25.07.2018, the High Court of Gujarat...').
- **Recommended Label:** `RELEVANT` · **Confidence:** `LOW` · **Ambiguous:** `YES` · **Evidence Type:** `HIGH_COURT_ORDER_AND_PARTY_SUBMISSION`
- **Explanation:** 100% of RR-007 (1,497/1,497 chars) is contained inside RR-006 (54-char offset shift). Same HC summary and counsel argument with zero SC holding; propose excluding as near-duplicate overlap.
- **Overlap / Reuse:** `NEAR_DUPLICATE_OF_RR-006(1497_CHARS)` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `EXCLUDE_DUPLICATE_OVERLAP` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-008 — TQ02 (`train` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-178004e364ede1c0` (`family-04ccc1243f7da3bf`), offsets `10844-12568` (`1724` chars)
- **Question:** When can a High Court exercise supervisory jurisdiction under Article 227 over orders passed in arbitration proceedings?
- **Passage Summary:** Chandi Puliya order remitting criminal discharge application under Section 227 Cr.P.C. read with Section 300(1) Cr.P.C.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_CRIMINAL_PROCEDURE`
- **Explanation:** Lexical trap only ('227' and 'High Court' refer to Cr.P.C. discharge, not Article 227 supervisory jurisdiction over arbitration). Weak hard negative semantically, clear label 0.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-009 — TQ02 (`train` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-6e67584e2c0476ab` (`family-d431ef773c46bae1`), offsets `14803-16300` (`1497` chars)
- **Question:** When can a High Court exercise supervisory jurisdiction under Article 227 over orders passed in arbitration proceedings?
- **Passage Summary:** Gauri Shanker framing HC supervisory jurisdiction under Articles 226 and 227 over Labour Court findings of fact and backwages (non-production of muster rolls).
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `RELATED_PRINCIPLE_DIFFERENT_FORUM`
- **Explanation:** Excellent hard negative: genuinely addresses Article 227 supervisory jurisdiction, but over a Labour Court award rather than arbitration proceedings.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-010 — TQ02 (`train` | `easy_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`), offsets `6424-7945` (`1521` chars)
- **Question:** When can a High Court exercise supervisory jurisdiction under Article 227 over orders passed in arbitration proceedings?
- **Passage Summary:** V.N. Ratheesh criminal appeal principles (two views on evidence; presumption favouring acquittal).
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_EASY_NEGATIVE`
- **Explanation:** Unrelated criminal judgment. Uses a different chunk (6424-7945) of the same reused easy-negative document sc-fe54c077efe58bec (train/val family overlap); replace with distinct candidate sc-02cb57b113ddae02.
- **Overlap / Reuse:** `REUSED_EASY_NEG_DOC(14x_TRAIN_VAL_FAMILY)` · **Leakage:** `PASS_PUBLIC_REF_CHECK; NOTE_TRAIN_VAL_EASY_NEG_FAMILY_OVERLAP`
- **Suggested Action:** `REPLACE_EASY_NEGATIVE` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-011 — TQ03 (`train` | `positive` | proposed=`1` → AI=`RELEVANT` | `HIGH`)
- **Source:** `sc-fd3ffa5f4f8b0112` (`family-c35ef6b31af7a22b`), offsets `9082-10552` (`1470` chars)
- **Question:** Does compulsory retirement of a government servant before superannuation amount to dismissal requiring Article 311(2) notice?
- **Passage Summary:** Saubhagchand M. Doshi quoting R.165-A rationale (impaired efficiency/corruption after 25 yrs service or age 50) and respondent's challenge that pre-superannuation retirement violates Art. 311(2).
- **Recommended Label:** `RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `ISSUE_FRAMING_AND_RULE_EXCERPT`
- **Explanation:** Directly frames the legal rule and Art. 311(2) question. Minor 397-char overlap with RR-012; clear positive.
- **Overlap / Reuse:** `OVERLAPS_RR-012(397_CHARS)` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-012 — TQ03 (`train` | `positive` | proposed=`1` → AI=`RELEVANT` | `HIGH`)
- **Source:** `sc-fd3ffa5f4f8b0112` (`family-c35ef6b31af7a22b`), offsets `10155-11492` (`1337` chars)
- **Question:** Does compulsory retirement of a government servant before superannuation amount to dismissal requiring Article 311(2) notice?
- **Passage Summary:** Saubhagchand M. Doshi citing Shyam Lal v. State of UP holding compulsory retirement does not amount to dismissal or removal under Art. 311(2).
- **Recommended Label:** `RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `SC_HOLDING_CITATION`
- **Explanation:** Explicitly states controlling Supreme Court precedent answering TQ03 directly. Minor 397-char overlap with RR-011; strong positive.
- **Overlap / Reuse:** `OVERLAPS_RR-011(397_CHARS)` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-013 — TQ03 (`train` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-dbf4fc5fb3102d53` (`family-453a93da9f09fcc6`), offsets `63046-64370` (`1324` chars)
- **Question:** Does compulsory retirement of a government servant before superannuation amount to dismissal requiring Article 311(2) notice?
- **Passage Summary:** S.S. Bhola discussing Madhya Pradesh raising superannuation age from 55 to 58 under Art. 309 rules and subsequent validating Act.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_SERVICE_RULE_HISTORY`
- **Explanation:** Mentions 'compulsory retirement' and 'superannuation' but addresses age-increase validation rather than Art. 311(2) notice or dismissal equivalence. Valid hard negative.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-014 — TQ03 (`train` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `MEDIUM`)
- **Source:** `sc-522c4e8ebed0b815` (`family-6f7fd1b26ef47455`), offsets `9610-11118` (`1508` chars)
- **Question:** Does compulsory retirement of a government servant before superannuation amount to dismissal requiring Article 311(2) notice?
- **Passage Summary:** Binapani Dei quoting Orissa Civil Services Rule 13 Explanation (compulsory retirement on superannuation is not a penalty) in a date-of-birth dispute.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `MEDIUM` · **Ambiguous:** `YES` · **Evidence Type:** `RELATED_SERVICE_RULE_EXCERPT`
- **Explanation:** Subtle hard negative: explicitly states compulsory retirement on superannuation is not a 'penalty', though it does not analyze pre-superannuation retirement or Art. 311(2) notice. Flagged for brief human confirmation.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_PRIORITY_HUMAN_CHECK` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-015 — TQ03 (`train` | `easy_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`), offsets `7653-8668` (`1015` chars)
- **Question:** Does compulsory retirement of a government servant before superannuation amount to dismissal requiring Article 311(2) notice?
- **Passage Summary:** V.N. Ratheesh criminal appeal against acquittal (identical chunk 7653-8668).
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_EASY_NEGATIVE`
- **Explanation:** Unrelated criminal judgment reused 13x identically across train/val; replace with distinct candidate sc-05ba6395aafad5d9.
- **Overlap / Reuse:** `REUSED_EASY_NEG_CHUNK(13x_TRAIN_VAL)` · **Leakage:** `PASS_PUBLIC_REF_CHECK; NOTE_TRAIN_VAL_EASY_NEG_FAMILY_OVERLAP`
- **Suggested Action:** `REPLACE_EASY_NEGATIVE` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-016 — TQ04 (`train` | `positive` | proposed=`1` → AI=`NEEDS_DISCUSSION` | `LOW`)
- **Source:** `sc-b054af6aaabcea54` (`family-95ff66ae716a19d3`), offsets `14034-15359` (`1325` chars)
- **Question:** When can contractual obligations or correspondence create binding arbitration or payment duties against a public sector body?
- **Passage Summary:** Pushpendra Kumar Sinha quoting an officer's 08.06.2007 agenda note seeking JSEB instructions on arbitrator appointment, penalty waiver, and extension based on AG Jharkhand advice.
- **Recommended Label:** `NEEDS_DISCUSSION` · **Confidence:** `LOW` · **Ambiguous:** `YES` · **Evidence Type:** `FACTUAL_BACKGROUND_AND_AGENDA_NOTE`
- **Explanation:** Questionable positive (potential false positive): this is a criminal/service defense case evaluating an individual officer's agenda note, NOT a legal rule on when correspondence creates binding arbitration or payment duties against a PSU.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `HOLD_NEEDS_HUMAN_DECISION` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-017 — TQ04 (`train` | `positive` | proposed=`1` → AI=`NEEDS_DISCUSSION` | `LOW`)
- **Source:** `sc-b054af6aaabcea54` (`family-95ff66ae716a19d3`), offsets `1780-3288` (`1508` chars)
- **Question:** When can contractual obligations or correspondence create binding arbitration or payment duties against a public sector body?
- **Passage Summary:** Pushpendra Kumar Sinha chronology of JSEB Board meeting extension up to July 2007, RPCL letters asserting prior arbitration invocation, and agenda note preparation.
- **Recommended Label:** `NEEDS_DISCUSSION` · **Confidence:** `LOW` · **Ambiguous:** `YES` · **Evidence Type:** `FACTUAL_BACKGROUND_AND_CHRONOLOGY`
- **Explanation:** Questionable positive (potential false positive): pure factual/correspondence chronology with zero judicial holding on binding PSU obligations. Original sheet reason overstates its doctrinal relevance.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `HOLD_NEEDS_HUMAN_DECISION` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-018 — TQ04 (`train` | `hard_negative` | proposed=`0` → AI=`NEEDS_DISCUSSION` | `MEDIUM`)
- **Source:** `sc-8dc1834aef48911f` (`family-7924c3e82fdc2b42`), offsets `26042-27556` (`1514` chars)
- **Question:** When can contractual obligations or correspondence create binding arbitration or payment duties against a public sector body?
- **Passage Summary:** Gujarat Electricity Board quoting Amalgamated Electricity Co. holding an arbitration clause in a statutory licence binds only parties to it and cannot be invoked against the non-party Board.
- **Recommended Label:** `NEEDS_DISCUSSION` · **Confidence:** `MEDIUM` · **Ambiguous:** `YES` · **Evidence Type:** `SC_HOLDING_AND_REASONING`
- **Explanation:** Questionable hard negative (potential false negative): actually contains a clear SC holding on when an arbitration clause does NOT bind a public sector body (non-party rule), though involving a statutory licence rather than correspondence.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `HOLD_NEEDS_HUMAN_DECISION` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-019 — TQ04 (`train` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-f779aac6b4d00d4a` (`family-5051b78ed81fd246`), offsets `8443-9755` (`1312` chars)
- **Question:** When can contractual obligations or correspondence create binding arbitration or payment duties against a public sector body?
- **Passage Summary:** Khardah Co. quoting private Bengal Chamber Clause 14 arbitration clause and appellants' argument that it covers contract validity disputes.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `CONTRACT_CLAUSE_AND_PARTY_SUBMISSION`
- **Explanation:** Private commercial jute contract dispute—no public sector body and no correspondence-based obligation. Valid hard negative.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-020 — TQ04 (`train` | `easy_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`), offsets `7653-8668` (`1015` chars)
- **Question:** When can contractual obligations or correspondence create binding arbitration or payment duties against a public sector body?
- **Passage Summary:** V.N. Ratheesh criminal appeal against acquittal (identical chunk 7653-8668).
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_EASY_NEGATIVE`
- **Explanation:** Unrelated criminal judgment reused 13x identically across train/val; replace with distinct candidate sc-06e98281786c17f0.
- **Overlap / Reuse:** `REUSED_EASY_NEG_CHUNK(13x_TRAIN_VAL)` · **Leakage:** `PASS_PUBLIC_REF_CHECK; NOTE_TRAIN_VAL_EASY_NEG_FAMILY_OVERLAP`
- **Suggested Action:** `REPLACE_EASY_NEGATIVE` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-021 — TQ05 (`train` | `positive` | proposed=`1` → AI=`RELEVANT` | `MEDIUM`)
- **Source:** `sc-737608da632f41d1` (`family-ab22d093a3039d74`), offsets `30568-31908` (`1340` chars)
- **Question:** When does limitation bar a suit challenging termination or forfeiture of a port lease after expiry of the prescribed period?
- **Passage Summary:** Port of Kandla para 27 noting it is 'unnecessary to examine' whether suit was barred by s.120 Major Ports Act (6-month limitation), constructive res judicata, or Order II Rule 2 CPC.
- **Recommended Label:** `RELEVANT` · **Confidence:** `MEDIUM` · **Ambiguous:** `YES` · **Evidence Type:** `ISSUE_DISPOSITION_DECLINED`
- **Explanation:** Explicitly mentions s.120 Major Ports Act 6-month limitation for challenging a port lease termination, but the Court explicitly declines to decide the s.120 issue here. Retained as partial positive; human check sufficiency.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_PRIORITY_HUMAN_CHECK` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-022 — TQ05 (`train` | `positive` | proposed=`1` → AI=`NEEDS_DISCUSSION` | `LOW`)
- **Source:** `sc-737608da632f41d1` (`family-ab22d093a3039d74`), offsets `2039-3860` (`1821` chars)
- **Question:** When does limitation bar a suit challenging termination or forfeiture of a port lease after expiry of the prescribed period?
- **Passage Summary:** Port of Kandla paras 5-6 reciting 1977/1978 lease termination, panchnama takeover, 1979 refund request, and Civil Suit No.152/1980 dismissed for non-prosecution in 1985.
- **Recommended Label:** `NEEDS_DISCUSSION` · **Confidence:** `LOW` · **Ambiguous:** `YES` · **Evidence Type:** `FACTUAL_BACKGROUND_AND_CHRONOLOGY`
- **Explanation:** Questionable positive (potential false positive): pure factual timeline with ZERO limitation rule, statutory period, or holding. Original sheet reason inaccurately claims it 'directly addresses limitation principles'.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `HOLD_NEEDS_HUMAN_DECISION` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-023 — TQ05 (`train` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-4e616e891a724755` (`family-a5543b1234206ae5`), offsets `12071-12650` (`579` chars)
- **Question:** When does limitation bar a suit challenging termination or forfeiture of a port lease after expiry of the prescribed period?
- **Passage Summary:** Fulchand Munda holding 50-year gap is not a 'reasonable period of time' under s.71A even without a prescribed limitation period.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `DIFFERENT_STATUTE_LIMITATION`
- **Explanation:** Good hard negative: addresses limitation/reasonable time, but under tribal land-alienation s.71A rather than port lease termination.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-024 — TQ05 (`train` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-dc50696b7d88392f` (`family-775b0a0316124d07`), offsets `4392-6045` (`1653` chars)
- **Question:** When does limitation bar a suit challenging termination or forfeiture of a port lease after expiry of the prescribed period?
- **Passage Summary:** A-One Granites procedural history of mining lease notice cancellation under Rule 72 (7-day specification defect).
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `PROCEDURAL_HISTORY_OTHER_LEASE`
- **Explanation:** Shares 'lease' and notice-period language, unrelated to port lease forfeiture or suit limitation. Valid hard negative.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-025 — TQ05 (`train` | `easy_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`), offsets `7653-8668` (`1015` chars)
- **Question:** When does limitation bar a suit challenging termination or forfeiture of a port lease after expiry of the prescribed period?
- **Passage Summary:** V.N. Ratheesh criminal appeal against acquittal (identical chunk 7653-8668).
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_EASY_NEGATIVE`
- **Explanation:** Unrelated criminal judgment reused 13x identically across train/val; replace with distinct candidate sc-0e410fd32f88f37a.
- **Overlap / Reuse:** `REUSED_EASY_NEG_CHUNK(13x_TRAIN_VAL)` · **Leakage:** `PASS_PUBLIC_REF_CHECK; NOTE_TRAIN_VAL_EASY_NEG_FAMILY_OVERLAP`
- **Suggested Action:** `REPLACE_EASY_NEGATIVE` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-026 — TQ06 (`train` | `positive` | proposed=`1` → AI=`RELEVANT` | `MEDIUM`)
- **Source:** `sc-71a194b827fe7b96` (`family-76883bf2854a2208`), offsets `987-2363` (`1376` chars)
- **Question:** How do stock exchange bye-laws govern arbitration and time limits for filing claims against a defaulting member?
- **Passage Summary:** BSE vs Jaya I. Shah explaining Bye-law 316 (defaulter), Rule 53 (membership cessation/vesting), Defaulters' Committee, and arbitration award under Exchange Bye-laws.
- **Recommended Label:** `RELEVANT` · **Confidence:** `MEDIUM` · **Ambiguous:** `YES` · **Evidence Type:** `FACTUAL_BACKGROUND_AND_RULE_SUMMARY`
- **Explanation:** Directly explains stock exchange bye-law governance over defaulting members and arbitration, though it omits claim-filing time limits. Original sheet reason slightly overstates time-limit coverage.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_PRIORITY_HUMAN_CHECK` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-027 — TQ06 (`train` | `positive` | proposed=`1` → AI=`NEEDS_DISCUSSION` | `LOW`)
- **Source:** `sc-71a194b827fe7b96` (`family-76883bf2854a2208`), offsets `2979-4501` (`1522` chars)
- **Question:** How do stock exchange bye-laws govern arbitration and time limits for filing claims against a defaulting member?
- **Passage Summary:** BSE vs Jaya I. Shah summarizing affidavits on Rs. 53,56,159/- pro-rata pool, Rs. 25,000 Customer Protection Fund cap, and item 72 award listing.
- **Recommended Label:** `NEEDS_DISCUSSION` · **Confidence:** `LOW` · **Ambiguous:** `YES` · **Evidence Type:** `PARTY_AFFIDAVIT_RECITAL`
- **Explanation:** Questionable positive (potential false positive): pure affidavit recital about post-award pro-rata fund distribution; states neither arbitration governance rules nor time limits for filing claims.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `HOLD_NEEDS_HUMAN_DECISION` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-028 — TQ06 (`train` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-cee56dbcffc25572` (`family-2638be88ade54e91`), offsets `11794-13371` (`1577` chars)
- **Question:** How do stock exchange bye-laws govern arbitration and time limits for filing claims against a defaulting member?
- **Passage Summary:** M.G. Pandke striking down Hinganghat Municipal Council Bye-law 4 lowering school-teachers' retirement age under Art. 16.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_MUNICIPAL_BYELAW`
- **Explanation:** Lexical match on 'bye-law' only; unrelated to stock exchanges, defaulting members, or arbitration. Valid hard negative.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-029 — TQ06 (`train` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-b0097b6454de8926` (`family-33023ba1b0f1decb`), offsets `6954-8341` (`1387` chars)
- **Question:** How do stock exchange bye-laws govern arbitration and time limits for filing claims against a defaulting member?
- **Passage Summary:** Boppanna Venkateswaraloo interpreting s.22 General Clauses Act (making rules/bye-laws prior to statute commencement).
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_STATUTORY_CONSTRUCTION`
- **Explanation:** Lexical match on 'bye-laws' only; general statutory interpretation unrelated to stock exchange arbitration. Valid hard negative.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-030 — TQ06 (`train` | `easy_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`), offsets `7653-8668` (`1015` chars)
- **Question:** How do stock exchange bye-laws govern arbitration and time limits for filing claims against a defaulting member?
- **Passage Summary:** V.N. Ratheesh criminal appeal against acquittal (identical chunk 7653-8668).
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_EASY_NEGATIVE`
- **Explanation:** Unrelated criminal judgment reused 13x identically across train/val; replace with distinct candidate sc-0ec834ea4103d039.
- **Overlap / Reuse:** `REUSED_EASY_NEG_CHUNK(13x_TRAIN_VAL)` · **Leakage:** `PASS_PUBLIC_REF_CHECK; NOTE_TRAIN_VAL_EASY_NEG_FAMILY_OVERLAP`
- **Suggested Action:** `REPLACE_EASY_NEGATIVE` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-031 — TQ07 (`train` | `positive` | proposed=`1` → AI=`RELEVANT` | `MEDIUM`)
- **Source:** `sc-52db978f071281c1` (`family-3fb66a970bd0bedb`), offsets `4060-5013` (`953` chars)
- **Question:** Can an executing court go behind a decree passed in terms of an arbitration award on the ground of limitation?
- **Passage Summary:** Bhawarlal Bhandari noting Division Bench remand and appellant counsel's contention that an executing court cannot go behind an award decree on limitation (mixed question of law/fact).
- **Recommended Label:** `RELEVANT` · **Confidence:** `MEDIUM` · **Ambiguous:** `YES` · **Evidence Type:** `PROCEDURAL_HISTORY_AND_PARTY_SUBMISSION`
- **Explanation:** Directly frames TQ07's exact issue, but states the appellant's contention and remand posture—NOT the SC holding. Overlaps RR-032 (589 chars).
- **Overlap / Reuse:** `OVERLAPS_RR-032(589_CHARS)` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_PRIORITY_HUMAN_CHECK` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-032 — TQ07 (`train` | `positive` | proposed=`1` → AI=`RELEVANT` | `MEDIUM`)
- **Source:** `sc-52db978f071281c1` (`family-3fb66a970bd0bedb`), offsets `4424-6009` (`1585` chars)
- **Question:** Can an executing court go behind a decree passed in terms of an arbitration award on the ground of limitation?
- **Passage Summary:** Bhawarlal Bhandari presenting both appellant's argument (no jurisdiction to go behind decree) and respondent's argument (4-year late filing makes decree a nullity).
- **Recommended Label:** `RELEVANT` · **Confidence:** `MEDIUM` · **Ambiguous:** `YES` · **Evidence Type:** `PARTY_SUBMISSION_BOTH_SIDES`
- **Explanation:** Directly captures competing arguments on TQ07, but omits the SC's final holding. Overlaps RR-031 by 589 chars; human check advised.
- **Overlap / Reuse:** `OVERLAPS_RR-031(589_CHARS)` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_PRIORITY_HUMAN_CHECK` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-033 — TQ07 (`train` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-71a194b827fe7b96` (`family-76883bf2854a2208`), offsets `39776-41155` (`1379` chars)
- **Question:** Can an executing court go behind a decree passed in terms of an arbitration award on the ground of limitation?
- **Passage Summary:** BSE vs Jaya I. Shah explaining Bye-law 259 requiring non-member awards to be made a rule of court before execution against personal assets.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `RELATED_ARBITRATION_PROCEDURE`
- **Explanation:** Good hard negative: discusses arbitration award decrees and execution, but not whether an executing court can go behind a decree on limitation.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-034 — TQ07 (`train` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-f779aac6b4d00d4a` (`family-5051b78ed81fd246`), offsets `5759-7284` (`1525` chars)
- **Question:** Can an executing court go behind a decree passed in terms of an arbitration award on the ground of limitation?
- **Passage Summary:** Khardah Co. procedural history (s.33 challenge alleging forward contract and award are void).
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `CROSS_Q_REUSED_HARD_NEGATIVE`
- **Explanation:** Valid hard negative for TQ07 (addresses voidness under Forward Contracts Act, not limitation in execution), BUT exact same passage (5759-7284) is positive RR-002 under TQ01. Flagged for cross-question reuse awareness.
- **Overlap / Reuse:** `CROSS_Q_REUSE(RR-002)` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_PRIORITY_HUMAN_CHECK` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-035 — TQ07 (`train` | `easy_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`), offsets `7653-8668` (`1015` chars)
- **Question:** Can an executing court go behind a decree passed in terms of an arbitration award on the ground of limitation?
- **Passage Summary:** V.N. Ratheesh criminal appeal against acquittal (identical chunk 7653-8668).
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_EASY_NEGATIVE`
- **Explanation:** Unrelated criminal judgment reused 13x identically across train/val; replace with distinct candidate sc-0edf5ac18a05548e.
- **Overlap / Reuse:** `REUSED_EASY_NEG_CHUNK(13x_TRAIN_VAL)` · **Leakage:** `PASS_PUBLIC_REF_CHECK; NOTE_TRAIN_VAL_EASY_NEG_FAMILY_OVERLAP`
- **Suggested Action:** `REPLACE_EASY_NEGATIVE` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-036 — TQ08 (`train` | `positive` | proposed=`1` → AI=`RELEVANT` | `HIGH`)
- **Source:** `sc-51146cb6f2d4a901` (`family-e7d1d0aa129a7da1`), offsets `6501-8131` (`1630` chars)
- **Question:** When can a plaintiff exclude time spent prosecuting an earlier civil proceeding in good faith under Section 14 of the Limitation Act?
- **Passage Summary:** Deena vs Bharat Singh summarizing competing arguments on due diligence/good faith, s.14(3) Limitation Act, and quoting Order XXIII Rule 1(3) CPC.
- **Recommended Label:** `RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `PARTY_SUBMISSION_AND_STATUTORY_PROVISION`
- **Explanation:** Directly addresses Section 14 exclusion elements and formal-defect withdrawal. Minor 503-char overlap with RR-037; clear positive (note: party arguments + CPC text, not final SC finding).
- **Overlap / Reuse:** `OVERLAPS_RR-037(503_CHARS)` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-037 — TQ08 (`train` | `positive` | proposed=`1` → AI=`RELEVANT` | `HIGH`)
- **Source:** `sc-51146cb6f2d4a901` (`family-e7d1d0aa129a7da1`), offsets `7628-9032` (`1404` chars)
- **Question:** When can a plaintiff exclude time spent prosecuting an earlier civil proceeding in good faith under Section 14 of the Limitation Act?
- **Passage Summary:** Deena vs Bharat Singh quoting Order XXIII Rule 2 CPC and Section 14(1) of the Limitation Act verbatim.
- **Recommended Label:** `RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `STATUTORY_PROVISION_EXCERPT`
- **Explanation:** Direct authoritative statutory text answering TQ08. Minor 503-char overlap with RR-036; strong positive.
- **Overlap / Reuse:** `OVERLAPS_RR-036(503_CHARS)` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-038 — TQ08 (`train` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-737608da632f41d1` (`family-ab22d093a3039d74`), offsets `29298-30566` (`1268` chars)
- **Question:** When can a plaintiff exclude time spent prosecuting an earlier civil proceeding in good faith under Section 14 of the Limitation Act?
- **Passage Summary:** Port of Kandla para 26 discussing discretionary declaratory relief under Specific Relief Act and lease-termination limitation.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `RELATED_LIMITATION_CONCEPT`
- **Explanation:** Good hard negative: discusses limitation and civil-suit necessity, without referencing Section 14 exclusion of prior proceedings.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-039 — TQ08 (`train` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-2d3414eba53966c4` (`family-9ff5358b456ee369`), offsets `7242-8705` (`1463` chars)
- **Question:** When can a plaintiff exclude time spent prosecuting an earlier civil proceeding in good faith under Section 14 of the Limitation Act?
- **Passage Summary:** Jugal Kishore debating whether restoring a dismissed pauper application under Order 9 Rule 9 CPC after later court-fee payment saves limitation.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `RELATED_LIMITATION_CONCEPT`
- **Explanation:** Good hard negative: addresses civil-procedure limitation timing, not Section 14 good-faith prosecution in a court without jurisdiction.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-040 — TQ08 (`train` | `easy_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`), offsets `7653-8668` (`1015` chars)
- **Question:** When can a plaintiff exclude time spent prosecuting an earlier civil proceeding in good faith under Section 14 of the Limitation Act?
- **Passage Summary:** V.N. Ratheesh criminal appeal against acquittal (identical chunk 7653-8668).
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_EASY_NEGATIVE`
- **Explanation:** Unrelated criminal judgment reused 13x identically across train/val; replace with distinct candidate sc-1092492e858b2ace.
- **Overlap / Reuse:** `REUSED_EASY_NEG_CHUNK(13x_TRAIN_VAL)` · **Leakage:** `PASS_PUBLIC_REF_CHECK; NOTE_TRAIN_VAL_EASY_NEG_FAMILY_OVERLAP`
- **Suggested Action:** `REPLACE_EASY_NEGATIVE` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-041 — TQ09 (`train` | `positive` | proposed=`1` → AI=`RELEVANT` | `MEDIUM`)
- **Source:** `sc-2844eb1ef658b157` (`family-04bc7115a5805daf`), offsets `3237-5056` (`1819` chars)
- **Question:** Does non-payment of subsistence allowance automatically vitiate a disciplinary enquiry without showing prejudice to the employee?
- **Passage Summary:** UP State Textile Corp. summarizing parties' pleas and the High Court's ruling that non-supply of documents and non-payment of subsistence allowance vitiated the enquiry.
- **Recommended Label:** `RELEVANT` · **Confidence:** `MEDIUM` · **Ambiguous:** `YES` · **Evidence Type:** `HIGH_COURT_ORDER_RECITAL`
- **Explanation:** Directly on-topic, BUT recites the appealed High Court view—NOT the Supreme Court's holding on the prejudice requirement. High polarity-confusion risk if misread as settled SC law. Overlaps RR-042 (696 chars).
- **Overlap / Reuse:** `OVERLAPS_RR-042(696_CHARS)` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_PRIORITY_HUMAN_CHECK` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-042 — TQ09 (`train` | `positive` | proposed=`1` → AI=`RELEVANT` | `MEDIUM`)
- **Source:** `sc-2844eb1ef658b157` (`family-04bc7115a5805daf`), offsets `4360-5942` (`1582` chars)
- **Question:** Does non-payment of subsistence allowance automatically vitiate a disciplinary enquiry without showing prejudice to the employee?
- **Passage Summary:** Continuation of High Court's Art. 21 rationale holding non-payment of subsistence allowance invalidated the enquiry report and granting liberty to restart enquiry.
- **Recommended Label:** `RELEVANT` · **Confidence:** `MEDIUM` · **Ambiguous:** `YES` · **Evidence Type:** `HIGH_COURT_ORDER_RECITAL`
- **Explanation:** On-topic yet strictly an appealed lower-court recital (not SC holding). Same polarity-confusion risk as RR-041 (696-char overlap). Original sheet reason overstates it as stating the prejudice rule.
- **Overlap / Reuse:** `OVERLAPS_RR-041(696_CHARS)` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_PRIORITY_HUMAN_CHECK` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-043 — TQ09 (`train` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-de22d7dba5aa7280` (`family-15f10dfc53f9e112`), offsets `560-1211` (`651` chars)
- **Question:** Does non-payment of subsistence allowance automatically vitiate a disciplinary enquiry without showing prejudice to the employee?
- **Passage Summary:** Chairman Administrative Committee noting punishment order reverted employee and limited suspension-period pay to subsistence and dearness allowance.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_SUSPENSION_ORDER`
- **Explanation:** Shares 'subsistence allowance' and 'suspension' only; does not discuss non-payment vitiating an enquiry. Valid hard negative.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-044 — TQ09 (`train` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `MEDIUM`)
- **Source:** `sc-2b81e6d39b3451b3` (`family-c05fc5abaaa2c70a`), offsets `31703-33256` (`1553` chars)
- **Question:** Does non-payment of subsistence allowance automatically vitiate a disciplinary enquiry without showing prejudice to the employee?
- **Passage Summary:** A.L. Kalara quoting enquiry officer's remark that complete stoppage of salary (contrasted with normal subsistence allowance) may amount to double punishment.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `MEDIUM` · **Ambiguous:** `YES` · **Evidence Type:** `INQUIRY_OFFICER_REMARK`
- **Explanation:** Subtle hard negative: mentions stoppage of pay vs subsistence allowance in disciplinary inquiry, but does not address whether non-payment automatically vitiates proceedings without prejudice. Brief human check advised.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_PRIORITY_HUMAN_CHECK` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-045 — TQ09 (`train` | `easy_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`), offsets `7653-8668` (`1015` chars)
- **Question:** Does non-payment of subsistence allowance automatically vitiate a disciplinary enquiry without showing prejudice to the employee?
- **Passage Summary:** V.N. Ratheesh criminal appeal against acquittal (identical chunk 7653-8668).
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_EASY_NEGATIVE`
- **Explanation:** Unrelated criminal judgment reused 13x identically across train/val; replace with distinct candidate sc-10cf092d7ab21198.
- **Overlap / Reuse:** `REUSED_EASY_NEG_CHUNK(13x_TRAIN_VAL)` · **Leakage:** `PASS_PUBLIC_REF_CHECK; NOTE_TRAIN_VAL_EASY_NEG_FAMILY_OVERLAP`
- **Suggested Action:** `REPLACE_EASY_NEGATIVE` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-046 — TQ10 (`train` | `positive` | proposed=`1` → AI=`RELEVANT` | `MEDIUM`)
- **Source:** `sc-1834b6bd92570f3f` (`family-447313ed3f5100bf`), offsets `1242-2574` (`1332` chars)
- **Question:** Can transfer of entire shareholding and directors of a company constitute an indirect transfer of a mining lease requiring consent?
- **Passage Summary:** Gotan Lime Stone para 3 FACTS: partnership GLKU transferred mining lease to GLKUPL claiming same partners/directors, then sold 100% shareholding allegedly for Rs. 160 crores.
- **Recommended Label:** `RELEVANT` · **Confidence:** `MEDIUM` · **Ambiguous:** `YES` · **Evidence Type:** `FACTUAL_BACKGROUND_AND_CHRONOLOGY`
- **Explanation:** Directly presents the exact factual scenario of TQ10, but contains FACTS only—NOT the SC corporate-veil holding. Original sheet reason overstates it as addressing the rule.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_PRIORITY_HUMAN_CHECK` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-047 — TQ10 (`train` | `positive` | proposed=`1` → AI=`RELEVANT` | `MEDIUM`)
- **Source:** `sc-1834b6bd92570f3f` (`family-447313ed3f5100bf`), offsets `2576-4167` (`1591` chars)
- **Question:** Can transfer of entire shareholding and directors of a company constitute an indirect transfer of a mining lease requiring consent?
- **Passage Summary:** Gotan Lime Stone paras 4-6: show-cause notice alleging circumvention via UTCL share/director takeover, company's denial reply, and authority's Rule 15 cancellation order.
- **Recommended Label:** `RELEVANT` · **Confidence:** `MEDIUM` · **Ambiguous:** `YES` · **Evidence Type:** `LOWER_AUTHORITY_ORDER_AND_REPLY`
- **Explanation:** Directly frames the legal controversy, but contains only show-cause notice, party reply, and administrative cancellation order—NOT the SC ruling.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_PRIORITY_HUMAN_CHECK` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-048 — TQ10 (`train` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-f779aac6b4d00d4a` (`family-5051b78ed81fd246`), offsets `42543-44033` (`1490` chars)
- **Question:** Can transfer of entire shareholding and directors of a company constitute an indirect transfer of a mining lease requiring consent?
- **Passage Summary:** Khardah Co. analyzing whether non-transferability of a private written contract can be implied from surrounding circumstances despite no express prohibition.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `RELATED_CONTRACT_TRANSFERABILITY`
- **Explanation:** Good hard negative: discusses contract transferability generally, not shareholding/director transfer of a mining lease.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-049 — TQ10 (`train` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-737608da632f41d1` (`family-ab22d093a3039d74`), offsets `5205-6427` (`1222` chars)
- **Question:** Can transfer of entire shareholding and directors of a company constitute an indirect transfer of a mining lease requiring consent?
- **Passage Summary:** Port of Kandla para 8 reciting Suit 77/1996 over an individual's purchase of a port plot lease declined by the Port Trust.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `RELATED_LEASE_TRANSFER_FACTS`
- **Explanation:** Good hard negative: involves an unauthorized lease transfer, but an individual port plot deed—not corporate shareholding/mining lease transfer.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-050 — TQ10 (`train` | `easy_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`), offsets `7653-8668` (`1015` chars)
- **Question:** Can transfer of entire shareholding and directors of a company constitute an indirect transfer of a mining lease requiring consent?
- **Passage Summary:** V.N. Ratheesh criminal appeal against acquittal (identical chunk 7653-8668).
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_EASY_NEGATIVE`
- **Explanation:** Unrelated criminal judgment reused 13x identically across train/val; replace with distinct candidate sc-121050e87c0964eb.
- **Overlap / Reuse:** `REUSED_EASY_NEG_CHUNK(13x_TRAIN_VAL)` · **Leakage:** `PASS_PUBLIC_REF_CHECK; NOTE_TRAIN_VAL_EASY_NEG_FAMILY_OVERLAP`
- **Suggested Action:** `REPLACE_EASY_NEGATIVE` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-051 — VQ01 (`val` | `positive` | proposed=`1` → AI=`RELEVANT` | `MEDIUM`)
- **Source:** `sc-04aa1bcb8d622040` (`family-944b723c7f066c92`), offsets `9571-11087` (`1516` chars)
- **Question:** Which tribunal holds exclusive jurisdiction over employment or business claims relating to controlled life insurance business?
- **Passage Summary:** Amar Krishna Ghose vs LIC summarizing plaintiff's salary/reinstatement reliefs and LIC's defense that salary claim for controlled business falls exclusively within the tribunal (cuts off before 's. 41').
- **Recommended Label:** `RELEVANT` · **Confidence:** `MEDIUM` · **Ambiguous:** `YES` · **Evidence Type:** `PARTY_SUBMISSION_OR_PLEADING`
- **Explanation:** Directly frames VQ01, but states LIC's pleading (party assertion), NOT a judicial holding; cuts off right before s.41. Overlaps RR-052 (379 chars).
- **Overlap / Reuse:** `OVERLAPS_RR-052(379_CHARS)` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_PRIORITY_HUMAN_CHECK` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-052 — VQ01 (`val` | `positive` | proposed=`1` → AI=`RELEVANT` | `MEDIUM`)
- **Source:** `sc-04aa1bcb8d622040` (`family-944b723c7f066c92`), offsets `10708-12030` (`1322` chars)
- **Question:** Which tribunal holds exclusive jurisdiction over employment or business claims relating to controlled life insurance business?
- **Passage Summary:** Amar Krishna Ghose vs LIC stating LIC's case that under s.41 civil court jurisdiction is barred for tribunal matters, and Central Govt decides s.11(1) claims.
- **Recommended Label:** `RELEVANT` · **Confidence:** `MEDIUM` · **Ambiguous:** `YES` · **Evidence Type:** `PARTY_SUBMISSION_OR_PLEADING`
- **Explanation:** Names s.41 exclusive tribunal jurisdiction directly, but explicitly attributed to 'Its case further was' (party assertion, not court ruling). Overlaps RR-051 (379 chars).
- **Overlap / Reuse:** `OVERLAPS_RR-051(379_CHARS)` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_PRIORITY_HUMAN_CHECK` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-053 — VQ01 (`val` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-6c774abd9f389916` (`family-047c225382520c13`), offsets `0-1736` (`1736` chars)
- **Question:** Which tribunal holds exclusive jurisdiction over employment or business claims relating to controlled life insurance business?
- **Passage Summary:** Oriental Insurance Co. appeal from Motor Accident Claims Tribunal (MACT) execution recovery of excess deposited compensation.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `RELATED_INSURANCE_TRIBUNAL_CASE`
- **Explanation:** Good hard negative: shares 'insurance' and 'Tribunal', but MACT motor-accident compensation rather than controlled life insurance business.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-054 — VQ01 (`val` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-73f8e5040cbd8f39` (`family-516119d17d5c3806`), offsets `0-1726` (`1726` chars)
- **Question:** Which tribunal holds exclusive jurisdiction over employment or business claims relating to controlled life insurance business?
- **Passage Summary:** C.K. Sasankan bank overdraft dispute confirmed by Debt Recovery Appellate Tribunal (DRAT), Chennai.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_OTHER_TRIBUNAL`
- **Explanation:** Good hard negative: tribunal jurisdiction context (DRAT), unrelated to controlled life insurance business.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-055 — VQ01 (`val` | `easy_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`), offsets `7653-8668` (`1015` chars)
- **Question:** Which tribunal holds exclusive jurisdiction over employment or business claims relating to controlled life insurance business?
- **Passage Summary:** V.N. Ratheesh criminal appeal against acquittal (identical chunk 7653-8668).
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_EASY_NEGATIVE`
- **Explanation:** Unrelated criminal judgment reused 13x identically across train/val (creates train/val passage overlap!); replace with distinct candidate sc-122e8bffe47141a6.
- **Overlap / Reuse:** `REUSED_EASY_NEG_CHUNK(13x_TRAIN_VAL)` · **Leakage:** `PASS_PUBLIC_REF_CHECK; NOTE_TRAIN_VAL_EASY_NEG_FAMILY_OVERLAP`
- **Suggested Action:** `REPLACE_EASY_NEGATIVE` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-056 — VQ02 (`val` | `positive` | proposed=`1` → AI=`RELEVANT` | `HIGH`)
- **Source:** `sc-053834f2b5372087` (`family-4e655fc38bcb1296`), offsets `1148-2632` (`1484` chars)
- **Question:** When is a sale completed under the Registration Act for the purpose of exercising a right of pre-emption?
- **Passage Summary:** Ram Saran Lall headnote summarizing majority holding (sale complete on registration completion; s.47 only permits relation back) and dissent (ss.47 & 61) for pre-emption talab.
- **Recommended Label:** `RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `HEADNOTE_HOLDING_SUMMARY`
- **Explanation:** Clear, authoritative summary of both majority holding and dissent answering VQ02 directly. Note: headnote editorial summary rather than operative body text (RR-057 provides body text).
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-057 — VQ02 (`val` | `positive` | proposed=`1` → AI=`RELEVANT` | `HIGH`)
- **Source:** `sc-053834f2b5372087` (`family-4e655fc38bcb1296`), offsets `11011-12429` (`1418` chars)
- **Question:** When is a sale completed under the Registration Act for the purpose of exercising a right of pre-emption?
- **Passage Summary:** Ram Saran Lall majority opinion reasoning on s.47 Registration Act and distinguishing Bindeshri Prasad and Gopal Ram.
- **Recommended Label:** `RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `SC_HOLDING_AND_REASONING`
- **Explanation:** Authoritative Supreme Court majority reasoning answering VQ02 directly. Strong positive.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-058 — VQ02 (`val` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-d6fd1552c4194125` (`family-fac3c794eb3f6327`), offsets `19519-21012` (`1493` chars)
- **Question:** When is a sale completed under the Registration Act for the purpose of exercising a right of pre-emption?
- **Passage Summary:** Shyamdeo Pd. Singh interpreting ss.16/27 of 1950 Act and s.62 of 1951 Act on disqualification for registration in electoral rolls.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_ELECTORAL_REGISTRATION`
- **Explanation:** Lexical match on 'registration' only; unrelated to Registration Act sale completion or pre-emption. Valid hard negative.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-059 — VQ02 (`val` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-cf338d30644c6dd6` (`family-f88499ecbfccc1a0`), offsets `21011-22651` (`1640` chars)
- **Question:** When is a sale completed under the Registration Act for the purpose of exercising a right of pre-emption?
- **Passage Summary:** P. Bandopadhya construing Rule 37 r/w Rule 49 CCS (Pension) Rules, 1972 (10-year minimum qualifying service).
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_PENSION_RULE`
- **Explanation:** Completely unrelated to Registration Act or pre-emption (weak hard negative—effectively an easy negative—but clearly label 0).
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-060 — VQ02 (`val` | `easy_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`), offsets `7653-8668` (`1015` chars)
- **Question:** When is a sale completed under the Registration Act for the purpose of exercising a right of pre-emption?
- **Passage Summary:** V.N. Ratheesh criminal appeal against acquittal (identical chunk 7653-8668).
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_EASY_NEGATIVE`
- **Explanation:** Unrelated criminal judgment reused 13x identically across train/val; replace with distinct candidate sc-12cb93e0f0bcbd28.
- **Overlap / Reuse:** `REUSED_EASY_NEG_CHUNK(13x_TRAIN_VAL)` · **Leakage:** `PASS_PUBLIC_REF_CHECK; NOTE_TRAIN_VAL_EASY_NEG_FAMILY_OVERLAP`
- **Suggested Action:** `REPLACE_EASY_NEGATIVE` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-061 — VQ03 (`val` | `positive` | proposed=`1` → AI=`RELEVANT` | `HIGH`)
- **Source:** `sc-17f25b146e024a1d` (`family-38a580fc1458b546`), offsets `4994-6617` (`1623` chars)
- **Question:** What distinguishes offences under Sections 326A and 326B of the Indian Penal Code regarding actual injury and minimum punishment?
- **Passage Summary:** Maqbool paras 7-8 explaining 8 specified acid-attack injuries, actual injury distinction under s.326A (10-yr mandatory min + victim fine), and introducing s.326B (truncated mid-sentence).
- **Recommended Label:** `RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `SC_HOLDING_AND_REASONING`
- **Explanation:** Authoritative SC statutory interpretation directly answering VQ03; minor truncation at end completed in RR-062 (803-char overlap).
- **Overlap / Reuse:** `OVERLAPS_RR-062(803_CHARS)` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-062 — VQ03 (`val` | `positive` | proposed=`1` → AI=`RELEVANT` | `HIGH`)
- **Source:** `sc-17f25b146e024a1d` (`family-38a580fc1458b546`), offsets `5814-7089` (`1275` chars)
- **Question:** What distinguishes offences under Sections 326A and 326B of the Indian Penal Code regarding actual injury and minimum punishment?
- **Passage Summary:** Maqbool paras 8-9 giving complete contrast: s.326A actual injury (10 yrs min to life + mandatory fine) vs s.326B attempt/throwing (5 to 7 yrs min + fine), simple vs grievous hurt.
- **Recommended Label:** `RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `SC_HOLDING_AND_REASONING`
- **Explanation:** Complete authoritative SC holding answering every part of VQ03. Overlaps RR-061 by 803 chars; strong positive.
- **Overlap / Reuse:** `OVERLAPS_RR-061(803_CHARS)` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-063 — VQ03 (`val` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-03d72be4fab2889e` (`family-8af613e8043afb21`), offsets `46625-48083` (`1458` chars)
- **Question:** What distinguishes offences under Sections 326A and 326B of the Indian Penal Code regarding actual injury and minimum punishment?
- **Passage Summary:** ANZ Grindlays contrasting IPC ss.417 and 420 (cheating) and corporate prosecution under mandatory imprisonment provisions.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `RELATED_IPC_COMPARISON`
- **Explanation:** Excellent hard negative: uses the same IPC statutory-comparison structure and 'mandatory sentence', but for cheating rather than ss.326A/326B.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-064 — VQ03 (`val` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-0e96f9608e11acb1` (`family-afd8043f688b4e50`), offsets `23971-25419` (`1448` chars)
- **Question:** What distinguishes offences under Sections 326A and 326B of the Indian Penal Code regarding actual injury and minimum punishment?
- **Passage Summary:** Narayan Chetanram recording convictions/sentences under IPC ss.302, 120-B, 397, 449, 342.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_IPC_SENTENCING`
- **Explanation:** Lexical match on 'Indian Penal Code' and sentencing only; weak hard negative semantically, clearly label 0.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-065 — VQ03 (`val` | `easy_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`), offsets `7653-8668` (`1015` chars)
- **Question:** What distinguishes offences under Sections 326A and 326B of the Indian Penal Code regarding actual injury and minimum punishment?
- **Passage Summary:** V.N. Ratheesh criminal appeal against acquittal (identical chunk 7653-8668).
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_EASY_NEGATIVE`
- **Explanation:** Unrelated criminal judgment reused 13x identically across train/val; replace with distinct candidate sc-12cdd066553770a3.
- **Overlap / Reuse:** `REUSED_EASY_NEG_CHUNK(13x_TRAIN_VAL)` · **Leakage:** `PASS_PUBLIC_REF_CHECK; NOTE_TRAIN_VAL_EASY_NEG_FAMILY_OVERLAP`
- **Suggested Action:** `REPLACE_EASY_NEGATIVE` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-066 — VQ04 (`val` | `positive` | proposed=`1` → AI=`RELEVANT` | `HIGH`)
- **Source:** `sc-1b274f17b9d58518` (`family-24c10e53ca5af7af`), offsets `2506-3763` (`1257` chars)
- **Question:** Can a court extend the time fixed in a specific performance decree for depositing the balance purchase price?
- **Passage Summary:** V.S. Palanichamy noting HC remitted applications to extend time in conditional specific performance decrees and cited Sardar Mohar Singh confirming power to extend.
- **Recommended Label:** `RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `PROCEDURAL_HISTORY_AND_SC_PRECEDENT`
- **Explanation:** Directly addresses VQ04 with controlling SC precedent citation (note: procedural setup, paired with s.28 statutory text in RR-067). Minor 348-char overlap with RR-067.
- **Overlap / Reuse:** `OVERLAPS_RR-067(348_CHARS)` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-067 — VQ04 (`val` | `positive` | proposed=`1` → AI=`RELEVANT` | `HIGH`)
- **Source:** `sc-1b274f17b9d58518` (`family-24c10e53ca5af7af`), offsets `3415-4989` (`1574` chars)
- **Question:** Can a court extend the time fixed in a specific performance decree for depositing the balance purchase price?
- **Passage Summary:** V.S. Palanichamy quoting s.16 Specific Relief Act and introducing s.28 ('within the period allowed by the decree or such further period as the court may allow').
- **Recommended Label:** `RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `STATUTORY_PROVISION_EXCERPT`
- **Explanation:** Direct statutory basis answering VQ04 expressly. Minor 348-char overlap with RR-066; strong positive.
- **Overlap / Reuse:** `OVERLAPS_RR-066(348_CHARS)` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-068 — VQ04 (`val` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-4b46818ade686364` (`family-702198830cce9d5d`), offsets `7555-8818` (`1263` chars)
- **Question:** Can a court extend the time fixed in a specific performance decree for depositing the balance purchase price?
- **Passage Summary:** Arjan Singh quoting compromise decree terms fixing 31.3.2003 deadline for Rs. 24.75 lacs balance payment and default clause.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `RELATED_SPECIFIC_PERFORMANCE_TERMS`
- **Explanation:** Excellent hard negative: shares specific performance, decree, balance price, and deadline—yet does not discuss judicial power to extend deposit time.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-069 — VQ04 (`val` | `hard_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-063a67367afddce7` (`family-13fa51170921fcb7`), offsets `20165-21622` (`1457` chars)
- **Question:** Can a court extend the time fixed in a specific performance decree for depositing the balance purchase price?
- **Passage Summary:** State of AP vs B. Ranga Reddy examining whether First Appellate Court can decree specific performance under Order XLI Rule 33 CPC without cross-objections.
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `RELATED_SPECIFIC_PERFORMANCE_APPEAL`
- **Explanation:** Good hard negative: specific performance procedural law, unrelated to extending time to deposit purchase price.
- **Overlap / Reuse:** `NONE` · **Leakage:** `PASS_NO_PUBLIC_EVAL_OR_BLACKLIST_LEAKAGE`
- **Suggested Action:** `RETAIN_FOR_HUMAN_REVIEW` · **Human Attention:** `FALSE` · **`reviewer_confirmed`:** **`PENDING`**

### RR-070 — VQ04 (`val` | `easy_negative` | proposed=`0` → AI=`NOT_RELEVANT` | `HIGH`)
- **Source:** `sc-fe54c077efe58bec` (`family-190a6e673f57dd04`), offsets `7653-8668` (`1015` chars)
- **Question:** Can a court extend the time fixed in a specific performance decree for depositing the balance purchase price?
- **Passage Summary:** V.N. Ratheesh criminal appeal against acquittal (identical chunk 7653-8668).
- **Recommended Label:** `NOT_RELEVANT` · **Confidence:** `HIGH` · **Ambiguous:** `NO` · **Evidence Type:** `UNRELATED_EASY_NEGATIVE`
- **Explanation:** Unrelated criminal judgment reused 13x identically across train/val; replace with distinct candidate sc-136cc12d6adecfe4.
- **Overlap / Reuse:** `REUSED_EASY_NEG_CHUNK(13x_TRAIN_VAL)` · **Leakage:** `PASS_PUBLIC_REF_CHECK; NOTE_TRAIN_VAL_EASY_NEG_FAMILY_OVERLAP`
- **Suggested Action:** `REPLACE_EASY_NEGATIVE` · **Human Attention:** `TRUE` · **`reviewer_confirmed`:** **`PENDING`**
