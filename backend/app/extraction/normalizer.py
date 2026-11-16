"""Clean marketplace titles and build search queries (FR: remove promotional noise, normalise units)."""

import re
from decimal import Decimal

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
_THOUSANDS = re.compile(r"(\d),(\d{3})(?!\d)")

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
    text = _THOUSANDS.sub(r"\1\2", title.lower())  # "10,000mAh" → "10000mAh"
    text = _BRACKETED.sub(" ", text)
    text = _PROMO.sub(" ", text)  # before punctuation removal, so "100% original" still matches
    text = _NON_WORD.sub(" ", text)
    text = _YEAR.sub(" ", text)
    text = normalise_units(text)
    return _SPACES.sub(" ", text).strip()


def tokens(text: str) -> set[str]:
    return {t for t in clean_title(text).split() if len(t) > 1 or t.isdigit()}


_MONEY = re.compile(r"(\d[\d,]*(?:\.\d+)?)")
CENT = Decimal("0.01")

# Keywords mapping titles/category names onto the four in-scope categories (used for shipping weight).
CATEGORY_KEYWORDS = {
    "electronics": ["power bank", "powerbank", "charger", "cable", "earbuds", "earphone", "headphone", "speaker",
                    "phone", "mobile", "tablet", "laptop", "usb", "bluetooth", "electronic", "camera", "watch",
                    "mouse", "keyboard", "adapter", "airpods",
                    "充电宝", "充电器", "数据线", "耳机", "音箱", "手机", "平板", "键盘", "鼠标"],
    "beauty": ["serum", "cream", "lotion", "lipstick", "makeup", "skincare", "shampoo", "cleanser", "perfume",
               "sunscreen", "toner", "beauty", "personal care", "moisturi",
               "精华", "面霜", "乳液", "口红", "洗面", "防晒", "化妆", "爽肤水", "洗发"],
    "fashion": ["shirt", "t-shirt", "dress", "pants", "jeans", "shoe", "sneaker", "sandal", "jacket", "hoodie",
                "bag", "wallet", "fashion", "clothing", "skirt", "cap", "sock",
                "衬衫", "t恤", "连衣裙", "裤", "鞋", "外套", "卫衣", "包", "钱包", "裙", "袜"],
    "household": ["kitchen", "organizer", "organiser", "storage", "rack", "cleaning", "mop", "towel", "bottle",
                  "container", "home", "household", "pan", "pot", "bedding", "pillow", "furniture",
                  "厨房", "收纳", "置物架", "清洁", "拖把", "毛巾", "水杯", "锅", "枕头", "家居"],
}


def parse_money(text: str | float | int | None) -> Decimal | None:
    """First amount in text like 'RM1,299.00' or 'MYR 268.48'; None when there is none."""
    if text is None:
        return None
    if isinstance(text, int | float):
        return Decimal(str(text)).quantize(CENT)
    match = _MONEY.search(text)
    return Decimal(match.group(1).replace(",", "")).quantize(CENT) if match else None


def infer_category(*texts: str | None) -> str | None:
    haystack = " ".join(t.lower() for t in texts if t)
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(k in haystack for k in keywords):
            return category
    return None


def build_search_terms(title: str, brand_model: str | None = None, max_words: int = 6) -> str:
    """Short keyword query for marketplace search boxes: brand/model first, then the leading title words.

    Kept short because marketplace search returns nothing for over-specific queries, and "/" (as in
    "10000mah/20000mah") is split so it can't end up in a URL path.
    """
    words: list[str] = []
    for word in clean_title(f"{brand_model or ''} {title}").replace("/", " ").split():
        if word not in words:
            words.append(word)
    return " ".join(words[:max_words])
