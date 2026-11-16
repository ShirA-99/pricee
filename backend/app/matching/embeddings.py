"""Sentence-transformer encoders: all-MiniLM-L6-v2 for titles, CLIP ViT-B/32 for images (Doc I §2.2).

Models load on first use (or on warm_up at startup) and every call is synchronous and CPU-bound, so callers
run it in a worker thread. All vectors are L2-normalised, so a dot product is the cosine similarity.
"""

import threading

import numpy as np
from PIL import Image
from sentence_transformers import SentenceTransformer


class Encoders:
    def __init__(self, text_model: str, image_model: str) -> None:
        self._names = {"text": text_model, "image": image_model}
        self._models: dict[str, SentenceTransformer] = {}
        self._lock = threading.Lock()

    def _model(self, kind: str) -> SentenceTransformer:
        with self._lock:
            if kind not in self._models:
                self._models[kind] = SentenceTransformer(self._names[kind], device="cpu")
            return self._models[kind]

    def warm_up(self) -> None:
        self._model("text")
        self._model("image")

    def text(self, texts: list[str]) -> np.ndarray:
        return self._model("text").encode(texts, normalize_embeddings=True, convert_to_numpy=True)

    def images(self, images: list[Image.Image]) -> np.ndarray:
        return self._model("image").encode(images, normalize_embeddings=True, convert_to_numpy=True)

    def clip_text(self, texts: list[str]) -> np.ndarray:
        """CLIP's text tower, in the same space as images (used for zero-shot labelling)."""
        return self._model("image").encode(texts, normalize_embeddings=True, convert_to_numpy=True)
