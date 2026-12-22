"""Dense embedding retriever using Sentence Transformers + FAISS (IndexFlatIP cosine).

Preferred model: `BAAI/bge-small-en-v1.5` (384-d, ~127 MB, CPU-friendly).
Never silently substitutes a different embedding model if download/loading fails.

Hardware & Windows safety:
- Imports `faiss` BEFORE `torch` / `sentence_transformers` to avoid Windows 0xc0000008
  DLL init conflict.
- Conservative default `batch_size=8` for low-RAM CPU execution.
- Frees temporary arrays & tracks process RSS RAM (MiB) via `psutil`.
"""

from __future__ import annotations

import gc
import json
import os
from pathlib import Path
from typing import Any

# Windows OpenMP guard & import-first rule
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
import faiss  # noqa: E402
import numpy as np  # noqa: E402
import psutil  # noqa: E402

from configs.settings import DENSE_EMBEDDING_MODEL
from vaidh.retrieval.bm25_retriever import RetrievalHit
from vaidh.retrieval.filters import MetadataFilter
from vaidh.retrieval.retrieval_chunker import RetrievalChunk
from vaidh.utils.paths import assert_not_inside_data_root

BGE_QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "


class DenseModelUnavailableError(RuntimeError):
    """Raised when the configured dense embedding model cannot be downloaded or loaded."""


def current_rss_mib() -> float:
    """Return current process RSS memory usage in MiB."""
    return psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)


class DenseRetriever:
    """FAISS IndexFlatIP dense retriever with deterministic vector_id -> chunk mapping."""

    def __init__(
        self,
        *,
        model_name: str = DENSE_EMBEDDING_MODEL,
        chunks: list[RetrievalChunk],
        index: faiss.IndexFlatIP,
        vector_meta: list[dict[str, Any]],
        model: Any | None = None,
        dimension: int | None = None,
        build_stats: dict[str, Any] | None = None,
    ) -> None:
        self.model_name = model_name
        self.chunks = chunks
        self.index = index
        self.vector_meta = vector_meta
        self._model = model
        self.dimension = dimension or int(index.d)
        self.build_stats = build_stats or {}
        self._chunk_by_id: dict[str, RetrievalChunk] = {c.chunk_id: c for c in chunks}
        self._query_prefix = BGE_QUERY_INSTRUCTION if "bge-" in model_name.lower() else ""

    @staticmethod
    def _load_model(model_name: str, *, local_files_only: bool = False) -> Any:
        try:
            from sentence_transformers import SentenceTransformer

            return SentenceTransformer(
                model_name,
                device="cpu",
                local_files_only=local_files_only,
            )
        except Exception as exc:
            raise DenseModelUnavailableError(
                f"Failed to load embedding model '{model_name}' "
                f"(local_files_only={local_files_only}): {exc}. "
                "VAIDH will not silently substitute a different model."
            ) from exc

    def ensure_model(self, *, local_files_only: bool = False) -> Any:
        """Lazily load the SentenceTransformer model only when encoding queries."""
        if self._model is None:
            self._model = self._load_model(self.model_name, local_files_only=local_files_only)
        return self._model

    @classmethod
    def build_index(
        cls,
        chunks: list[RetrievalChunk],
        *,
        model_name: str = DENSE_EMBEDDING_MODEL,
        batch_size: int = 8,
        local_files_only: bool = False,
        progress_callback: Any | None = None,
    ) -> "DenseRetriever":
        """Embed all chunks on CPU in conservative batches and build normalized FAISS IndexFlatIP."""
        if not chunks:
            raise ValueError("Cannot build dense index from an empty chunk list.")

        ram_start = current_rss_mib()
        ram_peak = ram_start
        model = cls._load_model(model_name, local_files_only=local_files_only)
        ram_peak = max(ram_peak, current_rss_mib())

        texts = [f"{c.title}\n{c.text}" for c in chunks]
        total = len(texts)
        vec_blocks: list[np.ndarray] = []

        for start in range(0, total, batch_size):
            batch = texts[start : start + batch_size]
            emb = model.encode(
                batch,
                batch_size=batch_size,
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
            )
            emb_f32 = np.ascontiguousarray(emb, dtype=np.float32)
            vec_blocks.append(emb_f32)
            ram_peak = max(ram_peak, current_rss_mib())
            if progress_callback and (
                (start // batch_size) % 25 == 0 or start + batch_size >= total
            ):
                progress_callback(min(start + batch_size, total), total, current_rss_mib())

        matrix = np.ascontiguousarray(np.vstack(vec_blocks), dtype=np.float32)
        del vec_blocks
        # Explicitly guarantee unit L2 norm for cosine similarity via inner product
        faiss.normalize_L2(matrix)

        dim = int(matrix.shape[1])
        index = faiss.IndexFlatIP(dim)
        index.add(matrix)
        ram_peak = max(ram_peak, current_rss_mib())

        vector_meta: list[dict[str, Any]] = []
        for vid, chunk in enumerate(chunks):
            meta = chunk.to_metadata()
            meta["vector_id"] = vid
            vector_meta.append(meta)

        del matrix
        gc.collect()

        build_stats = {
            "model_name": model_name,
            "dimension": dim,
            "vectors_indexed": int(index.ntotal),
            "batch_size": batch_size,
            "ram_start_mib": round(ram_start, 2),
            "ram_peak_mib": round(ram_peak, 2),
            "ram_end_mib": round(current_rss_mib(), 2),
            "query_instruction": BGE_QUERY_INSTRUCTION if "bge-" in model_name.lower() else "",
        }
        return cls(
            model_name=model_name,
            chunks=chunks,
            index=index,
            vector_meta=vector_meta,
            model=model,
            dimension=dim,
            build_stats=build_stats,
        )

    def search(
        self,
        query: str,
        *,
        top_k: int = 20,
        metadata_filter: MetadataFilter | None = None,
        local_files_only: bool = False,
    ) -> list[RetrievalHit]:
        """Encode `query`, score all FAISS vectors, enforce `metadata_filter`, return top_k."""
        if not isinstance(query, str) or not query.strip() or self.index.ntotal == 0:
            return []
        query = query.replace("\x00", " ")
        model = self.ensure_model(local_files_only=local_files_only)
        q_text = f"{self._query_prefix}{query.strip()}"
        q_vec = model.encode(
            [q_text],
            batch_size=1,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        q_f32 = np.ascontiguousarray(q_vec, dtype=np.float32)
        faiss.normalize_L2(q_f32)

        # Search full flat index (exact cosine) so strict filters never starve candidates
        active_filter = metadata_filter or MetadataFilter()
        scores, ids = self.index.search(q_f32, int(self.index.ntotal))

        hits: list[RetrievalHit] = []
        rank = 0
        for sc, vid in zip(scores[0], ids[0]):
            if vid < 0:
                continue
            meta = self.vector_meta[int(vid)]
            if not active_filter.matches(meta):
                continue
            chunk = self._chunk_by_id[meta["chunk_id"]]
            rank += 1
            f_score = float(sc)
            hits.append(
                RetrievalHit(
                    rank=rank,
                    score=f_score,
                    chunk=chunk,
                    method="dense",
                    dense_rank=rank,
                    dense_score=f_score,
                )
            )
            if rank >= top_k:
                break
        return hits

    def save(self, directory: str | Path) -> dict[str, Path]:
        """Persist FAISS index, vector-ID metadata mapping, and build stats."""
        out_dir = assert_not_inside_data_root(directory)
        out_dir.mkdir(parents=True, exist_ok=True)
        index_path = out_dir / "faiss.index"
        meta_path = out_dir / "vector_metadata.json"
        stats_path = out_dir / "dense_build_stats.json"

        faiss.write_index(self.index, str(index_path))
        meta_path.write_text(
            json.dumps(self.vector_meta, ensure_ascii=False), encoding="utf-8"
        )
        stats_path.write_text(
            json.dumps(self.build_stats, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        return {"index": index_path, "metadata": meta_path, "stats": stats_path}

    @classmethod
    def load(
        cls,
        directory: str | Path,
        chunks: list[RetrievalChunk],
        *,
        load_model: bool = False,
        local_files_only: bool = False,
    ) -> "DenseRetriever":
        """Load a persisted FAISS index and vector-ID mapping aligned to `chunks`."""
        d = Path(directory)
        index = faiss.read_index(str(d / "faiss.index"))
        vector_meta = json.loads((d / "vector_metadata.json").read_text(encoding="utf-8"))
        stats_path = d / "dense_build_stats.json"
        stats = json.loads(stats_path.read_text(encoding="utf-8")) if stats_path.is_file() else {}
        model_name = stats.get("model_name", DENSE_EMBEDDING_MODEL)
        model = cls._load_model(model_name, local_files_only=local_files_only) if load_model else None
        return cls(
            model_name=model_name,
            chunks=chunks,
            index=index,
            vector_meta=vector_meta,
            model=model,
            dimension=int(index.d),
            build_stats=stats,
        )

    def release_model(self) -> None:
        """Drop model reference to free RAM when only persisted artifacts are needed."""
        self._model = None
        gc.collect()
