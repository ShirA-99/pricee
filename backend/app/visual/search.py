"""Name a product photo so it can be searched for (Doc I objective 4: visual search).

1. Google Cloud Vision Web Detection (Lens-style), when an API key is configured.
2. Nearest neighbour in the FAISS index of listings already seen; a close hit lends its title and brand.
3. Otherwise CLIP zero-shot over a product-type and brand vocabulary (labels.yaml).

Each path also offers alternative names for the shopper to pick if the first is wrong. Whichever names the
photo, its CLIP vector is still used by the matcher to score every candidate's image (40 %).
"""

import asyncio
import re
from pathlib import Path

import numpy as np
import yaml

from app.config import Settings
from app.extraction.normalizer import build_search_terms, infer_category
from app.extraction.translate import Translator
from app.matching.embeddings import Encoders
from app.matching.images import ImageVectors
from app.schemas import InputType, SourceProduct
from app.visual.google_vision import GoogleVisionIdentifier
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
                 translator: Translator | None = None, labels_path: Path = LABELS,
                 identifier: GoogleVisionIdentifier | None = None) -> None:
        self._s = settings
        self._encoders = encoders
        self._images = images
        self._index = index
        self._translator = translator
        self._identifier = identifier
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

    def _brand_in(self, text: str) -> str | None:
        lowered = text.lower()
        return next((b for b in self._brands[:-1] if re.search(rf"\b{re.escape(b.lower())}\b", lowered)), None)

    def _source(self, title: str, note: str, alternatives: list[str], brand: str | None = None,
                category: str | None = None, image_url: str | None = None) -> SourceProduct:
        brand = brand or self._brand_in(title)
        return SourceProduct(
            input_type=InputType.IMAGE,
            title=title,
            brand_model=brand,
            category=category or infer_category(title),
            image_url=image_url,
            search_terms=build_search_terms(title, brand),
            note=note,
            alternatives=[a for a in alternatives if a.lower() != title.lower()][:3],
        )

    async def describe(self, image: bytes, name: str | None = None) -> SourceProduct:
        """Name the photo: the shopper's chosen name, else Google Cloud Vision, else FAISS, else CLIP zero-shot."""
        if name:
            return self._source(name.strip(), f"Searching for “{name.strip()}”", [])

        if self._identifier is not None:
            found = await self._identifier.identify(image)
            if found is not None:
                return self._source(found.name, f"Identified by Google Cloud Vision as “{found.name}”",
                                    found.alternatives, brand=found.brand)

        vector = await self._images.for_bytes(image)
        if vector is None:
            raise UnreadableImage("Couldn't read that image. Try a JPEG, PNG or WebP photo.")

        hits = self._index.search(vector, k=5)
        if hits and hits[0][0] >= self._s.visual_match_min_similarity:
            titles = [meta["title"] for _, meta in hits]
            if self._translator is not None:
                titles = await asyncio.to_thread(self._translator.to_english, titles)
            similarity, meta = hits[0]
            return self._source(
                titles[0], f"Looks like a product seen before on {meta['platform']} ({similarity:.0%} visual match)",
                list(dict.fromkeys(titles[1:])), brand=meta.get("brand_model"), category=meta.get("category"),
                image_url=meta.get("image_url"),
            )

        type_vectors, brand_vectors = await asyncio.to_thread(self._label_vectors)
        type_probs = softmax(100 * type_vectors @ vector)
        brand_probs = softmax(100 * brand_vectors @ vector)
        ranked_types = [int(i) for i in np.argsort(-type_probs)[:4]]
        label, category = self._types[ranked_types[0]]
        brand_index = int(brand_probs.argmax())
        brand = self._brands[brand_index]
        if brand == NO_BRAND or brand_probs[brand_index] < BRAND_MIN_PROBABILITY:
            brand = None
        title = f"{brand} {label}" if brand else label
        others = [f"{brand} {self._types[i][0]}" if brand else self._types[i][0] for i in ranked_types[1:]]
        return self._source(title, f"Recognised as {title} ({float(type_probs.max()):.0%} sure)", others,
                            brand=brand, category=category)
