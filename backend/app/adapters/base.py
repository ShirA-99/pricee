"""PlatformAdapter contract (NFR Maintainability): each marketplace hides its retrieval route behind it."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar

from app.extraction.url_parser import ParsedSourceUrl
from app.schemas import Platform, ProductListing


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
        """Fetch the full listing behind a source link. Only Shopee and Lazada accept source links."""
        raise NotImplementedError(f"{self.platform} links are not supported as a source.")

    async def is_available(self) -> bool:
        return True
