"""Combine component similarities into one match confidence (Doc I §2.2.1: 40/30/20/10)."""

from typing import Protocol

from app.config import MatchWeights
from app.extraction.normalizer import clean_title, tokens
from app.schemas import MatchScore, ProductListing, SourceProduct


class Matcher(Protocol):
    async def score_many(self, source: SourceProduct, listings: list[ProductListing]) -> list[MatchScore]: ...


def combine(
    weights: MatchWeights,
    threshold: float,
    *,
    title: float | None,
    image: float | None,
    specification: float | None,
    brand_model: float | None,
) -> MatchScore:
    """Weighted mean over the components that could be computed; missing ones are re-weighted away."""
    parts = [
        (image, weights.image),
        (title, weights.title),
        (specification, weights.specification),
        (brand_model, weights.brand_model),
    ]
    available = [(score, weight) for score, weight in parts if score is not None]
    total_weight = sum(weight for _, weight in available)
    confidence = sum(score * weight for score, weight in available) / total_weight if total_weight else 0.0
    confidence = round(confidence, 4)
    return MatchScore(
        title=title,
        image=image,
        specification=specification,
        brand_model=brand_model,
        confidence=confidence,
        low_confidence=confidence < threshold,
    )


def title_overlap(a: str, b: str) -> float:
    """Share of the shorter title's tokens that appear in the other title."""
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / min(len(ta), len(tb))


def spec_similarity(a: dict[str, str], b: dict[str, str]) -> float | None:
    """Fraction of shared specification keys whose normalised values agree; None when no keys are shared."""
    norm_a = {k.strip().lower(): clean_title(v) for k, v in a.items()}
    norm_b = {k.strip().lower(): clean_title(v) for k, v in b.items()}
    shared = norm_a.keys() & norm_b.keys()
    if not shared:
        return None
    return sum(norm_a[k] == norm_b[k] for k in shared) / len(shared)


def brand_model_similarity(source: SourceProduct, listing: ProductListing) -> float | None:
    """Share of the source brand/model tokens that appear in the listing's brand/model or title."""
    if not source.brand_model:
        return None
    wanted = tokens(source.brand_model)
    if not wanted:
        return None
    found = tokens(f"{listing.brand_model or ''} {listing.title}")
    return len(wanted & found) / len(wanted)


class BasicMatcher:
    """Lexical matcher used until the CLIP + sentence-transformer matcher is enabled."""

    def __init__(self, weights: MatchWeights, threshold: float) -> None:
        self._weights = weights
        self._threshold = threshold

    async def score_many(self, source: SourceProduct, listings: list[ProductListing]) -> list[MatchScore]:
        return [
            combine(
                self._weights,
                self._threshold,
                title=round(title_overlap(source.title, listing.title), 4),
                image=None,
                specification=spec_similarity(source.specifications, listing.specifications),
                brand_model=brand_model_similarity(source, listing),
            )
            for listing in listings
        ]
