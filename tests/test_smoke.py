"""Stage 01 independent component smoke tests (no large model downloads)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from configs.settings import set_global_seed
from vaidh.ingestion.ocr_config import inspect_tesseract
from vaidh.utils.hashing import sha256_text
from vaidh.utils.metrics import (
    character_error_rate,
    claim_metrics,
    macro_f1_fixed_classes,
    mrr_at_k,
    precision_recall_f1,
    recall_at_k,
)
from vaidh.utils.paths import resolve_data_path


def test_pymupdf_opens_sample_pdf() -> None:
    import pymupdf

    pdf_path = resolve_data_path("data/matters/matter-a/petition.pdf")
    with pymupdf.open(pdf_path) as doc:
        assert doc.page_count >= 1
        page_text = doc[0].get_text("text")
        assert isinstance(page_text, str)
        assert len(page_text.strip()) > 0


def test_tesseract_detection_returns_structured_status() -> None:
    status = inspect_tesseract()
    assert isinstance(status.available, bool)
    assert isinstance(status.missing_languages, tuple)
    if not status.available:
        assert status.error is not None
        assert status.supports("eng") is False
        assert status.supports("hin") is False


def test_pytorch_cpu_tensor_operation() -> None:
    import torch

    set_global_seed(42)
    a = torch.tensor([1.0, 2.0, 3.0], device="cpu")
    b = torch.tensor([4.0, 5.0, 6.0], device="cpu")
    assert float(torch.dot(a, b).item()) == 32.0


def test_transformers_and_sentence_transformers_import() -> None:
    import sentence_transformers
    import transformers

    assert hasattr(transformers, "AutoTokenizer")
    assert hasattr(sentence_transformers, "SentenceTransformer")


def test_faiss_index_creation_and_search() -> None:
    import faiss
    import numpy as np

    vecs = np.array(
        [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.9, 0.1, 0.0, 0.0]],
        dtype=np.float32,
    )
    faiss.normalize_L2(vecs)
    index = faiss.IndexFlatIP(4)
    index.add(vecs)
    scores, ids = index.search(vecs[:1], k=2)
    assert index.ntotal == 3
    assert int(ids[0][0]) == 0
    assert int(ids[0][1]) == 2
    assert float(scores[0][0]) > 0.99


def test_bm25_basic_search() -> None:
    from rank_bm25 import BM25Okapi

    corpus = [
        "section 74 penalty reasonable compensation".split(),
        "limitation act bar time expired".split(),
        "arbitration clause expert determination".split(),
    ]
    bm25 = BM25Okapi(corpus)
    scores = bm25.get_scores("section 74 penalty".split())
    assert int(scores.argmax()) == 0


def test_networkx_graph_creation() -> None:
    import networkx as nx

    g = nx.MultiDiGraph()
    g.add_edge("judgment_1", "ICA-S74", relation="MENTIONS_SECTION")
    g.add_edge("ICA-S74", "statute-contract-extract", relation="DEFINED_IN_EXTRACT")
    assert g.number_of_nodes() == 3
    assert nx.has_path(g, "judgment_1", "statute-contract-extract")


def test_streamlit_and_stack_imports() -> None:
    import accelerate
    import datasets
    import fastapi
    import PIL
    import psutil
    import pytesseract
    import sklearn
    import sqlalchemy
    import streamlit
    import tqdm
    import uvicorn

    assert streamlit.__version__
    assert fastapi.__version__
    assert uvicorn.__version__
    assert sqlalchemy.__version__
    assert datasets.__version__
    assert accelerate.__version__
    assert sklearn.__version__
    assert psutil.__version__
    assert tqdm.__version__
    assert PIL.__version__
    assert pytesseract is not None


def test_sqlite_database_creation(tmp_path: Path) -> None:
    db_path = tmp_path / "smoke.db"
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("CREATE TABLE docs (id TEXT PRIMARY KEY, sha256 TEXT)")
        digest = sha256_text("नमस्ते INR 80,000")
        conn.execute("INSERT INTO docs (id, sha256) VALUES (?, ?)", ("d1", digest))
        conn.commit()
        row = conn.execute("SELECT sha256 FROM docs WHERE id='d1'").fetchone()
        assert row is not None and row[0] == digest
    finally:
        conn.close()


def test_metrics_match_assignment_pdf_examples() -> None:
    # PDF p.10 CER: 3 replacements + 1 removal + 2 additions on 200-char ref = 3%
    # Build an unambiguous edit sequence: 3 subs ('b'), 1 deletion (middle 'z'), 2 insertions ('yy')
    ref = ("a" * 99) + "z" + ("a" * 100)
    assert len(ref) == 200
    hyp = ("b" * 3) + ("a" * 96) + ("a" * 100) + "yy"
    assert abs(character_error_rate(ref, hyp) - 0.03) < 1e-9

    # PDF p.10 Entity PRF: TP=3, FP=1, FN=2 -> P=0.75, R=0.60, F1=2/3
    prf = precision_recall_f1(3, 1, 2)
    assert abs(prf["precision"] - 0.75) < 1e-9
    assert abs(prf["recall"] - 0.60) < 1e-9
    assert abs(prf["f1"] - (2 * 0.75 * 0.60 / 1.35)) < 1e-9

    # PDF p.10 Recall@5 & MRR@5
    assert abs(recall_at_k(["X", "B", "Y", "C", "Z", "A"], {"A", "B", "C"}, k=5) - (2 / 3)) < 1e-9
    assert abs((mrr_at_k(["X", "B"], {"B"}) + mrr_at_k(["B", "X"], {"B"}) + mrr_at_k(["X"], {"B"})) / 3 - 0.5) < 1e-9

    # PDF p.11 Claim Accuracy & FAR
    gold = ["supported"] * 3 + ["unsupported"] * 6
    pred = ["supported"] * 2 + ["needs review"] + ["unsupported"] * 4 + ["supported"] + ["needs review"]
    res = claim_metrics(gold, pred)
    assert abs(float(res["accuracy"]) - (6 / 9)) < 1e-9
    assert abs(float(res["false_acceptance_rate"]) - (1 / 6)) < 1e-9
    assert res["needs_review"] == 2
    assert res["supported_accepted"] == 2

    # PDF p.11 Macro-F1 sanity (exact & zero-division safety)
    mf1 = macro_f1_fixed_classes([0, 1], [0, 1], num_classes=12)
    assert abs(float(mf1["macro_f1"]) - (2 / 12)) < 1e-9
