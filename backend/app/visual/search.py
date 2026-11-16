"""Name a product photo so it can be searched for (Doc I objective 4: CLIP visual search).

1. Nearest neighbour in the FAISS index of listings already seen; a close hit lends its title and brand.
2. Otherwise CLIP zero-shot over a product-type and brand vocabulary (labels.yaml).

The photo's CLIP vector is then also used by the matcher to score every candidate's image (40 %).
"""

import asyncio
from pathlib import Path

import numpy as np
import yaml

from app.config import Settings
from app.extraction.normalizer import build_search_terms
from app.extraction.translate import Translator
from app.matching.embeddings import Encoders
from app.matching.images import ImageVectors
from app.schemas import InputType, SourceProduct
from app.visual.index import VisualIndex

LABELS = Path(__file__).with_name("labels.yaml")
NO_BRAND = "an unbranded product"
BRAND_MIN_PROBABILITY = 0.5


class UnreadableImage(ValueError):
    pass


def softmax(logits: np.ndarray) -> np.ndarray:
    exp = np.exp(logits - logits.max())
    return exp / exp.sum()


class VisualSearch:
    def __init__(self, settings: Settings, encoders: Encoders, images: ImageVectors, index: VisualIndex,
                 translator: Translator | None = None, labels_path: Path = LABELS) -> None:
        self._s = settings
        self._encoders = encoders
        self._images = images
        self._index = index
        self._translator = translator
        labels = yaml.safe_load(labels_path.read_text(encoding="utf-8"))
        self._types = [(label, category) for category, items in labels["types"].items() for label in items]
        self._brands = [*labels["brands"], NO_BRAND]
        self._type_vectors: np.ndarray | None = None
        self._brand_vectors: np.ndarray | None = None

    def _label_vectors(self) -> tuple[np.ndarray, np.ndarray]:
        if self._type_vectors is None or self._brand_vectors is None:
            self._type_vectors = self._encoders.clip_text([f"a photo of a {label}" for label, _ in self._types])
            self._brand_vectors = self._encoders.clip_text(
                [f"a photo of a {b} product" if b != NO_BRAND else f"a photo of {b}" for b in self._brands]
            )
        return self._type_vectors, self._brand_vectors

    async def describe(self, image: bytes) -> SourceProduct:
        vector = await self._images.for_bytes(image)
        if vector is None:
            raise UnreadableImage("Couldn't read that image. Try a JPEG, PNG or WebP photo.")

        hits = self._index.search(vector, k=5)
        if hits and hits[0][0] >= self._s.visual_match_min_similarity:
            similarity, meta = hits[0]
            title = meta["title"]
            if self._translator is not None:
                [title] = await asyncio.to_thread(self._translator.to_english, [title])
            return SourceProduct(
                input_type=InputType.IMAGE,
                title=title,
                brand_model=meta.get("brand_model"),
                category=meta.get("category"),
                image_url=meta.get("image_url"),
                search_terms=build_search_terms(title, meta.get("brand_model")),
                note=f"Looks like a product seen before on {meta['platform']} ({similarity:.0%} visual match)",
            )

        type_vectors, brand_vectors = await asyncio.to_thread(self._label_vectors)
        type_probs = softmax(100 * type_vectors @ vector)
        brand_probs = softmax(100 * brand_vectors @ vector)
        label, category = self._types[int(type_probs.argmax())]
        brand_index = int(brand_probs.argmax())
        brand = self._brands[brand_index]
        if brand == NO_BRAND or brand_probs[brand_index] < BRAND_MIN_PROBABILITY:
            brand = None
        title = f"{brand} {label}" if brand else label
        return SourceProduct(
            input_type=InputType.IMAGE,
            title=title,
            brand_model=brand,
            category=category,
            search_terms=build_search_terms(label, brand),
            note=f"Recognised as {title} ({float(type_probs.max()):.0%} sure)",
        )
