"""PlatformAdapter contract (NFR Maintainability): each marketplace hides its retrieval route behind it."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import ClassVar, Literal

from app.extraction.url_parser import ParsedSourceUrl
from app.schemas import Platform, ProductListing, ReviewSet

ErrorKind = Literal["check", "busy", "error"]

# Parts of the URL or page of a verification check / login wall (Alibaba's punish & tmd pages for Lazada,
# Taobao and AliExpress; Shopee's verify and login pages).
CHECK_MARKERS = ("punish", "_____tmd_____", "x5secdata", "captcha", "/verify/", "login.taobao", "login.lazada",
                 "login.aliexpress", "/buyer/login", "baxia")


def looks_like_check(url: str, content: str = "") -> bool:
    return any(marker in url or marker in content for marker in CHECK_MARKERS)


class AdapterError(RuntimeError):
    """A failure with a shopper-facing explanation.

    `kind` tells callers how to react:
    - "check": the marketplace wants a human (verification check or login) in Pricee's Chrome; stop
      sending it requests until that is done (the governor cools the marketplace down);
    - "busy": Pricee's own politeness limits held the request back (queue wait or hourly budget);
    - "error": anything else (page didn't load, unexpected data).
    """

    def __init__(self, message: str, kind: ErrorKind = "error") -> None:
        super().__init__(message)
        self.kind: ErrorKind = kind


class StaleResults(Exception):
    """Live retrieval failed, but saved results exist: the caller should use them and say how old they are."""

    def __init__(self, listings: list[ProductListing], reason: str, saved_at: datetime) -> None:
        super().__init__(reason)
        self.listings = listings
        self.reason = reason
        self.saved_at = saved_at


@dataclass(frozen=True)
class SearchQuery:
    text: str
    limit: int = 10
    refresh: bool = False  # bypass the listing cache


class PlatformAdapter(ABC):
    platform: ClassVar[Platform]

    @abstractmethod
    async def search(self, query: SearchQuery) -> list[ProductListing]:
        """Return candidate listings for the query; an empty list means no results."""

    async def get_product(self, source: ParsedSourceUrl, refresh: bool = False) -> ProductListing:
        """Fetch the full listing behind a source link (Shopee, Lazada and TikTok Shop accept source links)."""
        raise NotImplementedError(f"{self.platform} links are not supported as a source.")

    def reads_reviews(self) -> bool:
        return type(self).get_reviews is not PlatformAdapter.get_reviews

    async def get_reviews(self, listing: ProductListing) -> "ReviewSet":
        """A listing's rating breakdown and recent reviews (review insights). Optional per marketplace."""
        raise NotImplementedError(f"{self.platform} reviews are not supported.")

    async def is_available(self) -> bool:
        return True
