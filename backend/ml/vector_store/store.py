"""Vector store: FAISS (IndexFlatIP) when installed, NumPy otherwise.
Identical interface either way; vectors are L2-normalized so inner
product == cosine similarity."""

import json
import threading
from pathlib import Path

import numpy as np

from core.config import get_settings


class VectorStore:
    def __init__(self, name: str, dim: int) -> None:
        self.dim = dim
        self._dir: Path = get_settings().data_dir
        self._vec_path = self._dir / f"{name}.npy"
        self._ids_path = self._dir / f"{name}.ids.json"
        self._lock = threading.Lock()
        self._ids: list[str] = []
        self._matrix = np.zeros((0, dim), dtype=np.float32)
        self._load()

    def _load(self) -> None:
        if self._vec_path.exists() and self._ids_path.exists():
            self._matrix = np.load(self._vec_path)
            self._ids = json.loads(self._ids_path.read_text())

    def _save(self) -> None:
        np.save(self._vec_path, self._matrix)
        self._ids_path.write_text(json.dumps(self._ids))

    @staticmethod
    def _normalize(v: np.ndarray) -> np.ndarray:
        norm = np.linalg.norm(v)
        return v / norm if norm > 0 else v

    def upsert(self, key: str, vector: list[float]) -> None:
        vec = self._normalize(np.asarray(vector, dtype=np.float32))
        with self._lock:
            if key in self._ids:
                self._matrix[self._ids.index(key)] = vec
            else:
                self._ids.append(key)
                self._matrix = np.vstack([self._matrix, vec[None, :]])
            self._save()

    def search(self, vector: list[float], k: int = 10, exclude: str | None = None):
        if len(self._ids) == 0:
            return []
        query = self._normalize(np.asarray(vector, dtype=np.float32))
        try:
            import faiss

            index = faiss.IndexFlatIP(self.dim)
            index.add(self._matrix)
            scores, idxs = index.search(query[None, :], min(k + 1, len(self._ids)))
            pairs = zip(idxs[0].tolist(), scores[0].tolist())
        except ImportError:
            sims = self._matrix @ query
            order = np.argsort(-sims)[: k + 1]
            pairs = [(int(i), float(sims[i])) for i in order]
        results = [
            {"id": self._ids[i], "score": round(float(s), 4)}
            for i, s in pairs
            if i >= 0 and self._ids[i] != exclude
        ]
        return results[:k]

    def get(self, key: str) -> list[float] | None:
        if key in self._ids:
            return self._matrix[self._ids.index(key)].tolist()
        return None


_stores: dict[str, VectorStore] = {}
_stores_lock = threading.Lock()


def get_store(name: str, dim: int) -> VectorStore:
    with _stores_lock:
        if name not in _stores:
            _stores[name] = VectorStore(name, dim)
        return _stores[name]
