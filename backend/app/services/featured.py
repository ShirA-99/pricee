"""Products for the home page's 'Popular to compare' grid, drawn from listings Pricee has already seen."""

import random
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel

from app.schemas import Currency, Platform, ProductListing


class FeaturedProduct(BaseModel):
    platform: Platform
    product_id: str
    title: str
    image_url: str
    product_url: str
    category: str | None = None
    brand_model: str | None = None
    price: Decimal | None = None
    currency: Currency | None = None
    # Set for the well-known products (services/popular.py): the card runs this name search, and price is the
    # lowest true total its last comparison found.
    query: str | None = None


def pick_featured(items: list[dict[str, Any]], category: str | None, limit: int, seed: str | None = None
                  ) -> list[FeaturedProduct]:
    """Listings with an image (and in the category, if given), mixing platforms; the mix changes once a day."""
    usable = [m for m in items
              if m.get("image_url") and m.get("title") and m.get("platform") in Platform._value2member_map_
              and (not category or m.get("category") == category)]
    rng = random.Random(seed or datetime.now(UTC).strftime("%Y-%m-%d"))
    by_platform: dict[str, list[dict[str, Any]]] = {}
    for item in usable:
        by_platform.setdefault(item["platform"], []).append(item)
    for group in by_platform.values():
        rng.shuffle(group)
    picked: list[dict[str, Any]] = []
    while len(picked) < limit and any(by_platform.values()):  # round-robin across platforms
        for group in by_platform.values():
            if group and len(picked) < limit:
                picked.append(group.pop())
    return [FeaturedProduct.model_validate({k: m.get(k) for k in FeaturedProduct.model_fields}) for m in picked]


def listing_from_meta(meta: dict[str, Any]) -> ProductListing:
    """A known listing as a comparison source; without a recorded price it's searched for but not ranked."""
    return ProductListing(
        platform=meta["platform"],
        product_id=meta["product_id"],
        title=meta["title"],
        product_url=meta["product_url"],
        price=Decimal(str(meta.get("price") or 0)),
        currency=meta.get("currency") or Currency.MYR,
        image_url=meta.get("image_url"),
        brand_model=meta.get("brand_model"),
        category=meta.get("category"),
    )
