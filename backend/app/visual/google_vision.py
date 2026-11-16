"""Google Lens-style photo identification through Google Cloud Vision "Web Detection" (official API).

Web Detection returns pages that show the same image, a best-guess label and web entities. Titles of shop pages
usually name the exact product ("Anker Zolo Power Bank 10000mAh A1688 | Shopee Malaysia"), so they are preferred;
otherwise the best-guess label is combined with the top entity. Any failure returns None so photo search falls back
to the FAISS index and CLIP zero-shot.
"""

import base64
import html
import logging
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

import httpx

log = logging.getLogger(__name__)

ENDPOINT = "https://vision.googleapis.com/v1/images:annotate"
SHOP_DOMAINS = ("shopee.", "lazada.", "aliexpress.", "taobao.", "tmall.", "amazon.", "ebay.", "temu.", "walmart.",
                "bestbuy.", "jd.com", "zalora.", "carousell.")
# Separators sites put between the product name and their own name.
_SPLIT = re.compile(r"\s+[|\-–—:]\s+")
_SITE_WORDS = re.compile(r"(?i)\b(shopee|lazada|aliexpress|taobao|tmall|amazon|ebay|temu|walmart|best buy|malaysia|"
                         r"official store|online|shop now|buy|price|free shipping|deals?)\b")
_TAGS = re.compile(r"<[^>]+>")


@dataclass
class Identification:
    name: str
    alternatives: list[str] = field(default_factory=list)
    brand: str | None = None
    source: str = "label"  # "shop page", "page" or "label": how the name was found


def _clean_page_title(title: str) -> str:
    """'<b>Anker</b> Zolo 10000mAh | Shopee Malaysia' → 'Anker Zolo 10000mAh' (the longest non-site segment)."""
    text = html.unescape(_TAGS.sub("", title)).strip()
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

    shop_titles, other_titles = [], []
    for page in web.get("pagesWithMatchingImages") or []:
        if not page.get("pageTitle"):
            continue
        title = _clean_page_title(page["pageTitle"])
        if len(title) >= 8:
            (shop_titles if _is_shop(page.get("url", "")) else other_titles).append(title)

    labels = [b["label"] for b in web.get("bestGuessLabels") or [] if b.get("label")]
    entities = [e["description"] for e in sorted(web.get("webEntities") or [], key=lambda e: -e.get("score", 0))
                if e.get("description") and e.get("score", 0) >= 0.3]

    guess = labels[0].strip() if labels else ""
    guess = guess.title() if guess.islower() else guess  # labels come lower-case: "anker zolo power bank"
    if guess and entities and entities[0].lower() not in guess.lower():
        guess = f"{entities[0]} {guess}"

    candidates = [(t, "shop page") for t in shop_titles] + [(t, "page") for t in other_titles]
    if guess:
        candidates.append((guess, "label"))
    candidates += [(e, "label") for e in entities[:3]]

    unique: list[tuple[str, str]] = []
    for text, source in candidates:
        if text and all(text.lower() != seen.lower() for seen, _ in unique):
            unique.append((text, source))
    if not unique:
        return None

    name, source = unique[0]
    known = {b.lower(): b for b in brands or []}
    brand = next((known[e.lower()] for e in entities if e.lower() in known), None)
    if brand is None:
        brand = next((b for key, b in known.items() if re.search(rf"\b{re.escape(key)}\b", name.lower())), None)
    return Identification(name=name, alternatives=[t for t, _ in unique[1:4]], brand=brand, source=source)


class GoogleVisionIdentifier:
    def __init__(self, api_key: str, timeout_seconds: float = 6.0, brands: list[str] | None = None,
                 client: httpx.AsyncClient | None = None) -> None:
        self._key = api_key
        self._timeout = timeout_seconds
        self._brands = brands or []
        self._client = client

    async def identify(self, image: bytes) -> Identification | None:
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
