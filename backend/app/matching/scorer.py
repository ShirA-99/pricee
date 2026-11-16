"""Combine component similarities into one match confidence (Doc I §2.2.1: 40/30/20/10)."""

import re
from dataclasses import dataclass
from typing import Protocol

from app.config import MatchWeights, Settings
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
    model_agree: bool = False,
    agree_floor: float | None = None,
    attribute_conflict: bool = False,
    attribute_cap: float | None = None,
) -> MatchScore:
    """Weighted mean over the components that could be computed; missing ones are re-weighted away.

    Rules applied afterwards (bounds set by rule_settings, relative to the threshold):
    - same model code on both sides (M330 = M330): confidence raised to at least `agree_floor`;
    - model codes on both sides but none agree (A1688 vs A1685): capped at `conflict_cap`;
    - same kind of size/capacity on both sides but no value in common (7.0L vs 5.0L): capped at `attribute_cap`.
    Caps win over the floor.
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
    if model_agree and agree_floor is not None:
        confidence = max(confidence, agree_floor)
    if model_conflict and conflict_cap is not None:
        confidence = min(confidence, conflict_cap)
    if attribute_conflict and attribute_cap is not None:
        confidence = min(confidence, attribute_cap)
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


# Sizes and capacities a shopper treats as different products: 7.0L vs 5.0L, 10000mAh vs 20000mAh.
_QUANTITY = re.compile(r"(\d+(?:\.\d+)?)\s?(mah|w|ml|l|g|kg|gb|tb)(?![a-z])")
_UNITS = {"mah": ("capacity", 1), "w": ("power", 1), "ml": ("volume", 1), "l": ("volume", 1000),
          "g": ("mass", 1), "kg": ("mass", 1000), "gb": ("storage", 1), "tb": ("storage", 1024)}


def quantities(text: str) -> dict[str, set[float]]:
    """Stated sizes by kind, normalised to one unit per kind (litres → ml, kg → g, TB → GB)."""
    found: dict[str, set[float]] = {}
    for value, unit in _QUANTITY.findall(clean_title(text)):
        kind, factor = _UNITS[unit]
        found.setdefault(kind, set()).add(round(float(value) * factor, 2))
    return found


@dataclass(frozen=True)
class RuleFlags:
    model_conflict: bool = False
    model_agree: bool = False
    attribute_conflict: bool = False


def rule_flags(source_text: str, listing_text: str) -> RuleFlags:
    """Model-code agreement/conflict and size conflict between two product descriptions (brand + title)."""
    source_codes, listing_codes = model_codes(source_text), model_codes(listing_text)
    both_coded = bool(source_codes and listing_codes)
    shared = bool(source_codes & listing_codes)
    source_sizes, listing_sizes = quantities(source_text), quantities(listing_text)
    attribute_conflict = any(not (source_sizes[kind] & listing_sizes[kind])
                             for kind in source_sizes.keys() & listing_sizes.keys())
    return RuleFlags(model_conflict=both_coded and not shared, model_agree=shared,
                     attribute_conflict=attribute_conflict)


_UNIT_LABEL = {"capacity": "mAh", "power": "W", "volume": "ml", "mass": "g", "storage": "GB"}


def _sizes(kind: str, values: set[float]) -> str:
    unit = _UNIT_LABEL.get(kind, "")
    return " / ".join(f"{v:g} {unit}".strip() for v in sorted(values))


def match_reasons(source_text: str, listing_text: str) -> list[str]:
    """The rule outcomes for 'Why this match', in plain language (same inputs as rule_flags)."""
    reasons: list[str] = []
    source_codes, listing_codes = model_codes(source_text), model_codes(listing_text)
    shared = source_codes & listing_codes
    if shared:
        reasons.append(f"Same model code: {', '.join(sorted(c.upper() for c in shared))}")
    elif source_codes and listing_codes:
        reasons.append(f"Different model codes: {', '.join(sorted(c.upper() for c in source_codes))} vs "
                       f"{', '.join(sorted(c.upper() for c in listing_codes))}")
    source_sizes, listing_sizes = quantities(source_text), quantities(listing_text)
    for kind in sorted(source_sizes.keys() & listing_sizes.keys()):
        if source_sizes[kind] & listing_sizes[kind]:
            reasons.append(f"Same {kind}: {_sizes(kind, source_sizes[kind] & listing_sizes[kind])}")
        else:
            reasons.append(f"Different {kind}: {_sizes(kind, source_sizes[kind])} vs "
                           f"{_sizes(kind, listing_sizes[kind])}")
    return reasons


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


def rule_settings(settings: Settings) -> dict:
    """Conflicts end just below the threshold (low match); an agreeing model code is at least a strong match."""
    below = round(settings.match_threshold - settings.rule_margin, 4)
    above = round(max(settings.match_threshold + settings.rule_margin, settings.strong_match_threshold), 4)
    return {
        "conflict_cap": below if settings.rule_model_conflict else None,
        "agree_floor": above if settings.rule_model_agree else None,
        "attribute_cap": below if settings.rule_size_conflict else None,
    }


class BasicMatcher:
    """Lexical matcher: used when the ML models aren't installed, and in tests."""

    def __init__(self, settings: Settings) -> None:
        self._s = settings

    async def score_many(
        self, source: SourceProduct, listings: list[ProductListing], source_image: bytes | None = None
    ) -> list[MatchScore]:
        scores = []
        for listing in listings:
            brand_model, _ = brand_model_similarity(source, listing)
            flags = rule_flags(f"{source.brand_model or ''} {source.title}",
                               f"{listing.brand_model or ''} {listing.title}")
            scores.append(combine(
                self._s.match_weights,
                self._s.match_threshold,
                title=round(title_overlap(source.title, listing.title), 4),
                image=None,
                specification=spec_similarity(source.specifications, listing.specifications),
                brand_model=brand_model,
                model_conflict=flags.model_conflict,
                model_agree=flags.model_agree,
                attribute_conflict=flags.attribute_conflict,
                **rule_settings(self._s),
            ))
        return scores
