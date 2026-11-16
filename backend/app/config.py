from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


class MatchWeights(BaseModel):
    image: float = 0.40
    title: float = 0.30
    specification: float = 0.20
    brand_model: float = 0.10


class Settings(BaseSettings):
    """Runtime configuration. Every value can be overridden with a PRICEE_* environment variable."""

    model_config = SettingsConfigDict(env_prefix="PRICEE_", env_file=".env", env_nested_delimiter="__")

    # Matching
    match_weights: MatchWeights = MatchWeights()
    match_threshold: float = 0.70

    # Landed cost
    sst_rate: Decimal = Decimal("0.08")
    fx_api_url: str = "https://open.er-api.com/v6/latest/MYR"
    fx_cache_ttl_seconds: int = 3600

    # Retrieval
    adapter_timeout_seconds: float = 20.0
    listing_cache_ttl_seconds: int = 3600
    allowed_source_domains: list[str] = [
        "shopee.com.my",
        "shp.ee",
        "lazada.com.my",
        "s.lazada.com.my",
    ]

    # Uploads
    max_image_bytes: int = 5 * 1024 * 1024
    image_retention_seconds: int = 0

    # Storage (browser profile, caches, FAISS index, temporary uploads)
    data_dir: Path = Path(".data")

    cors_origins: list[str] = ["*"]


settings = Settings()
