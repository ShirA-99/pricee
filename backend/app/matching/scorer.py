"""Combine component similarities into one match confidence (Doc I §2.2.1: 40/30/20/10)."""

import re
from typing import Protocol

from app.config import MatchWeights
from app.extraction.normalizer import clean_title, tokens
from app.schemas import MatchScore, ProductListing, SourceProduct


class Matcher(Protocol):
    async def score_many(
        self, source: SourceProduct, listings: list[ProductListing], source_image: bytes | None = None
    ) -> list[MatchScore]: ...


def combine(
    weights: MatchWeights,
    threshold: float,
    *,
    title: float | None,
    image: float | None,
    specification: float | None,
    brand_model: float | None,
    model_conflict: bool = False,
    conflict_cap: float | None = None,
) -> MatchScore:
    """Weighted mean over the components that could be computed; missing ones are re-weighted away.

    When both products carry model codes and none agree (e.g. A1688 vs A1685), they are different products
    however similar they look, so the confidence is capped at `conflict_cap`.
    """
    parts = [
        (image, weights.image),
        (title, weights.title),
        (specification, weights.specification),
        (brand_model, weights.brand_model),
    ]
    available = [(score, weight) for score, weight in parts if score is not None]
    total_weight = sum(weight for _, weight in available)
    confidence = sum(score * weight for score, weight in available) / total_weight if total_weight else 0.0
    if model_conflict and conflict_cap is not None:
        confidence = min(confidence, conflict_cap)
    confidence = round(confidence, 4)
    return MatchScore(
        title=title,
        image=image,
        specification=specification,
        brand_model=brand_model,
        confidence=confidence,
        low_confidence=confidence < threshold,
    )


def calibrate(similarity: float, floor: float, ceiling: float) -> float:
    """Map a raw cosine similarity onto 0–1: at or below `floor` is unrelated, at or above `ceiling` identical."""
    return round(min(1.0, max(0.0, (similarity - floor) / (ceiling - floor))), 4)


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


# Letters then 3–5 digits and an optional short suffix, e.g. A1688, WH-1000XM5, RTX4090; units like
# 10000mah or 30w start with digits so they never match.
_MODEL_CODE = re.compile(r"(?<![a-z0-9])[a-z]{1,3}-?\d{3,5}[a-z0-9]{0,3}(?![a-z0-9])")


def model_codes(text: str) -> set[str]:
    return {code.replace("-", "") for code in _MODEL_CODE.findall(text.lower())}


def brand_model_similarity(source: SourceProduct, listing: ProductListing) -> tuple[float | None, bool]:
    """(score, conflict): brand-word overlap and model-code agreement; conflict when model codes disagree."""
    scores: list[float] = []
    if source.brand_model and (wanted := tokens(source.brand_model)):
        found = tokens(f"{listing.brand_model or ''} {listing.title}")
        scores.append(len(wanted & found) / len(wanted))
    source_codes = model_codes(f"{source.brand_model or ''} {source.title}")
    listing_codes = model_codes(f"{listing.brand_model or ''} {listing.title}")
    conflict = False
    if source_codes and listing_codes:
        agree = bool(source_codes & listing_codes)
        scores.append(1.0 if agree else 0.0)
        conflict = not agree
    return (round(sum(scores) / len(scores), 4) if scores else None), conflict


class BasicMatcher:
    """Lexical matcher: used when the ML models aren't installed, and in tests."""

    def __init__(self, weights: MatchWeights, threshold: float, conflict_cap: float | None = None) -> None:
        self._weights = weights
        self._threshold = threshold
        self._conflict_cap = conflict_cap

    async def score_many(
        self, source: SourceProduct, listings: list[ProductListing], source_image: bytes | None = None
    ) -> list[MatchScore]:
        scores = []
        for listing in listings:
            brand_model, conflict = brand_model_similarity(source, listing)
            scores.append(combine(
                self._weights,
                self._threshold,
                title=round(title_overlap(source.title, listing.title), 4),
                image=None,
                specification=spec_similarity(source.specifications, listing.specifications),
                brand_model=brand_model,
                model_conflict=conflict,
                conflict_cap=self._conflict_cap,
            ))
        return scores
