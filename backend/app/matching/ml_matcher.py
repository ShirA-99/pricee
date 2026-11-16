"""Multi-modal matcher (Doc I objective 2): CLIP image similarity, MiniLM title similarity, specification and
brand/model agreement, combined with the 40/30/20/10 weights."""

import asyncio

import numpy as np

from app.config import Settings
from app.extraction.normalizer import clean_title
from app.extraction.translate import Translator
from app.matching.embeddings import Encoders
from app.matching.features import RawFeatures, score_features
from app.matching.images import ImageVectors
from app.matching.scorer import brand_model_similarity, rule_flags, spec_similarity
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
        return [score_features(f, self._s) for f in await self.features(source, listings, source_image)]

    async def features(
        self, source: SourceProduct, listings: list[ProductListing], source_image: bytes | None = None
    ) -> list[RawFeatures]:
        if not listings:
            return []
        (english, title_cosines), (source_vector, listing_vectors) = await asyncio.gather(
            self._title_cosines(source, listings), self._image_vectors(source, listings, source_image)
        )
        if self._index is not None:
            self._index.add(listings, listing_vectors)

        features = []
        for listing, title_cosine, title_english, vector in zip(listings, title_cosines, english, listing_vectors,
                                                                 strict=True):
            image_cosine = None
            if source_vector is not None and vector is not None:
                image_cosine = round(float(np.dot(source_vector, vector)), 4)
            brand_model, _ = brand_model_similarity(source, listing)
            # rules read the English title, so Taobao listings are judged on the same terms
            flags = rule_flags(f"{source.brand_model or ''} {source.title}",
                               f"{listing.brand_model or ''} {title_english}")
            features.append(RawFeatures(
                title_cosine=round(float(title_cosine), 4),
                image_cosine=image_cosine,
                specification=spec_similarity(source.specifications, listing.specifications),
                brand_model=brand_model,
                model_conflict=flags.model_conflict,
                title_english=title_english,
                model_agree=flags.model_agree,
                attribute_conflict=flags.attribute_conflict,
            ))
        return features

    async def _title_cosines(
        self, source: SourceProduct, listings: list[ProductListing]
    ) -> tuple[list[str], np.ndarray]:
        raw = [source.title, *(listing.title for listing in listings)]
        if self._translator is not None:
            raw = await asyncio.to_thread(self._translator.to_english, raw)
        vectors = await asyncio.to_thread(self._encoders.text, [clean_title(t) or t for t in raw])
        return raw[1:], vectors[1:] @ vectors[0]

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
