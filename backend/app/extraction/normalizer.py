"""Clean marketplace titles and build search queries (FR: remove promotional noise, normalise units)."""

import re

# Phrases sellers add to titles that say nothing about the product itself.
PROMO_PHRASES = [
    "ready stock", "readystock", "local seller", "fast shipping", "fast delivery", "free shipping",
    "free gift", "100% original", "original", "authentic", "genuine", "hot sale", "hot item", "best seller",
    "new arrival", "limited time", "flash sale", "promo", "promotion", "cod", "murah", "borong",
    "malaysia warranty", "official store", "clearance", "sale", "offer", "cheapest", "stock ready",
]

_BRACKETED = re.compile(r"[\[【(（{].*?[\]】)）}]")
_NON_WORD = re.compile(r"[^\w\s.+/-]", re.UNICODE)
_SPACES = re.compile(r"\s+")
_PROMO = re.compile(
    r"(?<!\w)(" + "|".join(re.escape(p) for p in sorted(PROMO_PHRASES, key=len, reverse=True)) + r")(?!\w)"
)
_YEAR = re.compile(r"\b20[2-3]\d\b")

_UNITS = [
    (re.compile(r"(\d+(?:\.\d+)?)\s*(?:mah)\b"), r"\1mah"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*(?:gb|gigabyte)\b"), r"\1gb"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*(?:tb|terabyte)\b"), r"\1tb"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*(?:ml|millilitre|milliliter)\b"), r"\1ml"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*(?:l|litre|liter)\b"), r"\1l"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*(?:w|watt|watts)\b"), r"\1w"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*(?:cm|centimetre|centimeter)\b"), r"\1cm"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*(?:mm)\b"), r"\1mm"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*(?:kg|kilogram)\b"), r"\1kg"),
    (re.compile(r"(\d+(?:\.\d+)?)\s*(?:g|gram|grams)\b"), r"\1g"),
]


def normalise_units(text: str) -> str:
    for pattern, replacement in _UNITS:
        text = pattern.sub(replacement, text)
    return text


def clean_title(title: str) -> str:
    """Lower-case title with bracketed tags, promo phrases, emoji and model-year noise removed."""
    text = title.lower()
    text = _BRACKETED.sub(" ", text)
    text = _PROMO.sub(" ", text)  # before punctuation removal, so "100% original" still matches
    text = _NON_WORD.sub(" ", text)
    text = _YEAR.sub(" ", text)
    text = normalise_units(text)
    return _SPACES.sub(" ", text).strip()


def tokens(text: str) -> set[str]:
    return {t for t in clean_title(text).split() if len(t) > 1 or t.isdigit()}


def build_search_terms(title: str, brand_model: str | None = None, max_words: int = 8) -> str:
    """Short keyword query for marketplace search boxes: brand/model first, then the leading title words."""
    words: list[str] = []
    for word in clean_title(f"{brand_model or ''} {title}").split():
        if word not in words:
            words.append(word)
    return " ".join(words[:max_words])
