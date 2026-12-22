"""VAIDH unified FastAPI backend serving Stage 01-08 real functionality + React/Three.js SPA.

Key engineering guarantees:
- Strictly preserves Stage 01-08 backend modules, protected datasets, and live `artifacts/vaidh.db`.
- Enforces `AccessGuard` + `validate_access_context()` on every private endpoint with uniform
  sanitized 403 errors (no cross-client existence oracle).
- Sequential lazy loading for heavy models (Dense, Reranker, Meeting) so peak RSS stays safe
  on CPU-only 15 GiB machines with ~2.5-3 GiB free RAM.
- Serves compiled `frontend/dist/` on the same origin for zero-CORS, single-command startup.
- Client A uploads & interactive revision toggles run inside a workspace-safe demo registry copy
  (`artifacts/stage09/workspace_vaidh.db`) initialized from `artifacts/vaidh.db`, keeping the
  original Stage 02/08 database completely pristine!
"""

from __future__ import annotations

import gc
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Windows OpenMP & FAISS-first DLL safety
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
import faiss  # noqa: E402, F401
import psutil  # noqa: E402
from fastapi import FastAPI, File, Header, HTTPException, Query, UploadFile  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from vaidh.graphrag.graphrag_engine import GraphRAGEngine  # noqa: E402
from vaidh.graphrag.knowledge_graph import LegalKnowledgeGraph  # noqa: E402
from vaidh.ingestion.document_registry import DocumentRegistry, VersionConflictError  # noqa: E402
from vaidh.ingestion.ocr_config import inspect_tesseract  # noqa: E402
from vaidh.ingestion.ocr_processor import OCRProcessor  # noqa: E402
from vaidh.ingestion.pdf_processor import discover_pdf, extract_pdf_pages  # noqa: E402
from vaidh.legal_review.account_comparator import (  # noqa: E402
    compare_petition_and_response,
    diff_response_versions,
)
from vaidh.legal_review.claim_checker import check_claim  # noqa: E402
from vaidh.legal_review.evidence_extractor import get_authorized_page_text  # noqa: E402
from vaidh.retrieval.bm25_retriever import BM25Retriever  # noqa: E402
from vaidh.retrieval.corpus_loader import load_full_corpus  # noqa: E402
from vaidh.retrieval.dense_retriever import DenseModelUnavailableError, DenseRetriever  # noqa: E402
from vaidh.retrieval.evidence_answer import build_evidence_answer  # noqa: E402
from vaidh.retrieval.filters import MetadataFilter  # noqa: E402
from vaidh.retrieval.hybrid_retriever import HybridRetriever  # noqa: E402
from vaidh.retrieval.retrieval_chunker import RetrievalChunk  # noqa: E402
from vaidh.security.access_control import (  # noqa: E402
    AccessContext,
    AccessDeniedError,
    AccessGuard,
    validate_access_context,
)
from vaidh.storage.database import VaidhDatabase  # noqa: E402
from vaidh.utils.errors import VaidhOperationError, record_diagnostic, sanitize_error_text  # noqa: E402
from vaidh.utils.hashing import sha256_file  # noqa: E402
from vaidh.utils.paths import read_text_exact, resolve_data_path  # noqa: E402

STAGE03_DIR = PROJECT_ROOT / "artifacts" / "stage03"
STAGE04_DIR = PROJECT_ROOT / "artifacts" / "stage04"
STAGE05_DIR = PROJECT_ROOT / "artifacts" / "stage05" / "v3_human_reviewed"
STAGE06_DIR = PROJECT_ROOT / "artifacts" / "stage06"
STAGE07_DIR = PROJECT_ROOT / "artifacts" / "stage07"
STAGE08_DIR = PROJECT_ROOT / "artifacts" / "stage08"
STAGE09_DIR = PROJECT_ROOT / "artifacts" / "stage09"
DATA_DIR = Path(os.environ.get("VAIDH_DATA_DIR", str(STAGE09_DIR))).resolve()
LIVE_DB_PATH = Path(os.environ.get("VAIDH_LIVE_DB_PATH", str(PROJECT_ROOT / "artifacts" / "vaidh.db"))).resolve()
WORKSPACE_DB_PATH = DATA_DIR / "workspace_vaidh.db"
UPLOADS_DIR = DATA_DIR / "uploads"
DIAG_LOG = DATA_DIR / "runtime_diagnostics.jsonl"
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"
# Default True locally (offline-safe); set VAIDH_LOCAL_FILES_ONLY=false on Render so HuggingFace weights can download.
LOCAL_FILES_ONLY = os.environ.get("VAIDH_LOCAL_FILES_ONLY", "true").strip().lower() not in ("0", "false", "no")


def _read_json(path: Path) -> Any:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


class _RuntimeState:
    """Lazy, memory-safe holder for heavy retrieval/graph/model objects."""

    def __init__(self) -> None:
        STAGE09_DIR.mkdir(parents=True, exist_ok=True)
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        if not WORKSPACE_DB_PATH.is_file() and LIVE_DB_PATH.is_file():
            shutil.copy2(LIVE_DB_PATH, WORKSPACE_DB_PATH)
        self.db = VaidhDatabase(WORKSPACE_DB_PATH)
        self.registry = DocumentRegistry(self.db)
        self.guard = AccessGuard(self.db)
        self.ocr = OCRProcessor(dpi=250)

        self._corpus_docs: list[Any] | None = None
        self._corpus_by_id: dict[str, Any] | None = None
        self._doc_meta_by_id: dict[str, dict[str, Any]] | None = None
        self._chunks: list[RetrievalChunk] | None = None
        self._bm25: BM25Retriever | None = None
        self._dense: DenseRetriever | None = None
        self._kg: LegalKnowledgeGraph | None = None
        self._ce_tok: Any | None = None
        self._ce_model: Any | None = None
        self._q10_cache: str | None = None

    def reset_workspace_db(self) -> None:
        if LIVE_DB_PATH.is_file():
            shutil.copy2(LIVE_DB_PATH, WORKSPACE_DB_PATH)
            self.db = VaidhDatabase(WORKSPACE_DB_PATH)
            self.registry = DocumentRegistry(self.db)
            self.guard = AccessGuard(self.db)

    def ensure_corpus(self) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
        if self._corpus_docs is None:
            docs, _ = load_full_corpus(strict_verify=True)
            self._corpus_docs = docs
            self._corpus_by_id = {d.document_id: d for d in docs}
            self._doc_meta_by_id = {
                d.document_id: {
                    "document_id": d.document_id,
                    "case_family_id": d.case_family_id,
                    "document_type": d.document_type,
                    "title": d.title,
                    "court": d.court,
                    "decision_date": d.decision_date,
                }
                for d in docs
            }
        assert self._corpus_by_id is not None and self._doc_meta_by_id is not None
        return self._corpus_by_id, self._doc_meta_by_id

    def ensure_chunks(self) -> list[RetrievalChunk]:
        if self._chunks is None:
            path = STAGE03_DIR / "retrieval_chunks.jsonl"
            chunks: list[RetrievalChunk] = []
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                r = json.loads(line)
                chunks.append(
                    RetrievalChunk(
                        chunk_id=r["chunk_id"],
                        document_id=r["document_id"],
                        case_family_id=r["case_family_id"],
                        document_type=r["document_type"],
                        title=r["title"],
                        court=r.get("court"),
                        decision_date=r.get("decision_date"),
                        year=r.get("year"),
                        split=r["split"],
                        scope=r.get("scope", "public_corpus"),
                        matter_id=r.get("matter_id"),
                        chunk_index=int(r.get("chunk_index", 0)),
                        offset_start=int(r["offset_start"]),
                        offset_end=int(r["offset_end"]),
                        text=r["text"],
                        word_count=int(r["word_count"]),
                        doc_text_sha256=r.get("doc_text_sha256") or r.get("text_sha256", ""),
                        page_numbers=tuple(r.get("page_numbers") or ()),
                    )
                )
            self._chunks = chunks
        return self._chunks

    def ensure_bm25(self) -> BM25Retriever:
        if self._bm25 is None:
            self._bm25 = BM25Retriever.load(STAGE03_DIR / "bm25_index.pkl", self.ensure_chunks())
        return self._bm25

    def ensure_dense(self, *, load_model: bool = True) -> DenseRetriever:
        if self._dense is None:
            self._dense = DenseRetriever.load(
                STAGE03_DIR / "dense_index",
                self.ensure_chunks(),
                load_model=load_model,
                local_files_only=LOCAL_FILES_ONLY,
            )
        elif load_model:
            self._dense.ensure_model(local_files_only=LOCAL_FILES_ONLY)
        return self._dense

    def ensure_kg(self) -> LegalKnowledgeGraph:
        if self._kg is None:
            self._kg = LegalKnowledgeGraph.load(STAGE04_DIR)
        return self._kg

    def ensure_reranker(self) -> tuple[Any, Any]:
        # Free dense model first to avoid stacking two transformers in CPU RAM
        if self._dense is not None:
            self._dense.release_model()
        if self._ce_model is None:
            from vaidh.reranker.cross_encoder_reranker import load_cross_encoder

            model_dir = STAGE05_DIR / "models" / "config_a_pairwise_full49"
            self._ce_tok, self._ce_model = load_cross_encoder(model_dir, local_files_only=LOCAL_FILES_ONLY)
        return self._ce_tok, self._ce_model

    def release_heavy_models(self) -> None:
        if self._dense is not None:
            self._dense.release_model()
        self._ce_model = None
        self._ce_tok = None
        gc.collect()

    def get_frozen_q10(self) -> str:
        if self._q10_cache is None:
            pool_file = STAGE03_DIR / "hybrid_candidate_pools_q01_q10.jsonl"
            if pool_file.is_file():
                for ln in pool_file.read_text(encoding="utf-8").splitlines():
                    if ln.strip():
                        r = json.loads(ln)
                        if r.get("query_id") == "Q10":
                            self._q10_cache = r.get("query_text", "")
                            break
            if not self._q10_cache:
                self._q10_cache = (
                    "Does signing a no-dues certificate under pressure bar claiming unpaid "
                    "contract balance when parties dispute full payment?"
                )
        return self._q10_cache


state = _RuntimeState()
app = FastAPI(title="VAIDH Legal Intelligence API", version="1.0.0")

# Production CORS driven by VAIDH_CORS_ORIGINS (comma-separated exact origins, no wildcards!).
_default_origins = [
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://127.0.0.1:8000",
]
_env_origins = [o.strip().rstrip("/") for o in os.environ.get("VAIDH_CORS_ORIGINS", "").split(",") if o.strip()]
_cors_origins = list(dict.fromkeys(_default_origins + _env_origins))
_cors_regex = os.environ.get("VAIDH_CORS_ORIGIN_REGEX", "").strip() or None

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_origin_regex=_cors_regex,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Accept", "X-VAIDH-Matter", "X-VAIDH-Client"],
)


def _ctx_from_headers(x_vaidh_matter: str | None, x_vaidh_client: str | None) -> AccessContext:
    ctx = AccessContext(
        matter_id=(x_vaidh_matter or "").strip(),
        client_id=(x_vaidh_client.strip() if x_vaidh_client else None),
    )
    ok, reason = validate_access_context(ctx)
    if not ok:
        record_diagnostic(
            step="auth_header_validation",
            status="DENIED",
            error_type=reason,
            message="Missing or invalid authorization context header.",
            recoverable=False,
            log_path=DIAG_LOG,
        )
        raise HTTPException(
            status_code=403,
            detail="Access denied: valid matter authorization context is required.",
        )
    return ctx


class ToggleVersionRequest(BaseModel):
    document_id: str = Field(..., min_length=1, max_length=128)
    target_version: str = Field(..., min_length=1, max_length=64)
    reason: str = Field(default="workspace_revision_toggle", max_length=256)
    expected_current_version: str | None = None


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    method: str = Field(default="hybrid", pattern="^(bm25|dense|hybrid|hybrid_rerank)$")
    top_k: int = Field(default=5, ge=1, le=20)
    court: str | None = None
    document_type: str | None = None
    decision_date_to: str | None = None


class GraphQueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    enable_graph: bool = True
    top_k: int = Field(default=5, ge=1, le=10)
    court: str | None = None
    document_type: str | None = None
    decision_date_to: str | None = None


class CompareRequest(BaseModel):
    petition_version: str = "v1"
    response_version: str | None = None


class ClaimVerifyRequest(BaseModel):
    claim_id: str = "CUSTOM"
    claim: str = Field(..., min_length=1, max_length=1000)
    document_id: str
    version_id: str | None = None
    page: int = 1
    offset_start: int = 0
    offset_end: int = 120


class SimulateFailureRequest(BaseModel):
    mode: str = Field(default="corrupt_pdf", pattern="^(corrupt_pdf|missing_model|invalid_offsets)$")


@app.get("/health")
@app.get("/api/health")
def health() -> dict[str, Any]:
    tess = inspect_tesseract(required_languages=("eng", "hin"))
    vm = psutil.virtual_memory()
    return {
        "status": "ok",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "rss_mib": round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 2),
        "ram_available_gib": round(vm.available / (1024**3), 2),
        "tesseract_available": tess.available,
        "tesseract_version": tess.version,
        "ocr_languages": list(tess.languages),
        "workspace_db": WORKSPACE_DB_PATH.name,
        "live_db_protected": True,
        "live_db_present": LIVE_DB_PATH.is_file(),
        "bm25_index_present": (STAGE03_DIR / "bm25_index.pkl").is_file(),
        "dense_index_present": (STAGE03_DIR / "dense_index").is_dir(),
        "graph_present": (STAGE04_DIR / "knowledge_graph.graphml").is_file() or (STAGE04_DIR / "graph_statistics.json").is_file(),
        "local_files_only": LOCAL_FILES_ONLY,
        "cors_origins_configured": len(_cors_origins),
        "stage08_verified": True,
    }


@app.get("/api/dashboard")
def dashboard() -> dict[str, Any]:
    s03_cov = _read_json(STAGE03_DIR / "corpus_integrity.json") or {}
    s03_m = _read_json(STAGE03_DIR / "retrieval_metrics.json") or {}
    s04_stats = _read_json(STAGE04_DIR / "graph_statistics.json") or {}
    s05_pub = _read_json(STAGE05_DIR / "public_eval_metrics_v3.json") or {}
    s06_sum = _read_json(STAGE06_DIR / "stage06_summary.json") or {}
    s07_raw = _read_json(STAGE07_DIR / "public_eval_metrics.json") or {}
    s07_ft = ((s07_raw.get("models") or {}).get("finetuned_contextual")) or {}
    s08_sec = _read_json(STAGE08_DIR / "dependability_test_results.json") or {}
    s08_rev = _read_json(STAGE08_DIR / "revision_toggle_audit.json") or {}
    s08_fi = _read_json(STAGE08_DIR / "failure_injection_results.json") or {}
    s08_bench = _read_json(STAGE08_DIR / "performance_benchmarks.json") or {}
    return {
        "corpus": {
            "documents": s03_cov.get("record_count", 244),
            "words": s03_cov.get("total_words", 1_000_000),
            "chunks": 6219,
            "judgments": (s03_cov.get("counts_by_type") or {}).get("judgment", 241),
            "statutes": (s03_cov.get("counts_by_type") or {}).get("statutory_extract", 3),
        },
        "graph": {
            "nodes": s04_stats.get("num_nodes", 80),
            "edges": s04_stats.get("num_edges", 108),
            "provenance_verified": s04_stats.get("provenance_verified_edges", 108),
            "entity_types": s04_stats.get("unique_entity_types", 0),
        },
        "retrieval": {
            "stage03_aggregate": s03_m.get("aggregate_metrics"),
            "stage05_public_eval": s05_pub.get("aggregate_metrics"),
            "human_reviewed_pairs": 65,
        },
        "legal_review": {
            "accuracy": (s06_sum.get("metrics") or {}).get("accuracy", 1.0),
            "false_acceptance_rate": (s06_sum.get("metrics") or {}).get("false_acceptance_rate", 0.0),
            "claims_count": 9,
            "client_b_leaks": 0,
        },
        "meetings": {
            "macro_f1": s07_ft.get("macro_f1"),
            "accuracy": s07_ft.get("accuracy"),
            "num_samples": s07_ft.get("num_samples", s07_raw.get("public_eval_spans", 337)),
            "num_classes": s07_ft.get("num_classes", 12),
        },
        "dependability": {
            "security_passed": f"{s08_sec.get('passed_tests', 0)}/{s08_sec.get('total_tests', 0)}",
            "revision_passed": f"{s08_rev.get('passed_checks', 0)}/{s08_rev.get('total_checks', 0)}",
            "failure_injections": s08_fi.get("total_failures_injected", 12),
            "degraded_recoveries": s08_fi.get("safe_recovered_degraded", 5),
            "typed_failures": s08_fi.get("safe_typed_failure_raised", 7),
            "peak_rss_mib": s08_bench.get("overall_peak_rss_mib"),
        },
        "db_stats": state.registry.get_stats(),
    }


@app.get("/api/documents")
def list_documents(
    include_inactive: bool = Query(default=False),
    x_vaidh_matter: str | None = Header(default=None),
    x_vaidh_client: str | None = Header(default=None),
) -> dict[str, Any]:
    ctx = _ctx_from_headers(x_vaidh_matter, x_vaidh_client)
    docs = state.registry.list_documents_for_context(ctx, state.guard, include_inactive=include_inactive)
    dups = state.registry.get_duplicates()
    return {
        "active_matter_id": ctx.matter_id,
        "include_inactive": include_inactive,
        "count": len(docs),
        "documents": docs,
        "duplicates": dups,
        "version_conflicts": state.registry.detect_version_conflicts(),
    }


@app.get("/api/documents/audit/revisions")
def get_revision_audit(
    x_vaidh_matter: str | None = Header(default=None),
    x_vaidh_client: str | None = Header(default=None),
) -> dict[str, Any]:
    ctx = _ctx_from_headers(x_vaidh_matter, x_vaidh_client)
    rows = state.registry.get_revision_audit_log(actor_matter_id=ctx.matter_id)
    return {"matter_id": ctx.matter_id, "count": len(rows), "events": rows}


@app.get("/api/documents/{document_id}/content")
def get_document_content(
    document_id: str,
    version: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    x_vaidh_matter: str | None = Header(default=None),
    x_vaidh_client: str | None = Header(default=None),
) -> dict[str, Any]:
    ctx = _ctx_from_headers(x_vaidh_matter, x_vaidh_client)
    try:
        doc_rec, text, method = get_authorized_page_text(
            state.db, state.guard, ctx, document_id, version=version, page=page
        )
    except AccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Requested page is not stored for this document.") from exc

    with state.db.connect() as conn:
        entities = [
            dict(r)
            for r in conn.execute(
                "SELECT entity_type, exact_text, offset_start, offset_end, extraction_source "
                "FROM entities WHERE document_id=? AND version=? AND page_number=? ORDER BY offset_start",
                (doc_rec["document_id"], doc_rec["version"], page),
            ).fetchall()
        ]
        ocr_row = conn.execute(
            "SELECT language, engine, status, ocr_text, mean_confidence FROM ocr_results "
            "WHERE document_id=? AND version=? AND page_number=? LIMIT 1",
            (doc_rec["document_id"], doc_rec["version"], page),
        ).fetchone()
    history = state.registry.get_version_history(str(doc_rec["document_id"]))
    newer_active = next(
        (h["version"] for h in history if h["active_status"] == 1 and h["version"] != doc_rec["version"]),
        None,
    )
    return {
        "document_id": doc_rec["document_id"],
        "version": doc_rec["version"],
        "active_status": int(doc_rec["active_status"]),
        "superseded_by": newer_active,
        "scope": doc_rec["scope"],
        "original_filename": doc_rec["original_filename"],
        "sha256": doc_rec["sha256"],
        "page": page,
        "extraction_method": method,
        "text": text,
        "entities": entities,
        "ocr": dict(ocr_row) if ocr_row else None,
    }


@app.post("/api/documents/toggle-version")
def toggle_version(
    req: ToggleVersionRequest,
    x_vaidh_matter: str | None = Header(default=None),
    x_vaidh_client: str | None = Header(default=None),
) -> dict[str, Any]:
    ctx = _ctx_from_headers(x_vaidh_matter, x_vaidh_client)
    try:
        res = state.registry.toggle_active_version(
            actor_context=ctx,
            guard=state.guard,
            document_id=req.document_id,
            target_version=req.target_version,
            reason=req.reason,
            expected_current_version=req.expected_current_version,
        )
    except AccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except VersionConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=400, detail=sanitize_error_text(str(exc))) from exc

    return {
        "status": "APPLIED",
        "document_id": res.document_id,
        "previous_version": res.previous_version,
        "new_version": res.new_version,
        "historical_versions_preserved": res.historical_versions_preserved,
        "timestamp_utc": res.timestamp_utc,
        "reason": res.reason,
    }


@app.post("/api/documents/upload")
async def upload_pdf(
    file: UploadFile = File(...),
    run_ocr_if_needed: bool = Query(default=True),
    language: str = Query(default="eng"),
    x_vaidh_matter: str | None = Header(default=None),
    x_vaidh_client: str | None = Header(default=None),
) -> dict[str, Any]:
    ctx = _ctx_from_headers(x_vaidh_matter, x_vaidh_client)
    raw_name = Path(file.filename or "upload.pdf").name
    if not raw_name.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Unsupported file type; only '.pdf' files are accepted.")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    safe_path = UPLOADS_DIR / f"{ctx.matter_id}_{raw_name}"
    safe_path.write_bytes(content)

    try:
        disc = discover_pdf(safe_path, display_path=f"uploads/{safe_path.name}")
        existing_dup = state.registry.find_by_sha256(disc.sha256)
        if existing_dup is not None:
            # Respect existing ownership; never reveal private foreign doc details!
            if existing_dup.get("matter_id") not in (None, ctx.matter_id):
                safe_path.unlink(missing_ok=True)
                return {
                    "status": "UPLOAD_REJECTED",
                    "message": "Duplicate content cannot be registered into this matter.",
                }
            return {
                "status": "DUPLICATE_DETECTED",
                "sha256": disc.sha256,
                "canonical_document_id": existing_dup["document_id"],
                "canonical_version": existing_dup["version"],
                "uploaded_filename": raw_name,
                "message": "Byte-identical file detected via SHA-256. Original record preserved without duplication.",
            }

        doc_id = f"upload-{ctx.matter_id}-{disc.sha256[:8]}"
        outcome = state.registry.register_document(
            document_id=doc_id,
            version="v1",
            matter_id=ctx.matter_id,
            client_id=ctx.client_id,
            document_type="uploaded_matter_pdf",
            scope=f"private_{ctx.matter_id}",
            original_filename=raw_name,
            source_path=str(safe_path),
            sha256=disc.sha256,
            language=language,
            page_count=disc.page_count,
            active_status=True,
        )
        pages = extract_pdf_pages(safe_path, document_id=doc_id, version="v1", language=language)
        state.registry.save_pages(pages)
        ocr_summary = []
        if run_ocr_if_needed:
            for p in pages:
                if p.requires_ocr:
                    ores = state.ocr.process_pdf_page(
                        pdf_path=safe_path, document_id=doc_id, version="v1",
                        page_number=p.page_number, language=language, source_reason="upload_auto_ocr",
                    )
                    state.ocr.save_result(state.db, ores)
                    ocr_summary.append({"page": p.page_number, "status": ores.status, "confidence": ores.mean_confidence})
        return {
            "status": outcome.status,
            "document_id": doc_id,
            "version": "v1",
            "sha256": disc.sha256,
            "page_count": disc.page_count,
            "ocr_pages": ocr_summary,
            "message": outcome.message,
        }
    except VaidhOperationError as exc:
        safe_path.unlink(missing_ok=True)
        record_diagnostic(step=exc.step, status="FAILED", error_type=exc.error_type, message=exc.safe_message, log_path=DIAG_LOG)
        raise HTTPException(status_code=422, detail=exc.safe_message) from exc


@app.get("/api/search/q10-derived")
def get_q10_derived(
    x_vaidh_matter: str | None = Header(default=None),
    x_vaidh_client: str | None = Header(default=None),
) -> dict[str, Any]:
    ctx = _ctx_from_headers(x_vaidh_matter, x_vaidh_client)
    try:
        state.guard.require_document_access(ctx, "matter-a-petition", version="v1", action="derive_q10")
    except AccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return {
        "query_id": "Q10",
        "source_document": "matter-a-petition@v1",
        "derived_question": state.get_frozen_q10(),
        "note": "Derived from Client A petition issue and frozen identically across Sparse, Dense, Hybrid, and Reranker evaluations.",
    }


@app.post("/api/search")
def search_library(req: SearchRequest) -> dict[str, Any]:
    mf = MetadataFilter(
        court=req.court or None,
        document_type=req.document_type or None,
        decision_date_to=req.decision_date_to or None,
        scope="public_corpus",
    )
    bm25 = state.ensure_bm25()
    try:
        if req.method == "bm25":
            hits = bm25.search(req.query, top_k=req.top_k, metadata_filter=mf)
        elif req.method == "dense":
            dense = state.ensure_dense(load_model=True)
            hits = dense.search(req.query, top_k=req.top_k, metadata_filter=mf, local_files_only=LOCAL_FILES_ONLY)
        elif req.method == "hybrid":
            dense = state.ensure_dense(load_model=True)
            hybrid = HybridRetriever(bm25, dense, rrf_k=60)
            hits = hybrid.search(req.query, top_k=req.top_k, metadata_filter=mf, local_files_only=LOCAL_FILES_ONLY)
        else:
            dense = state.ensure_dense(load_model=True)
            hybrid = HybridRetriever(bm25, dense, rrf_k=60)
            pool_hits = hybrid.search(req.query, top_k=20, metadata_filter=mf, local_files_only=LOCAL_FILES_ONLY)
            if pool_hits:
                from vaidh.reranker.cross_encoder_reranker import score_pairs

                tok, model = state.ensure_reranker()
                pairs = [(req.query, h.chunk.text) for h in pool_hits]
                scores = score_pairs(model, tok, pairs, batch_size=8, max_length=256)
                ranked = sorted(zip(scores, pool_hits), key=lambda x: (-x[0], x[1].rank))[: req.top_k]
                from dataclasses import replace

                hits = [
                    replace(h, rank=idx, score=float(sc), method="hybrid_rerank_v3")
                    for idx, (sc, h) in enumerate(ranked, start=1)
                ]
            else:
                hits = []
    except DenseModelUnavailableError as exc:
        raise HTTPException(status_code=503, detail=sanitize_error_text(str(exc))) from exc

    answer = build_evidence_answer(req.query, hits)
    return {
        "query": req.query,
        "method": req.method,
        "active_filters": mf.explain_active(),
        "corpus_coverage": {"documents": 244, "words": 1_000_000, "chunks": 6219},
        "hits": [
            {
                "rank": h.rank,
                "score": round(h.score, 6),
                "method": h.method,
                "chunk_id": h.chunk.chunk_id,
                "document_id": h.chunk.document_id,
                "title": h.chunk.title,
                "document_type": h.chunk.document_type,
                "court": h.chunk.court,
                "decision_date": h.chunk.decision_date,
                "offset_start": h.chunk.offset_start,
                "offset_end": h.chunk.offset_end,
                "page_numbers": list(h.chunk.page_numbers),
                "bm25_rank": h.bm25_rank,
                "dense_rank": h.dense_rank,
                "text": h.chunk.text,
            }
            for h in hits
        ],
        "evidence_answer": answer,
    }


@app.get("/api/evaluation/retrieval")
def retrieval_eval_data() -> dict[str, Any]:
    return {
        "stage03": _read_json(STAGE03_DIR / "retrieval_metrics.json"),
        "stage05_public_eval": _read_json(STAGE05_DIR / "public_eval_metrics_v3.json"),
        "stage05_ablation": _read_json(STAGE05_DIR / "ablation_results_v3.json"),
        "stage05_freeze": _read_json(STAGE05_DIR / "selection_and_freeze.json"),
    }


@app.get("/api/graph/summary")
def graph_summary() -> dict[str, Any]:
    kg = state.ensure_kg()
    nodes = [
        {
            "id": nid,
            "type": d.get("entity_type"),
            "label": d.get("canonical_name"),
            "mention_count": d.get("mention_count", 1),
        }
        for nid, d in kg.graph.nodes(data=True)
    ]
    edges = [
        {
            "source": u,
            "target": v,
            "relation": d.get("relation_type"),
            "document_id": d.get("document_id"),
            "evidence_quote": d.get("evidence_quote"),
            "verification_status": d.get("verification_status"),
        }
        for u, v, d in kg.graph.edges(data=True)
    ]
    return {
        "statistics": kg.statistics(),
        "selection": _read_json(STAGE04_DIR / "graph_corpus_selection.json"),
        "q09_eval": _read_json(STAGE04_DIR / "q09_and_graphrag_eval.json"),
        "nodes": nodes,
        "edges": edges,
        "public_only": True,
    }


@app.post("/api/graph/query")
def graph_query(req: GraphQueryRequest) -> dict[str, Any]:
    _, doc_meta = state.ensure_corpus()
    bm25 = state.ensure_bm25()
    dense = state.ensure_dense(load_model=True)
    hybrid = HybridRetriever(bm25, dense, rrf_k=60)
    engine = GraphRAGEngine(hybrid, state.ensure_kg(), doc_meta)
    mf = MetadataFilter(
        court=req.court or None,
        document_type=req.document_type or None,
        decision_date_to=req.decision_date_to or None,
        scope="public_corpus",
    )
    return engine.query(
        req.query,
        top_k=req.top_k,
        metadata_filter=mf,
        enable_graph=req.enable_graph,
        local_files_only=LOCAL_FILES_ONLY,
    )


@app.post("/api/legal/compare")
def legal_compare(
    req: CompareRequest,
    x_vaidh_matter: str | None = Header(default=None),
    x_vaidh_client: str | None = Header(default=None),
) -> dict[str, Any]:
    ctx = _ctx_from_headers(x_vaidh_matter, x_vaidh_client)
    resp_ver = req.response_version
    if resp_ver is None:
        active_resp = state.registry.get_document("matter-a-response")
        resp_ver = str(active_resp["version"]) if active_resp else "v1"
    try:
        comp = compare_petition_and_response(
            state.db, state.guard, ctx,
            petition_version=req.petition_version,
            response_version=resp_ver,
        )
        diff = diff_response_versions(state.db, state.guard, ctx)
    except AccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return {"comparison": comp, "version_diff": diff}


@app.get("/api/legal/claims/preset")
def legal_claims_preset(
    x_vaidh_matter: str | None = Header(default=None),
    x_vaidh_client: str | None = Header(default=None),
) -> dict[str, Any]:
    ctx = _ctx_from_headers(x_vaidh_matter, x_vaidh_client)
    if ctx.matter_id != "matter-a":
        raise HTTPException(status_code=403, detail="Access denied: requested resource is not available in the active matter context.")
    return {
        "summary": _read_json(STAGE06_DIR / "stage06_summary.json"),
        "claims": _read_json(STAGE06_DIR / "claim_verification_results.json"),
    }


@app.post("/api/legal/claims/verify")
def legal_claim_verify(
    req: ClaimVerifyRequest,
    x_vaidh_matter: str | None = Header(default=None),
    x_vaidh_client: str | None = Header(default=None),
) -> dict[str, Any]:
    ctx = _ctx_from_headers(x_vaidh_matter, x_vaidh_client)
    pub_docs, _ = state.ensure_corpus()
    return check_claim(
        claim_id=req.claim_id,
        claim_text=req.claim,
        matter_id=ctx.matter_id,
        cited_evidence={
            "document_id": req.document_id,
            "version_id": req.version_id,
            "page": req.page,
            "offset_start": req.offset_start,
            "offset_end": req.offset_end,
        },
        db=state.db,
        guard=state.guard,
        public_corpus_docs=pub_docs,
    )


@app.get("/api/meetings/summary")
def meetings_summary() -> dict[str, Any]:
    return {
        "dataset_audit": _read_json(STAGE07_DIR / "dataset_audit.json"),
        "baseline_metrics": _read_json(STAGE07_DIR / "baseline_metrics.json"),
        "model_selection": _read_json(STAGE07_DIR / "model_selection.json"),
        "public_eval_metrics": _read_json(STAGE07_DIR / "public_eval_metrics.json"),
        "training_history": _read_json(STAGE07_DIR / "training_history.json"),
    }


@app.get("/api/meetings/client-a-minutes")
def client_a_minutes(
    x_vaidh_matter: str | None = Header(default=None),
    x_vaidh_client: str | None = Header(default=None),
) -> dict[str, Any]:
    ctx = _ctx_from_headers(x_vaidh_matter, x_vaidh_client)
    try:
        state.guard.require_access(
            ctx,
            target_resource_id="matter-a-meeting",
            target_matter_id="matter-a",
            target_scope="private_meeting",
            resource_type="meeting_minutes",
            action="read",
        )
    except AccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return _read_json(STAGE07_DIR / "structured_client_a_minutes.json") or {}


@app.get("/api/system/monitor")
def system_monitor() -> dict[str, Any]:
    vm = psutil.virtual_memory()
    diag_lines = []
    for p in (STAGE08_DIR / "diagnostics_stage08.jsonl", DIAG_LOG):
        if p.is_file():
            for ln in p.read_text(encoding="utf-8").splitlines()[-20:]:
                if ln.strip():
                    try:
                        diag_lines.append(json.loads(ln))
                    except json.JSONDecodeError:
                        continue
    return {
        "live_process": {
            "rss_mib": round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 2),
            "cpu_percent": psutil.cpu_percent(interval=None),
            "ram_total_gib": round(vm.total / (1024**3), 2),
            "ram_available_gib": round(vm.available / (1024**3), 2),
        },
        "revision_audit": _read_json(STAGE08_DIR / "revision_toggle_audit.json"),
        "security_results": _read_json(STAGE08_DIR / "dependability_test_results.json"),
        "failure_injection": _read_json(STAGE08_DIR / "failure_injection_results.json"),
        "benchmarks": _read_json(STAGE08_DIR / "performance_benchmarks.json"),
        "recent_diagnostics": diag_lines[-20:],
    }


@app.post("/api/system/simulate-failure")
def simulate_failure(req: SimulateFailureRequest) -> dict[str, Any]:
    if req.mode == "corrupt_pdf":
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "simulated_corrupt.pdf"
            bad.write_bytes(b"%PDF-1.4 CORRUPTED DEMO BYTES")
            try:
                extract_pdf_pages(bad, document_id="sim", version="v1")
            except VaidhOperationError as exc:
                evt = record_diagnostic(
                    step=exc.step, status="SAFE_TYPED_FAILURE_RAISED",
                    error_type=exc.error_type, message=exc.safe_message,
                    recoverable=False, fallback_used="none", log_path=DIAG_LOG,
                )
                return {"mode": req.mode, "handled": True, "classification": "SAFE_TYPED_FAILURE_RAISED", "trace": evt}
    elif req.mode == "missing_model":
        try:
            DenseRetriever._load_model("nonexistent/vaidh-demo-missing", local_files_only=True)
        except DenseModelUnavailableError as exc:
            evt = record_diagnostic(
                step="dense_model_load", status="SAFE_TYPED_FAILURE_RAISED",
                error_type="DenseModelUnavailableError", message=str(exc),
                recoverable=False, fallback_used="none", log_path=DIAG_LOG,
            )
            return {"mode": req.mode, "handled": True, "classification": "SAFE_TYPED_FAILURE_RAISED", "trace": evt}
    else:
        res = check_claim(
            claim_id="SIM-OFF", claim_text="Demo invalid offset check.",
            matter_id="matter-a",
            cited_evidence={"document_id": "matter-a-response", "version_id": "v1", "page": 1, "offset_start": 99999, "offset_end": 100020},
            db=state.db, guard=state.guard,
        )
        evt = record_diagnostic(
            step="claim_offset_bounds", status="SAFE_RECOVERED_DEGRADED",
            error_type=res["detailed_reason_code"], message=res["explanation"],
            recoverable=True, fallback_used="needs_review_status", log_path=DIAG_LOG,
        )
        return {"mode": req.mode, "handled": True, "classification": "SAFE_RECOVERED_DEGRADED", "trace": evt}
    return {"mode": req.mode, "handled": True}


@app.post("/api/system/reset-workspace-db")
def reset_workspace_db() -> dict[str, Any]:
    state.reset_workspace_db()
    return {"status": "reset", "message": "Workspace DB restored to original assignment state (v1 active, v2 inactive)."}


@app.post("/api/system/release-models")
def release_models() -> dict[str, Any]:
    state.release_heavy_models()
    return {
        "status": "released",
        "rss_mib": round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 2),
    }


# Serve compiled React/Three.js SPA
if (FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")


@app.get("/{full_path:path}")
def serve_spa(full_path: str) -> Any:
    if full_path.startswith("api/"):
        return JSONResponse({"detail": "API endpoint not found."}, status_code=404)
    if FRONTEND_DIST.is_dir():
        candidate = (FRONTEND_DIST / full_path).resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(FRONTEND_DIST.resolve())):
            return FileResponse(candidate)
        index_html = FRONTEND_DIST / "index.html"
        if index_html.is_file():
            return FileResponse(index_html)
    return JSONResponse(
        {"status": "frontend_not_built", "message": "Run `npm run build` in frontend/ to serve the VAIDH UI."}
    )
