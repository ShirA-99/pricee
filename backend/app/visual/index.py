"""FAISS index of CLIP image vectors for every listing Pricee has seen (Doc I §2.2.2).

It grows with each comparison and with scripts/seed_index.py, and is saved under the data directory.
Vectors are normalised, so inner product (IndexFlatIP) is cosine similarity.
"""

import json
import threading
from pathlib import Path
from typing import Any

import faiss
import numpy as np

from app.schemas import ProductListing

META_FIELDS = ("platform", "product_id", "title", "brand_model", "category", "image_url", "product_url", "price",
               "currency")


class VisualIndex:
    def __init__(self, directory: Path, dim: int = 512, save_every: int = 50) -> None:
        self._dir = directory
        self._dim = dim
        self._save_every = save_every
        self._lock = threading.Lock()
        self._unsaved = 0
        self._index = faiss.IndexFlatIP(dim)
        self._meta: list[dict[str, Any]] = []
        self._keys: set[str] = set()
        self._load()

    def __len__(self) -> int:
        return self._index.ntotal

    def items(self) -> list[dict[str, Any]]:
        """Metadata of every indexed listing (for the home page's 'Popular to compare')."""
        with self._lock:
            return list(self._meta)

    def get(self, platform: str, product_id: str) -> dict[str, Any] | None:
        with self._lock:
            return next((m for m in self._meta if m["platform"] == platform and m["product_id"] == product_id), None)

    def _load(self) -> None:
        index_path, meta_path = self._dir / "index.faiss", self._dir / "meta.jsonl"
        if index_path.exists() and meta_path.exists():
            index = faiss.read_index(str(index_path))
            meta = [json.loads(line) for line in meta_path.read_text(encoding="utf-8").splitlines() if line]
            if index.ntotal == len(meta) and index.d == self._dim:
                self._index, self._meta = index, meta
                self._keys = {f"{m['platform']}:{m['product_id']}" for m in meta}

    def add(self, listings: list[ProductListing], vectors: list[np.ndarray | None]) -> int:
        added_meta, added_vectors = [], []
        with self._lock:
            for listing, vector in zip(listings, vectors, strict=True):
                key = f"{listing.platform}:{listing.product_id}"
                if vector is None or key in self._keys:
                    continue
                self._keys.add(key)
                added_meta.append(listing.model_dump(mode="json", include=set(META_FIELDS)))
                added_vectors.append(vector)
            if added_vectors:
                self._index.add(np.asarray(added_vectors, dtype="float32"))
                self._meta.extend(added_meta)
                self._unsaved += len(added_vectors)
                if self._unsaved >= self._save_every:
                    self._save_locked()
        return len(added_vectors)

    def search(self, vector: np.ndarray, k: int = 5) -> list[tuple[float, dict[str, Any]]]:
        with self._lock:
            if self._index.ntotal == 0:
                return []
            scores, ids = self._index.search(np.asarray([vector], dtype="float32"), min(k, self._index.ntotal))
            return [(float(s), self._meta[i]) for s, i in zip(scores[0], ids[0], strict=True) if i >= 0]

    def save(self) -> None:
        with self._lock:
            self._save_locked()

    def _save_locked(self) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self._index, str(self._dir / "index.faiss"))
        lines = "\n".join(json.dumps(m, ensure_ascii=False) for m in self._meta)
        (self._dir / "meta.jsonl").write_text(lines + "\n" if lines else "", encoding="utf-8")
        self._unsaved = 0
