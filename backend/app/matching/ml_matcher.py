"""Multi-modal matcher (Doc I objective 2): CLIP image similarity, MiniLM title similarity, specification and
brand/model agreement, combined with the 40/30/20/10 weights."""

import asyncio

import numpy as np

from app.config import Settings
from app.extraction.normalizer import clean_title
from app.extraction.translate import Translator
from app.matching.embeddings import Encoders
from app.matching.images import ImageVectors
from app.matching.scorer import brand_model_similarity, calibrate, combine, spec_similarity
from app.schemas import MatchScore, ProductListing, SourceProduct
from app.visual.index import VisualIndex


class MlMatcher:
    def __init__(self, settings: Settings, encoders: Encoders, images: ImageVectors, translator: Translator | None,
                 index: VisualIndex | None = None) -> None:
        self._s = settings
        self._encoders = encoders
        self._images = images
        self._translator = translator
        self._index = index

    async def score_many(
        self, source: SourceProduct, listings: list[ProductListing], source_image: bytes | None = None
    ) -> list[MatchScore]:
        if not listings:
            return []
        titles, (source_vector, listing_vectors) = await asyncio.gather(
            self._title_scores(source, listings), self._image_vectors(source, listings, source_image)
        )
        if self._index is not None:
            self._index.add(listings, listing_vectors)

        scores = []
        for listing, title, vector in zip(listings, titles, listing_vectors, strict=True):
            image = None
            if source_vector is not None and vector is not None:
                image = calibrate(float(np.dot(source_vector, vector)), self._s.image_similarity_floor,
                                  self._s.image_similarity_ceiling)
            brand_model, conflict = brand_model_similarity(source, listing)
            scores.append(combine(
                self._s.match_weights,
                self._s.match_threshold,
                title=title,
                image=image,
                specification=spec_similarity(source.specifications, listing.specifications),
                brand_model=brand_model,
                model_conflict=conflict,
                conflict_cap=self._s.model_conflict_cap,
            ))
        return scores

    async def _title_scores(self, source: SourceProduct, listings: list[ProductListing]) -> list[float]:
        raw = [source.title, *(listing.title for listing in listings)]
        if self._translator is not None:
            raw = await asyncio.to_thread(self._translator.to_english, raw)
        vectors = await asyncio.to_thread(self._encoders.text, [clean_title(t) or t for t in raw])
        similarities = vectors[1:] @ vectors[0]
        return [calibrate(float(s), self._s.title_similarity_floor, self._s.title_similarity_ceiling)
                for s in similarities]

    async def _image_vectors(
        self, source: SourceProduct, listings: list[ProductListing], source_image: bytes | None
    ) -> tuple[np.ndarray | None, list[np.ndarray | None]]:
        if source_image is not None:
            source_vector, listing_vectors = await asyncio.gather(
                self._images.for_bytes(source_image), self._images.for_urls([item.image_url for item in listings])
            )
            return source_vector, listing_vectors
        vectors = await self._images.for_urls([source.image_url, *(item.image_url for item in listings)])
        return vectors[0], vectors[1:]
