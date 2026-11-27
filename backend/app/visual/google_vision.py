"""Google Lens-style photo identification through Google Cloud Vision "Web Detection" (official API).

Web Detection returns pages that show the same image, a best-guess label and web entities. Titles of shop pages
usually name the exact product ("Anker Zolo Power Bank 10000mAh A1688 | Shopee Malaysia"), so they are preferred;
otherwise the best-guess label is combined with the top entity. Any failure returns None so photo search falls back
to the FAISS index and CLIP zero-shot.
"""

import base64
import html
import json
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

log = logging.getLogger(__name__)

ENDPOINT = "https://vision.googleapis.com/v1/images:annotate"
SHOP_DOMAINS = ("shopee.", "lazada.", "aliexpress.", "tiktok.", "taobao.", "tmall.", "amazon.", "ebay.", "temu.",
                "walmart.", "bestbuy.", "jd.com", "zalora.", "carousell.")
# Separators sites put between the product name and their own name.
_SPLIT = re.compile(r"\s+[|\-–—:]\s+")
_SITE_WORDS = re.compile(r"(?i)\b(shopee|lazada|aliexpress|tiktok shop|tiktok|taobao|tmall|amazon|ebay|temu|walmart|"
                         r"best buy|malaysia|official store|online|shop now|buy|price|free shipping|deals?)\b")
_TAGS = re.compile(r"<[^>]+>")


@dataclass
class Identification:
    name: str
    alternatives: list[str] = field(default_factory=list)
    brand: str | None = None
    source: str = "label"  # "shop page", "page" or "label": how the name was found


_VIDEO_SITES = ("youtube.", "youtu.be", "tiktok.", "facebook.", "instagram.", "pinterest.", "reddit.", "vimeo.")
_LISTING_URL = re.compile(r"(?i)/(list|search|catalog|collections?|category|categories|tag)/|/w/wholesale"
                          r"|[?&](q|keyword|k|search|query)=|/s\?")
_LISTING_TITLE = re.compile(r"(?i)^(shop|buy)\b|\bfor sale\b|best price|\bonline with\b|price list|\bdeals? (in|on)\b")
_TITLE_NOISE = [re.compile(p, re.IGNORECASE) for p in (
    r"^\s*(shop|buy)\s+", r"\s+for sale\b.*$", r"\s+online with best price.*$", r"\s+(in|at) best price.*$")]
_ELLIPSIS = re.compile(r"\s*(\.\.\.|…)\s*$")


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower().replace(",", "")))


def _jaccard(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    return len(ta & tb) / len(ta | tb) if ta and tb else 0.0


def _support(title: str, titles: list[str]) -> int:
    """How many product pages (this one included) carry roughly the same title."""
    return sum(_jaccard(title, other) >= 0.6 for other in titles)


def page_kind(url: str, title: str) -> str:
    """'product', 'listing' (search and category pages), 'video' or 'other'."""
    host = (urlparse(url).hostname or "").lower()
    if any(site in host for site in _VIDEO_SITES):
        return "video"
    if _LISTING_URL.search(url) or _LISTING_TITLE.search(title):
        return "listing"
    # a shop page that isn't a listing is almost always a single product's page
    return "product" if _is_shop(url) else "other"


def _clean_page_title(title: str) -> str:
    """'<b>Anker</b> Zolo 10000mAh | Shopee Malaysia' → 'Anker Zolo 10000mAh' (the longest non-site segment);
    'Buy anker power bank Online With Best Price, Nov 2026' → 'anker power bank'; a trailing '...' is dropped."""
    text = _ELLIPSIS.sub("", html.unescape(_TAGS.sub("", title)).strip())
    for noise in _TITLE_NOISE:
        text = noise.sub("", text)
    segments = [s.strip() for s in _SPLIT.split(text) if s.strip()]
    product = [s for s in segments if len(_SITE_WORDS.sub("", s).strip()) >= 0.6 * len(s)] or segments
    best = max(product, key=len) if product else text
    return re.sub(r"\s{2,}", " ", best)[:90].strip(" .,-")


def _is_shop(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(domain in host for domain in SHOP_DOMAINS)


def parse_web_detection(payload: dict[str, Any], brands: list[str] | None = None) -> Identification | None:
    """Pick a product name (and up to 3 alternatives) from an images:annotate WEB_DETECTION response."""
    responses = payload.get("responses") or []
    if not responses or "error" in responses[0]:
        return None
    web = responses[0].get("webDetection") or {}

    pages: dict[str, list[str]] = {"product": [], "other": [], "listing": []}
    for page in web.get("pagesWithMatchingImages") or []:
        if not page.get("pageTitle"):
            continue
        kind = page_kind(page.get("url", ""), page["pageTitle"])
        if kind == "video":  # reviews and unboxings rarely name the exact product
            continue
        title = _clean_page_title(page["pageTitle"])
        if len(title) >= 8:
            pages[kind].append(title)

    labels = [b["label"] for b in web.get("bestGuessLabels") or [] if b.get("label")]
    entities = [e["description"] for e in sorted(web.get("webEntities") or [], key=lambda e: -e.get("score", 0))
                if e.get("description") and e.get("score", 0) >= 0.3]

    guess = labels[0].strip() if labels else ""
    guess = guess.title() if guess.islower() else guess  # labels come lower-case: "anker zolo power bank"
    if guess and entities and entities[0].lower() not in guess.lower():
        guess = f"{entities[0]} {guess}"
    # Multi-word entities that start with the top entity (usually the brand): "Anker Laptop Power Bank".
    lead = entities[0].lower() if entities else ""
    specific = [e for e in entities[1:] if len(e.split()) >= 2 and lead and e.lower().startswith(lead)]

    # A product page's title wins when other pages agree with it (consensus) or it contains all of Google's
    # best guess; otherwise a specific best guess ("anker powerbank mini") is safer than one stray page.
    # Listing/search pages ("Shop anker powerbank for Sale") come last.
    products = sorted(pages["product"], key=lambda t: -_support(t, pages["product"]))  # stable: Google's order
    label = labels[0].lower().strip() if labels else ""
    # Specific: several words, not just one of Google's entities ("Power Bank"), and naming a brand (a known
    # brand or a one-word entity such as "Anker").
    brand_words = {b.lower() for b in brands or []} | {e.lower() for e in entities if len(e.split()) == 1}
    label_specific = (len(label.split()) >= 2 and all(label != e.lower() for e in entities)
                      and any(re.search(rf"\b{re.escape(b)}\b", label) for b in brand_words))
    trusted = bool(products) and (_support(products[0], products) >= 2 or not label_specific
                                  or _tokens(label) <= _tokens(products[0]))
    candidates = [(t, "shop page") for t in products[:1]] if trusted else []
    if guess and label_specific:
        candidates.append((guess, "label"))
    candidates += [(t, "shop page") for t in products[(1 if trusted else 0):]]
    candidates += [(e, "label") for e in specific]
    candidates += [(t, "page") for t in pages["other"]] + [(t, "page") for t in pages["listing"]]
    if guess and not label_specific:  # a generic guess ("Power bank") is the last resort
        candidates.append((guess, "label"))
    candidates += [(e, "label") for e in entities[:3]]

    unique: list[tuple[str, str]] = []
    for text, source in candidates:  # drop repeats and near-repeats (same words in another order)
        if text and all(_jaccard(text, seen) < 0.8 for seen, _ in unique):
            unique.append((text, source))
    if not unique:
        return None

    name, source = unique[0]
    known = {b.lower(): b for b in brands or []}
    brand = next((known[e.lower()] for e in entities if e.lower() in known), None)
    if brand is None:
        brand = next((b for key, b in known.items() if re.search(rf"\b{re.escape(key)}\b", name.lower())), None)
    return Identification(name=name, alternatives=[t for t, _ in unique[1:4]], brand=brand, source=source)


class MonthlyQuota:
    """Counts Google calls per calendar month in a small JSON file, so the free tier isn't exceeded by accident."""

    def __init__(self, path: Path, limit: int, today: Callable[[], date] = date.today) -> None:
        self._path = path
        self.limit = limit
        self._today = today

    def _month(self) -> str:
        return self._today().strftime("%Y-%m")

    def _read(self) -> dict[str, int]:
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def used(self) -> int:
        return self._read().get(self._month(), 0)

    def take(self) -> bool:
        """Count one call if the month's limit allows it."""
        counts = self._read()
        month = self._month()
        if counts.get(month, 0) >= self.limit:
            return False
        counts = {month: counts.get(month, 0) + 1}  # only the current month is kept
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._path.write_text(json.dumps(counts), encoding="utf-8")
        except OSError:
            log.warning("Couldn't record Google Vision usage")
        return True


class GoogleVisionIdentifier:
    def __init__(self, api_key: str, timeout_seconds: float = 6.0, brands: list[str] | None = None,
                 client: httpx.AsyncClient | None = None, quota: MonthlyQuota | None = None) -> None:
        self._key = api_key
        self._timeout = timeout_seconds
        self._brands = brands or []
        self._client = client
        self.quota = quota

    async def identify(self, image: bytes) -> Identification | None:
        if self.quota is not None and not self.quota.take():
            log.info("Google Vision monthly limit (%d) reached; using local identification", self.quota.limit)
            return None
        body = {"requests": [{
            "image": {"content": base64.b64encode(image).decode("ascii")},
            "features": [{"type": "WEB_DETECTION", "maxResults": 10}],
        }]}
        client = self._client or httpx.AsyncClient(timeout=self._timeout)
        try:
            response = await client.post(ENDPOINT, params={"key": self._key}, json=body)
            response.raise_for_status()
            return parse_web_detection(response.json(), self._brands)
        except (httpx.HTTPError, ValueError) as exc:
            # The key/quota/network failed: photo search falls back to the local index and CLIP.
            log.warning("Google Vision identification failed: %s", exc.__class__.__name__)
            return None
        finally:
            if self._client is None:
                await client.aclose()
