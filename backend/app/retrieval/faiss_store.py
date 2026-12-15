"""Gerenciamento de índices FAISS separados por coleção e abordagem (RN02, RN06)."""

from __future__ import annotations

import shutil
import threading
from pathlib import Path

import faiss
import numpy as np

from app.pdi.base import ApproachName, l2_normalize

# Mantém execução single-thread no FAISS para estabilidade sob worker threads do FastAPI.
faiss.omp_set_num_threads(1)


class FaissIndexStore:
    """Armazena índices FAISS IndexFlatIP (cosseno via vetores L2-normalizados) em disco."""

    def __init__(
        self,
        storage_dir: Path,
        *,
        traditional_dim: int = 34,
        deep_dim: int = 384,
    ) -> None:
        self.indexes_dir = Path(storage_dir) / "indexes"
        self.indexes_dir.mkdir(parents=True, exist_ok=True)
        self.dims: dict[ApproachName, int] = {
            "traditional": int(traditional_dim),
            "deep": int(deep_dim),
        }
        self._cache: dict[tuple[str, ApproachName], faiss.Index] = {}
        self._lock = threading.Lock()

    def _index_path(self, collection_id: str, approach: ApproachName) -> Path:
        return self.indexes_dir / collection_id / f"{approach}.faiss"

    def _prepare_vector(self, vector: np.ndarray, approach: ApproachName) -> np.ndarray:
        expected_dim = self.dims[approach]
        normed = l2_normalize(vector)
        if normed.shape != (expected_dim,):
            raise ValueError(
                f"Dimensão inválida para '{approach}': esperado ({expected_dim},), recebido {normed.shape}."
            )
        return np.ascontiguousarray(normed.reshape(1, expected_dim), dtype=np.float32)

    def _get_or_load_unlocked(self, collection_id: str, approach: ApproachName) -> faiss.Index:
        key = (collection_id, approach)
        if key in self._cache:
            return self._cache[key]

        path = self._index_path(collection_id, approach)
        expected_dim = self.dims[approach]
        if path.exists():
            index = faiss.read_index(str(path))
            if index.d != expected_dim:
                raise ValueError(
                    f"Índice em {path} possui dimensão {index.d}, esperado {expected_dim}."
                )
        else:
            index = faiss.IndexFlatIP(expected_dim)

        self._cache[key] = index
        return index

    def _save_unlocked(self, collection_id: str, approach: ApproachName, index: faiss.Index) -> None:
        path = self._index_path(collection_id, approach)
        path.parent.mkdir(parents=True, exist_ok=True)
        faiss.write_index(index, str(path))

    def get_count(self, collection_id: str, approach: ApproachName) -> int:
        with self._lock:
            index = self._get_or_load_unlocked(collection_id, approach)
            return int(index.ntotal)

    def add_vector(
        self,
        collection_id: str,
        approach: ApproachName,
        vector: np.ndarray,
        *,
        persist: bool = True,
    ) -> int:
        mat = self._prepare_vector(vector, approach)
        with self._lock:
            index = self._get_or_load_unlocked(collection_id, approach)
            assigned_id = int(index.ntotal)
            index.add(mat)
            if persist:
                self._save_unlocked(collection_id, approach, index)
            return assigned_id

    def save(self, collection_id: str, approach: ApproachName) -> None:
        with self._lock:
            index = self._get_or_load_unlocked(collection_id, approach)
            self._save_unlocked(collection_id, approach, index)

    def rebuild_index(
        self,
        collection_id: str,
        approach: ApproachName,
        vectors: list[np.ndarray],
    ) -> list[int]:
        expected_dim = self.dims[approach]
        index = faiss.IndexFlatIP(expected_dim)
        if vectors:
            rows = [self._prepare_vector(vec, approach) for vec in vectors]
            mat = np.ascontiguousarray(np.vstack(rows), dtype=np.float32)
            index.add(mat)

        with self._lock:
            self._cache[(collection_id, approach)] = index
            self._save_unlocked(collection_id, approach, index)

        return list(range(len(vectors)))

    def search(
        self,
        collection_id: str,
        approach: ApproachName,
        query_vector: np.ndarray,
        top_k: int,
    ) -> list[tuple[int, float]]:
        if top_k <= 0:
            return []
        mat = self._prepare_vector(query_vector, approach)
        with self._lock:
            index = self._get_or_load_unlocked(collection_id, approach)
            total = int(index.ntotal)
            if total == 0:
                return []
            k = min(int(top_k), total)
            scores, indices = index.search(mat, k)

        results: list[tuple[int, float]] = []
        for idx, score in zip(indices[0].tolist(), scores[0].tolist()):
            if idx < 0:
                continue
            results.append((int(idx), float(score)))
        return results

    def reset_collection(self, collection_id: str) -> None:
        with self._lock:
            self._cache.pop((collection_id, "traditional"), None)
            self._cache.pop((collection_id, "deep"), None)
            col_dir = self.indexes_dir / collection_id
            if col_dir.exists():
                shutil.rmtree(col_dir)
