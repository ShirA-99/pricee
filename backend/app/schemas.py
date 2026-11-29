"""Domain models, mirroring docs/diagrams/pricee_class.mmd.

Money is held as Decimal and serialised as a string in JSON so no precision is lost.
"""

from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


def utcnow() -> datetime:
    return datetime.now(UTC)


class Platform(StrEnum):
    SHOPEE = "shopee"
    LAZADA = "lazada"
    TAOBAO = "taobao"
    ALIEXPRESS = "aliexpress"
    TIKTOK = "tiktok"  # TikTok Shop Malaysia, through the shop.tiktok.com/my storefront


class Currency(StrEnum):
    MYR = "MYR"
    CNY = "CNY"
    USD = "USD"


class InputType(StrEnum):
    LINK = "link"
    IMAGE = "image"
    TEXT = "text"  # a product name typed by the shopper


class ShopVoucher(BaseModel):
    """A publicly visible shop voucher, in the listing's currency."""

    amount: Decimal
    min_spend: Decimal = Decimal("0")
    label: str | None = None


class Review(BaseModel):
    rating: int  # 1-5 stars
    text: str
    variant: str | None = None
    verified: bool = False


class ReviewSet(BaseModel):
    """A listing's rating, review count, star distribution (5 → 1, when the marketplace shows it) and recent
    reviews, as read from the marketplace for review insights."""

    platform: "Platform"
    product_id: str
    rating: float | None = None
    count: int = 0
    distribution: dict[int, int] = {}
    reviews: list[Review] = []
    # Why there are no review texts, when there are none: the marketplace doesn't show them ("not_offered", e.g.
    # Taobao) or they couldn't be read this time ("not_read": slow page, check, busy). Shown differently to shoppers.
    missing_texts: Literal["not_offered", "not_read"] | None = None
    fetched_at: datetime = Field(default_factory=utcnow)


class ProductListing(BaseModel):
    """Normalised listing returned by every PlatformAdapter.

    `price` is the price currently shown to buyers; `original_price` is the strike-through price, when
    the page shows one. `shipping_fee` is only set when the platform shows it; otherwise it is estimated.
    """

    platform: Platform
    product_id: str
    title: str
    product_url: str
    price: Decimal
    currency: Currency = Currency.MYR
    original_price: Decimal | None = None
    shop_vouchers: list[ShopVoucher] = []
    shipping_fee: Decimal | None = None
    image_url: str | None = None
    brand_model: str | None = None
    specifications: dict[str, str] = {}
    category: str | None = None
    seller: str | None = None
    # True when the listing has variants and the price shown is the lowest ("from") price.
    has_variants: bool = False
    # Trust and delivery, as shown on the marketplace's search card (None when it doesn't show them).
    rating: float | None = None  # stars out of 5
    rating_count: int | None = None
    sold_count: int | None = None
    official_store: str | None = None  # "Shopee Mall", "Preferred", "LazMall", "Tmall", "Choice"
    ships_from: str | None = None  # e.g. "Selangor", "China"
    ships_locally: bool | None = None  # ships from within Malaysia
    delivery_min_days: int | None = None
    delivery_max_days: int | None = None
    retrieved_at: datetime = Field(default_factory=utcnow)


class SourceProduct(BaseModel):
    """The product the shopper wants to compare, after extraction and normalisation."""

    input_type: InputType
    title: str
    platform: Platform | None = None
    product_id: str | None = None
    product_url: str | None = None
    image_url: str | None = None
    brand_model: str | None = None
    specifications: dict[str, str] = {}
    category: str | None = None
    search_terms: str = ""
    note: str | None = None  # how a photo was identified, shown to the shopper
    alternatives: list[str] = []  # other names for a photo ("Not right? Try: …")


class CurrencyRate(BaseModel):
    from_currency: Currency
    to_currency: Currency = Currency.MYR
    rate: Decimal
    retrieved_at: datetime
    is_stale: bool = False


class MatchScore(BaseModel):
    """Explainable similarity components; None means the component could not be computed."""

    title: float | None = None
    image: float | None = None
    specification: float | None = None
    brand_model: float | None = None
    confidence: float
    low_confidence: bool
    strong: bool = False  # confident enough to be recommended as the Best Deal (set when ranking)
    # Plain-language rule outcomes behind the score ("Same model code: A1638", "Different capacity: ...").
    reasons: list[str] = []
    price_warning: str | None = None  # far below the typical price of the other strong matches


class LandedCost(BaseModel):
    currency_in: Currency
    item_price_myr: Decimal
    discount_myr: Decimal
    voucher_myr: Decimal
    after_discount_myr: Decimal
    sst_rate: Decimal
    sst_myr: Decimal
    shipping_myr: Decimal
    shipping_estimated: bool
    total_myr: Decimal
    fx: CurrencyRate | None = None


class ReviewInsight(BaseModel):
    """Review insights for one result: what shoppers say, summarised (by Claude, the local model, or rules)."""

    source: str  # "claude" | "local" | "rules"
    rating: float | None = None
    count: int = 0
    distribution: dict[int, int] = {}
    summary: str
    pros: list[str] = []
    cons: list[str] = []
    sample_size: int = 0  # how many review texts the summary is based on


class Advice(BaseModel):
    """Buying advice for a comparison: which listing to buy and why, with the trade-offs."""

    source: str  # "claude" | "local" | "rules"
    headline: str
    points: list[str] = []
    pick_rank: int | None = None


class RankedResult(BaseModel):
    rank: int
    is_best_deal: bool = False
    is_source: bool = False
    listing: ProductListing
    match: MatchScore
    landed_cost: LandedCost
    review_insight: ReviewInsight | None = None


class PlatformState(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    TIMEOUT = "timeout"
    UNSUPPORTED = "unsupported"


class PlatformStatus(BaseModel):
    state: PlatformState = PlatformState.PENDING
    result_count: int = 0
    message: str | None = None
    # Set when live retrieval wasn't possible and saved results from this time were used instead.
    saved_at: datetime | None = None
    # True when the marketplace is waiting for a person to complete a verification check.
    needs_check: bool = False


class JobState(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class ComparisonJob(BaseModel):
    """Polled by the client; results fill in as each platform finishes."""

    id: str
    input_type: InputType
    state: JobState = JobState.PENDING
    source: SourceProduct | None = None
    platforms: dict[Platform, PlatformStatus] = {}
    results: list[RankedResult] = []
    warnings: list[str] = []
    error: str | None = None
    language: str = "en"  # en | ms | zh, for advice and review insights
    # Review insights and advice are added after the ranking: none → pending → done (or skipped)
    enrichment: str = "none"
    advice: Advice | None = None
    created_at: datetime = Field(default_factory=utcnow)
    completed_at: datetime | None = None
