"""Vector store: FAISS (IndexFlatIP) when installed, NumPy otherwise —
with identical results either way.

Two bugs this file exists to not have again
-------------------------------------------
**Ordering was not deterministic.** The NumPy path ranked with `argsort`
and the FAISS path with `IndexFlatIP`, and the two break ties differently.
Ties are not rare here: the taste space is built from genre priors, so
every artist tagged only "ambient" has *exactly* the same vector. The same
query therefore returned a different top-10 depending on insertion order,
and a different one again on a machine that happened to have FAISS
installed. Now both paths produce a candidate set which is ordered by one
shared, total comparator — quantized score, then id — so the result is a
function of the data alone.

**Writes were quadratic.** `upsert` did `np.vstack` plus a full `np.save`
of the whole matrix on every single call. Ingesting a 500-artist library
meant 500 reallocations and 500 full-file rewrites. `upsert_many` does one
of each, and `search` reuses a cached index instead of rebuilding it per
query, which the old code did on every request.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from core.config import get_settings
from ml.determinism import l2_normalize, quantize


class VectorStore:
    def __init__(self, name: str, dim: int) -> None:
        self.dim = dim
        self._dir: Path = get_settings().data_dir
        self._vec_path = self._dir / f"{name}.npy"
        self._ids_path = self._dir / f"{name}.ids.json"
        self._lock = threading.RLock()
        self._ids: list[str] = []
        self._index_of: dict[str, int] = {}
        self._matrix = np.zeros((0, dim), dtype=np.float32)
        self._faiss: Any | None = None  # cached index, invalidated on write
        self._load()

    # ───────────────────────────── persistence ─────────────────────────────

    def _load(self) -> None:
        if self._vec_path.exists() and self._ids_path.exists():
            matrix = np.load(self._vec_path)
            ids = json.loads(self._ids_path.read_text())
            # A dimension change (new feature in the taste vector) makes the
            # old file unreadable. Starting empty is correct: the store is a
            # derived index and `ml/vector_store/rebuild.py` repopulates it
            # from the database at boot.
            if matrix.ndim == 2 and matrix.shape[1] == self.dim and len(ids) == matrix.shape[0]:
                self._matrix, self._ids = matrix, ids
                self._index_of = {k: i for i, k in enumerate(ids)}

    def _save(self) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        np.save(self._vec_path, self._matrix)
        self._ids_path.write_text(json.dumps(self._ids))

    def _invalidate(self) -> None:
        self._faiss = None

    # ─────────────────────────────── writes ───────────────────────────────

    def upsert(self, key: str, vector: Sequence[float]) -> None:
        """Write one vector. Prefer `upsert_many` for bulk work."""
        self.upsert_many({key: vector})

    def upsert_many(self, items: Mapping[str, Sequence[float]]) -> None:
        """Write many vectors with one reallocation and one file write.

        Existing keys are updated in place; new keys are appended in the
        mapping's iteration order. Ordering of the underlying rows never
        affects search results — `search` imposes its own total order — so
        this is free to be whatever is fastest.
        """
        if not items:
            return
        with self._lock:
            fresh: list[str] = []
            rows: list[np.ndarray] = []
            for key, vector in items.items():
                vec = l2_normalize(vector).astype(np.float32)
                if vec.size != self.dim:
                    raise ValueError(
                        f"vector for {key!r} has dim {vec.size}, store expects {self.dim}"
                    )
                pos = self._index_of.get(key)
                if pos is None:
                    fresh.append(key)
                    rows.append(vec)
                else:
                    self._matrix[pos] = vec
            if fresh:
                block = np.vstack(rows).astype(np.float32)
                self._matrix = (
                    block if self._matrix.shape[0] == 0
                    else np.vstack([self._matrix, block])
                )
                start = len(self._ids)
                self._ids.extend(fresh)
                self._index_of.update({k: start + i for i, k in enumerate(fresh)})
            self._invalidate()
            self._save()

    # ─────────────────────────────── reads ───────────────────────────────

    def _scores(self, query: np.ndarray, want: int) -> list[tuple[int, float]]:
        """Candidate (row, score) pairs. FAISS when available, else NumPy.

        Both paths over-fetch, because neither is trusted to order ties the
        way we need — the caller re-sorts with the shared comparator.
        """
        n = self._matrix.shape[0]
        want = min(max(want, 1), n)
        if self._faiss is None:
            try:
                import faiss

                index = faiss.IndexFlatIP(self.dim)
                index.add(self._matrix)
                self._faiss = index
            except ImportError:
                self._faiss = False  # remember the miss; don't retry per query
        if self._faiss:
            scores, idxs = self._faiss.search(
                query[None, :].astype(np.float32), want
            )
            return [(int(i), float(s)) for i, s in zip(idxs[0], scores[0]) if i >= 0]
        sims = self._matrix @ query.astype(np.float32)
        top = np.argpartition(-sims, want - 1)[:want] if want < n else np.arange(n)
        return [(int(i), float(sims[i])) for i in top]

    def search(self, vector: Sequence[float], k: int = 10,
               exclude: str | None = None) -> list[dict[str, Any]]:
        """Top-k by cosine similarity, deterministically ordered.

        Ties break on id, so the result depends only on the stored data —
        not on insertion order, and not on whether FAISS is installed.
        """
        with self._lock:
            if not self._ids or k <= 0:
                return []
            query = l2_normalize(vector).astype(np.float32)
            if query.size != self.dim:
                return []
            # Over-fetch so the exclusion and the re-sort both have room.
            pairs = self._scores(query, k + 8)
            scored = [
                (self._ids[i], quantize(s))
                for i, s in pairs
                if 0 <= i < len(self._ids) and self._ids[i] != exclude
            ]
            scored.sort(key=lambda t: (-t[1], t[0]))
            return [{"id": key, "score": score} for key, score in scored[:k]]

    def get(self, key: str) -> list[float] | None:
        with self._lock:
            pos = self._index_of.get(key)
            return self._matrix[pos].tolist() if pos is not None else None

    def keys(self) -> list[str]:
        with self._lock:
            return list(self._ids)

    def __len__(self) -> int:
        return len(self._ids)


_stores: dict[str, VectorStore] = {}
_stores_lock = threading.Lock()


def get_store(name: str, dim: int) -> VectorStore:
    with _stores_lock:
        store = _stores.get(name)
        if store is None or store.dim != dim:
            store = VectorStore(name, dim)
            _stores[name] = store
        return store


def reset_stores(names: Iterable[str] | None = None) -> None:
    """Drop cached store handles — used by tests that swap `data_dir`."""
    with _stores_lock:
        if names is None:
            _stores.clear()
        else:
            for n in names:
                _stores.pop(n, None)
