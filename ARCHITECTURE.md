# VAIDH — System Architecture Blueprint

**Stage:** 00 (Audit & Architecture Design — no application code implemented yet)  
**Target Environment:** Local CPU-first Python application (Windows 11, 12 logical CPUs, 16.48 GB RAM, no local GPU required, zero paid APIs).  
**Optional Acceleration:** Free Google Colab / Kaggle T4 GPU solely for faster fine-tuning of Task 3 cross-encoder and Task 4 meeting classifier, exporting checkpoints back for local CPU inference.

---

## 1. Architectural Principles

1. **Zero Paid Dependencies:** Every component runs on free, open-source Python packages and locally cached Hugging Face pretrained weights. No OpenAI/Gemini/cloud LLM API calls anywhere.
2. **Immutable Source Preservation:** The original `Applied_AI_Student_Pack` directory is treated strictly as **read-only**. All extracted text, chunks, indexes, SQLite state, caches, logs, and checkpoints live inside `artifacts/` or `runtime/`.
3. **Strict Source-Offset Grounding:** Every displayed entity, search hit, graph edge, comparison value, claim verdict, and meeting-minute item retains its exact `(document_id, version_id, offset_start, offset_end)` (zero-based Unicode code points, end-exclusive) and physical PDF page number when `page_map` exists.
4. **Hard Client Isolation (`matter-a` vs `matter-b`):** Enforced centrally in the data/service layer (`AccessGuard`), never merely hidden in Streamlit widgets. Isolation covers private PDFs, meeting transcripts (`client_a_meeting.txt` despite being in `public_eval`), generated minutes, claim checks (`C07`), and cached outputs.
5. **Precomputed Offline Training + Fast Local UI:** Heavy jobs (corpus chunking/indexing, reranker training/ablation, meeting classifier fine-tuning, evaluation benchmarks) run via deterministic CLI scripts beforehand; the Streamlit UI loads saved artifacts and performs interactive inference locally.
6. **Honest Abstention & Attribution:** Party assertions are labeled as assertions (never court findings), missing fields remain `"missing"` / `"not stated"`, and unsupported queries abstain rather than inventing answers.

---

## 2. High-Level Architecture Diagram

```mermaid
flowchart TD
    subgraph Sources["Read-Only Assignment Data Pack"]
        SC["Clean Corpus (244 docs / 1M words)"]
        RP["Raw PDFs (4 sample pages + Hi dup)"]
        CM["Client PDFs (matter-a / matter-b)"]
        MT["Meetings (100 txt + 80/10/10 jsonl)"]
        EV["Eval & Ref Files (Q01-Q10, C01-C09, OCR)"]
    end

    subgraph Core["VAIDH Modular Python Core (vaidh/)"]
        ING["Ingestion: PyMuPDF + Tesseract + NER + Chunker"]
        REG["Registry & AccessGuard (SQLite)"]
        RET["Retrieval: BM25 + BGE-small + FAISS + RRF"]
        GRP["GraphRAG: NetworkX (10-15 doc subgraph)"]
        RRK["Reranker: Frozen Cross-Encoder (Config A/B)"]
        ANS["Extractive Cited Answer Builder"]
        EVI["Evidence Comparator & Claim Checker"]
        MTG["Meeting Classifier (DistilBERT) + Minutes Gen"]
        CACHE["Scoped Cache (matter_id + doc_id + version_id)"]
        DIAG["Structured Error & Diagnostics Logger"]
    end

    subgraph Artifacts["Local Artifacts (artifacts/)"]
        DB["vaidh.db (SQLite)"]
        IDX["BM25 + FAISS + Chunks"]
        CKPT["Saved Models (Rerankers + Meeting)"]
        LOGS["Eval JSON/CSV + Diagnostic Logs"]
    end

    subgraph UI["Streamlit Frontend (app/)"]
        V1["Doc Ingestion & OCR"]
        V2["Legal Search & GraphRAG"]
        V3["Reranker Lab & Ablation"]
        V4["Client Comparison & Claims"]
        V5["Client A Meeting & Minutes"]
        V6["Dependability & System Checks"]
    end

    Sources --> ING
    Sources --> MTG
    ING --> REG
    REG --> DB
    ING --> RET
    RET --> IDX
    RET --> GRP
    RET --> RRK
    RRK --> ANS
    GRP --> ANS
    REG --> EVI
    REG --> MTG
    MTG --> CKPT
    RRK --> CKPT
    CACHE <--> RET
    CACHE <--> EVI
    CACHE <--> MTG
    DIAG --> LOGS
    Core --> UI
    EV -. "Scoring only (never runtime input)" .-> LOGS
```

---

## 3. Technology Stack Selection (Minimal & Free)

| Layer | Chosen Technology | Rationale | Rejected Alternatives (Why Not) |
| --- | --- | --- | --- |
| **Language** | Python 3.14 (local) / Python 3.11–3.12 (Colab fallback) | Existing local runtime; wheels verified for `faiss-cpu` and `pymupdf`. | Multi-language stack adds unnecessary complexity. |
| **UI Framework** | **Streamlit** | Fast single-process Python UI, built-in tabs/sidebar/state, zero frontend build step, recommended in PDF p.1/p.11. | React/Next.js overkill for local reviewer UI; Gradio lacks clean multi-panel document comparison tables. |
| **PDF & Image Rendering** | **PyMuPDF (`fitz`)** | Fast native text extraction, physical 1-based page access, high-DPI PNG rendering for UI comparison and OCR input. | `pdfplumber` is slower for rendering; `pdftotext` missing on PATH. |
| **OCR Engine** | **Tesseract OCR + `pytesseract` + `Pillow`** | Free local English (`eng`) + Hindi (`hin`) Devanagari OCR; reliable on clean synthetic scans. | EasyOCR/PaddleOCR download ~1–2 GB extra runtime weights (higher RAM/disk); kept only as fallback if Devanagari CER is unacceptable. |
| **NER** | **Custom Regex + Rule Engine** (stdlib `re`) | Deterministic exact character offsets for INR/Rs. amounts, dates, Section/Act citations, invoice IDs, and party names; zero model overhead. | Generic spaCy `en_core_web_sm` misses Indian legal citations (`Section 74`, `INR 4,80,000`) and shifts offsets. |
| **Metadata & Versioning Store** | **SQLite (`sqlite3`, stdlib)** | Zero-server ACID database for document registry, SHA-256 duplicate aliases, active version pointers, immutable citation anchors, and diagnostic events. | Postgres/MongoDB violate minimal local setup. |
| **Sparse Search** | **`rank-bm25` (`BM25Okapi`)** | Lightweight, deterministic lexical retrieval over exact corpus chunks (~3,500–4,500 chunks for 1M words). | Elasticsearch/OpenSearch requires JVM daemon and heavy RAM. |
| **Dense Embeddings** | **`sentence-transformers` + `BAAI/bge-small-en-v1.5`** | Compact (~127 MB, 33M params, 384-d), strong retrieval quality on CPU; fast encoding over ~4k chunks. Alternative: `all-MiniLM-L6-v2` (~91 MB, 22.7M params). | `bge-large` (~1.3 GB) or E5-large are unnecessarily slow/heavy on 16 GB CPU laptop. |
| **Vector Index** | **`faiss-cpu` (`IndexFlatIP`)** | Exact cosine similarity on L2-normalized vectors (~6 MB RAM for 4,000 × 384 float32 vectors!). Instant search (<2 ms). | Chroma/Qdrant/Milvus add unnecessary daemon/dependency overhead for 244 documents. |
| **Hybrid Fusion** | **Reciprocal Rank Fusion (RRF, `k=60`)** | Parameter-light, score-scale invariant across BM25 and cosine similarity; easy to explain and inspect. | Learned fusion requires extra held-out tuning with zero gain needed before Task 3 reranking. |
| **GraphRAG** | **`networkx` (`MultiDiGraph`)** | Perfect for a frozen 10–15 document subgraph (~50–200 nodes/edges); persists cleanly as GraphML/JSONL; zero DB server. | Neo4j adds heavy Java server overhead prohibited by minimalism. |
| **Task 3 Reranker** | **PyTorch + Hugging Face `transformers` (`cross-encoder/ms-marco-MiniLM-L-6-v2`)** | Compact (~90–120 MB weights, 22.7M params) pretrained cross-encoder; supports pairwise margin or BCE fine-tuning; fast scoring of 20 candidates per query on CPU. Lightweight fallback: PyTorch MLP / Logistic ranker over frozen BGE/BM25 interaction features. | Large LLM rerankers require GPU/API. |
| **Task 4 Meeting Classifier** | **PyTorch + Hugging Face `transformers` (`distilbert-base-uncased`)** | Compact (~268 MB, 67M params), clean WordPiece tokenizer, fast CPU/Colab fine-tuning on 3,893 spans (~11 words avg + surrounding turns). Alternative: `microsoft/deberta-v3-small` (~286 MB PyTorch weights). | DeBERTa-v3-base/large or LLMs are slow on local CPU and unnecessary for 3,893 short synthetic spans. |
| **Metrics & Evaluation** | **`scikit-learn`, `pandas`, `numpy`** | Standard macro-F1, per-class P/R/F1 (`zero_division=0`), tabular exports, deterministic math. | Custom ad-hoc metric code risks subtle bugs. |
| **Resource Profiling** | **`psutil`, `time.perf_counter` (stdlib)** | Process-level RSS peak RAM (MiB) and high-resolution latency (mean/median ms) required by Task 5. | External APM stacks unnecessary. |
| **Testing** | **`pytest`** | Clean unit, offset-integrity, anti-leakage, isolation, and scenario verification tests. | Manual-only testing misses regressions. |

---

## 4. Component Design Details

### 4.1 Ingestion, Deduplication & Versioning (`vaidh/ingestion/` + `vaidh/storage/`)
- **Physical Page Mapping:** `pymupdf` uses 0-based internal index `page_idx = physical_page - 1`, always exposing 1-based `physical_page` to the user and logs.
- **Native vs OCR Routing:** Extract native text first. Trigger Tesseract OCR if: (a) `mode == "ocr"` (explicitly required for the two synthetic scans), (b) extracted character count < 30 per page, or (c) Unicode corruption / replacement-char / garbled Devanagari ratio exceeds threshold.
- **Duplicate Check:** Compute SHA-256 of raw PDF bytes before ingestion. If hash exists in SQLite `documents` table (e.g., `statute_contract_source_hi_duplicate.pdf` matching `99f550c8...74e`), record a new alias in `document_aliases` and return `duplicate_of` without creating a second corpus record.
- **Version Handling:** `matter-a-response` has `v1` (`active_at_start=True`) and `v2` (`revision_of='v1'`). Switching active version updates `documents.is_active` atomically inside SQLite and invalidates **only** derived `matter-a` comparison caches. Immutable `citation_anchors` always store `(document_id, version_id, page, offset_start, offset_end)` so opening an old `v1` citation retrieves `28 March 2026` with a `SUPERSEDED: newer version v2 exists` banner.

### 4.2 Chunking & Full-Corpus Retrieval (`vaidh/retrieval/`)
- **Chunking Strategy (no recleaning):** Split each of the 244 `documents.jsonl` records along paragraph/sentence boundaries targeting ~250 words with ~50-word overlap, tracking exact zero-based Unicode offsets `(offset_start, offset_end)` in the unmodified `doc['text']`. Assert `doc['text'][start:end] == chunk.text` for every chunk.
  - Expected chunk count: ~4,000–5,000 chunks across 1,000,000 words.
  - Statutory extracts preserve `page_map` linkage: a chunk spanning pages 30–31 records `source_pages=[30, 31]` so the UI opens the exact physical PDF page.
- **Metadata Filter Contract:**
  - `court`: exact match if non-null; if query `court` is `null`, allow all (including `court=None` statutes).
  - `decision_date_to`: `doc.decision_date <= filter` if non-null (excludes 102 post-2005 judgments when `2005-12-31`); if query filter is `null`, allow all (including `decision_date=None` statutes).
  - `document_type`: exact match if non-null.
- **Search Fusion:** Apply filters at candidate selection (and re-verify post-fusion). Retrieve top-50 BM25 + top-50 Dense candidates (expanding pool before filtering so filtered queries never starve), merge via RRF (`score = sum(1 / (60 + rank_i))`), deduplicate by chunk ID (and optionally by `document_id` for document-level scoring).
- **Automated Cited Answer Builder:** Extract candidate sentences from top-ranked passages, score sentence relevance to the query (cosine/TF-IDF overlap), diversify across documents, explicitly reserve ≥1 slot for limiting/opposing cues (`"however"`, `"exception"`, `"not always"`, `"unless"`, `"subject to"`, `"penalty"`, `"reasonable compensation"`), and return 3–5 sentences each tagged `[doc_id:start-end]`. If max retrieval score falls below a calibrated threshold, return an explicit `"Insufficient evidence in supplied sources"` response.

### 4.3 GraphRAG Subgraph (`vaidh/graph/`)
- **Scope:** Single frozen `NetworkX MultiDiGraph` built over **12–15 public corpus records** (10–15 allowed), covering **Q09** plus two additional cases (recommended: **Q01** and **Q03**, or **Q01** and **Q04** — finalized once baseline retrieval highlights where multi-hop links are informative). Must include `statute-contract-extract` (and optionally `statute-arbitration-extract` / `statute-limitation-extract`).
- **Node Types:** `Document` (`judgment` / `statutory_extract`), `StatuteSection` (canonical ID, e.g., `ICA-1872-S74`, `ICA-1872-S56`), `LegalConcept` (optional, strictly text-backed).
- **Edge Types:** `MENTIONS_SECTION`, `DEFINED_IN_EXTRACT`, `CITES_CASE`, with mandatory properties `{doc_id, offset_start, offset_end, exact_text, disambiguation_note}`.
- **Disambiguation Rule:** Match case citations only via canonical surname/party-pair + year/citation regex (preventing `The State of Gujarat vs M/S. Saw Pipes Ltd.` corporate litigation from merging with `ONGC vs Saw Pipes Ltd.`).
- **Retrieval & Fusion:** Given seed docs from the base retriever (and statutory mentions detected in the query), traverse 1–2 hops, apply identical `court`/`decision_date_to`/`document_type` filters to target nodes (never bypassing filters!), attach exact supporting edge quotes, and fuse graph-discovered passages into the candidate list with clear `source=graph_hop` badges. Record unsuccessful hops explicitly (e.g., judgment mentions a section outside the 3 supplied statutory extracts).

### 4.4 Reranker Training & Ablation (`vaidh/reranker/`)
- **Data Curation:** Sample 15–20 distinct questions from ≥10 `train` case families (exceeding the minimum 10 questions / 5 families), retrieving top BM25/Dense passages from `train` docs only. For each question, curate 4 checked pairs (1–2 relevant `1`, 2–3 hard/topic negatives `0`) → **60–80 unique verified pairs**.
- **Anti-Leakage Guard (`leakage_guard.py`):** Hard-reject any row where:
  1. `split != 'train'`.
  2. `document_id` or `case_family_id` appears in `dev`, `public_eval`, or `shared_public_reference`.
  3. `document_id == 'sc-a2ed0c333c005b26'` (*M/S. Kailash Nath Associates vs DDA*, verified in Stage 00 to quote verbatim passages from Q02 *Maula Bux* and Q03 *Saw Pipes* and cite *Fateh Chand*!).
  4. Normalized passage text shares any 80-character substring with any passage in `retrieval_reference_passages.jsonl`.
- **Validation Split:** Hold out complete `case_family_id`s containing **4–5 questions** from **3–4 families** (exceeding minimum 3 questions / 2 families).
- **Model & Single-Factor Ablation:**
  - Base architecture: `cross-encoder/ms-marco-MiniLM-L-6-v2` (pretrained MS-MARCO cross-encoder, output logit = relevance score).
  - **One controlled ablation:**
    - **Config A (Hard Negatives):** Trained on positive + BM25/Dense hard negatives.
    - **Config B (Random Negatives):** Same architecture, hyperparameters, seed, and positive count, replacing hard negatives with random `train` negatives.
    - *(Alternative equally clean ablation: Pairwise Margin Ranking Loss vs Pointwise BCE Loss on identical pairs.)*
  - Select preferred config using **validation MRR@5** averaged across held-out questions.
  - Retrain both Config A and Config B on all training pairs (using the selected settings, fixed seed) and **freeze both checkpoints** before scoring Q01–Q10.
- **Public Evaluation Rule:** Retrieve up to 20 Hybrid candidate passages per query (Q01–Q10) and save to `candidate_pools_q01_q10.jsonl`. Never inject missing gold passages. Score that exact pool with both frozen rerankers; compute **both Recall@5 and MRR@5** (document-level deduplicated + declared ≥0.30 reference-span overlap passage-level).

### 4.5 Written Accounts & Claim Verification (`vaidh/evidence/`)
- **Dynamic Payment Extraction:** Extract sentences mentioning payment/received/paid/settlement/no-dues/date from the selected PDFs. Explicitly separate `payment_date` from `invoice_date` / `due_date` and detect negation patterns (`"does not state the date"` → `None` / `"missing"`). Zero runtime imports from `data/references/`.
- **Claim Verifier (`claim_checker.py`):** Ordered rule + semantic pipeline:
  1. **Access Control Gate:** Verify cited `document_id`'s `matter_id` is either `None` (shared public) or equals the request's `matter_id`. On mismatch (e.g., `C07`: `matter-a` citing `matter-b-note`), immediately return `unsupported` (`"Access denied: cited document belongs to another client matter"`) **without reading or returning private text**.
  2. **Authority Scope Gate:** If claim asserts a private client payment event while citing a public Supreme Court judgment (`C09`), return `unsupported` (`"Public legal authority does not establish a private party payment"`).
  3. **Attribution Gate:** Detect mismatch between claim modality (`"The court found"`, `"parties agree"`) and passage attribution (`"The petitioner says"`, `"disputes"`, `"denies"`) → `unsupported` (`C02`, `C08`).
  4. **Negation / Missing-Info Gate:** Detect passage explicitly disclaiming the fact (`"does not state the date"`) → `unsupported` (`C05`).
  5. **Numeric & Date Consistency Gate:** Extract normalized INR amounts and ISO dates from both claim and cited passage; exact mismatch (e.g., `2026-03-28` vs `2026-03-30`) → `unsupported` (`C04`); exact match with matching party attribution → `supported` (`C01`, `C03`, `C06`).
  6. **Uncertainty Fallback:** Any case not cleanly decided by gates 1–5 returns `needs review` (counted separately, never counted as correct in accuracy).

### 4.6 Contextual Meeting Role Classifier & Minutes (`vaidh/meetings/`)
- **Model:** `distilbert-base-uncased` + linear 12-class classification head (weights updated via AdamW, `lr=3e-5`, linear warmup, early stopping on `dev.jsonl` macro-F1).
- **Context Strategy (identical for initial baseline & fine-tuned model):**
  - Load full transcript from `source_file` relative to pack root.
  - Build input string: `"{prev_turn_speaker}: {prev_turn_text_tail} [SEP] Speaker: {speaker} | Target: {span_text} [SEP] {next_turn_speaker}: {next_turn_text_head}"` truncated symmetrically to max 256–320 tokens (captures surrounding commitment/cancellation/proposal context without losing the target span; verified avg span is 11 words, max 28 words).
  - Never pass `origin`, `original_turn_id`, `split`, `label`, or manifest scope as features.
- **Initial Baseline:** Same `DistilBertForSequenceClassification(num_labels=12)` architecture with pretrained encoder weights and freshly initialized (fixed seed) 12-label head, evaluated on exact same `public_eval.jsonl` spans and context strings before any training steps.
- **Class Imbalance Handling:** Use inverse-sqrt class weights in `CrossEntropyLoss` (tuned strictly on `dev.jsonl`) so minority roles (`LEGAL_REFERENCE`: 121, `SCHEDULED_EVENT`: 122, `RISK`: 129, `LEGAL_INTERPRETATION`: 129) contribute fairly to macro-F1.
- **Minutes Generator:** Deterministic state machine over ordered predicted spans of `client_a_meeting.txt`:
  - Separates `DECISION`, `ACTION_ITEM`, `DOCUMENT_STATUS`, `FACT`, `RISK`, `SCHEDULED_EVENT`, `OPEN_QUESTION`, and `RECOMMENDATION` (kept strictly under *Proposals / Not Authorised*).
  - Links `ACTION_ITEM` to assignee **only** when speaker accepts (`"I will..."`) or explicitly names an assignee (`"Arjun, please..."`), else `"not stated"`.
  - Links `ACTION_ITEM` to `DEADLINE` **only** when a dated/adjacent `DEADLINE` span exists and no negation (`"not set a deadline"`) overrides it, else `"not stated"`.
  - Tracks later turn revisions/deferrals/cancellations (e.g., M10 proposal rejected/deferred into M11 review decision).
  - Attaches clickable `(turn_id, offset_start, offset_end, exact_text)` to every bullet.

### 4.7 Client Isolation, Scoped Caching & Error Handling
- **Scoped Cache Key:** `(matter_id, operation, active_doc_versions_hash, query_or_input_hash, model_version)` — switching client or switching `response_v1` → `response_v2` automatically misses stale cache entries.
- **Structured Error Envelope:**
  ```json
  {
    "ok": false,
    "step": "pdf_extraction | ocr | retrieval | reranking | claim_check | meeting_predict",
    "error_type": "CorruptFileError | ModelUnavailableError | AccessDeniedError",
    "message": "Human-readable explanation without leaking private data",
    "recoverable": true,
    "fallback_used": "none | native_text_only | lexical_bm25_only",
    "timestamp_utc": "..."
  }
  ```
- Every error appends to `artifacts/logs/diagnostics.jsonl` with timestamp, `matter_id`, and step name (never logging Client B private text into Client A logs).

---

## 5. Key Data Contracts (SQLite Tables)

1. **`documents`**: `(document_id, version_id, matter_id, scope, title, file_path, sha256, language, is_synthetic, is_active, revision_of, page_count, ingested_at)` — Primary Key `(document_id, version_id)`.
2. **`document_aliases`**: `(alias_id, document_id, version_id, alias_path, sha256, detected_at)` — records identical duplicate uploads (e.g., Hindi duplicate PDF).
3. **`extracted_pages`**: `(document_id, version_id, physical_page, extraction_method, text, char_count, ocr_triggered, warnings_json)` — Primary Key `(document_id, version_id, physical_page)`.
4. **`citation_anchors`**: `(anchor_id, matter_id, document_id, version_id, physical_page, offset_start, offset_end, exact_text, created_at)` — immutable; never rewritten on `v2` activation.
5. **`diagnostics_log`**: `(log_id, timestamp_utc, matter_id, step, level, error_type, message, details_json)`.
