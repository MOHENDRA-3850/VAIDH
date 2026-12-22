"""Client- and version-keyed LRU cache for VAIDH query embeddings (Task 5 / T5-03).

Guarantees:
- Every cache key includes `(matter_id, version_signature, model_name, normalized_query)`.
- One client's cached vector can never be returned to another client.
- Version toggles (`response_v1` -> `response_v2`) invalidate affected matter entries.
- Strictly bounded capacity (`max_entries`) keeps CPU RAM usage flat.
"""

from __future__ import annotations

from collections import OrderedDict
from threading import Lock
from typing import Any

import numpy as np


class ScopedQueryCache:
    """Thread-safe bounded LRU cache keyed strictly by client matter and version signature."""

    def __init__(self, max_entries: int = 256) -> None:
        if max_entries < 1:
            raise ValueError("max_entries must be >= 1")
        self.max_entries = max_entries
        self._store: OrderedDict[tuple[str, str, str, str], np.ndarray] = OrderedDict()
        self._lock = Lock()
        self.hits = 0
        self.misses = 0

    @staticmethod
    def _make_key(
        *, matter_id: str, version_sig: str, model_name: str, query: str
    ) -> tuple[str, str, str, str]:
        if not matter_id or not matter_id.strip():
            raise ValueError("matter_id is required for client-scoped cache lookup.")
        norm_q = " ".join(query.strip().lower().split())
        return (matter_id.strip(), version_sig.strip(), model_name.strip(), norm_q)

    def get(
        self, *, matter_id: str, version_sig: str, model_name: str, query: str
    ) -> np.ndarray | None:
        key = self._make_key(
            matter_id=matter_id, version_sig=version_sig, model_name=model_name, query=query
        )
        with self._lock:
            val = self._store.get(key)
            if val is None:
                self.misses += 1
                return None
            self._store.move_to_end(key)
            self.hits += 1
            return val.copy()

    def put(
        self,
        *,
        matter_id: str,
        version_sig: str,
        model_name: str,
        query: str,
        vector: np.ndarray,
    ) -> None:
        key = self._make_key(
            matter_id=matter_id, version_sig=version_sig, model_name=model_name, query=query
        )
        with self._lock:
            self._store[key] = np.ascontiguousarray(vector, dtype=np.float32).copy()
            self._store.move_to_end(key)
            while len(self._store) > self.max_entries:
                self._store.popitem(last=False)

    def invalidate_matter(self, matter_id: str) -> int:
        """Evict every cached entry belonging to `matter_id` (e.g., on version toggle)."""
        removed = 0
        with self._lock:
            for k in list(self._store.keys()):
                if k[0] == matter_id:
                    del self._store[k]
                    removed += 1
        return removed

    def stats(self) -> dict[str, Any]:
        with self._lock:
            return {
                "entries": len(self._store),
                "max_entries": self.max_entries,
                "hits": self.hits,
                "misses": self.misses,
                "hit_rate": round(self.hits / max(1, self.hits + self.misses), 4),
            }
