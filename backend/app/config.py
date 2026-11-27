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
    matcher: str = "auto"  # "ml" (CLIP + MiniLM), "basic" (lexical), or "auto": ml when its packages are installed
    match_weights: MatchWeights = MatchWeights()
    # Chosen from the labelled evaluation (eval/results.md): best F1 with the rules on; 0.70 missed 52 % of matches.
    match_threshold: float = 0.50
    # Only strong matches can be the Best Deal: a cheap 'possible' match is shown but never headlined.
    strong_match_threshold: float = 0.70
    # A listing whose true total is below this share of the typical (median) strong match is flagged as possibly
    # fake, used or a different variant, and is never the Best Deal (needs at least 3 strong matches).
    suspicious_price_ratio: float = 0.5

    # Review insights and buying advice (added after the ranking, for the top results).
    review_insights_top: int = 3
    review_timeout_seconds: float = 25.0
    enrichment_timeout_seconds: float = 60.0  # reading the reviews; the AI rewording has its own limit
    # Claude rewords the advice when a key is set (billed per use on the Anthropic API, not covered by Claude Pro).
    anthropic_api_key: str = ""
    ai_model: str = "claude-opus-5-5"
    # Free local model used when there is no key (downloaded once, ~3 GB; empty disables it).
    local_llm_model: str = "Qwen/Qwen2.5-1.5B-Instruct"
    ai_writer_timeout_seconds: float = 120.0
    # Rules from the evaluation's error analysis (eval/results.md). They act relative to the threshold, so they
    # keep working when it's tuned: conflicts end just below it, agreement just above it.
    rule_margin: float = 0.05
    rule_model_conflict: bool = True  # different model codes (A1688 vs A1685) → low match
    rule_model_agree: bool = True  # the same model code (M330 = M330) → strong match
    rule_size_conflict: bool = True  # stated sizes with nothing in common (7.0L vs 5.0L) → low match
    text_model: str = "all-MiniLM-L6-v2"
    image_model: str = "clip-ViT-B-32"
    translation_model: str = "Helsinki-NLP/opus-mt-zh-en"
    # Raw cosine similarities are mapped onto 0–1 between these bounds (tuned in the evaluation).
    title_similarity_floor: float = 0.30
    title_similarity_ceiling: float = 0.90
    # Sellers photograph the same product differently (the same listing scored 0.63 against its own product
    # page) while sibling models can score 0.93, so the image bounds are wide; model codes do the fine work.
    image_similarity_floor: float = 0.50
    image_similarity_ceiling: float = 0.90
    visual_match_min_similarity: float = 0.88  # indexed product close enough to name a photo
    # Google Cloud Vision Web Detection (Lens-style identification); empty key = use the local index and CLIP only.
    google_vision_api_key: str = ""
    google_vision_timeout_seconds: float = 6.0
    # Web Detection is free for the first 1,000 images a month; stop a little earlier so a demo can't run up a bill.
    google_vision_monthly_limit: int = 900

    # Landed cost
    sst_rate: Decimal = Decimal("0.08")
    fx_api_url: str = "https://open.er-api.com/v6/latest/MYR"
    fx_cache_ttl_seconds: int = 3600

    # Retrieval (source + search timeouts together stay within the 30 s NFR)
    source_timeout_seconds: float = 15.0
    adapter_timeout_seconds: float = 20.0
    search_limit: int = 10
    max_results_per_platform: int = 3
    listing_cache_ttl_seconds: int = 3600
    # Older results are kept this long as a fallback when a marketplace is cooling down, busy or slow.
    stale_cache_seconds: int = 86400

    # Politeness (app/adapters/governor.py): one request at a time per marketplace, this many seconds apart.
    politeness_gap_seconds: dict[str, float] = {"shopee": 6.0, "taobao": 4.0, "lazada": 3.0, "aliexpress": 2.0,
                                                 "tiktok": 5.0}
    # Each gap is lengthened by a random 0-this fraction, so requests don't arrive on a machine-like beat.
    politeness_gap_jitter: float = 0.5
    hourly_request_budget: int = 90  # live requests per marketplace per hour
    politeness_max_wait_seconds: float = 15.0  # longer than this in the queue = use saved results
    # After a verification check: pause the marketplace this long, doubling on repeated checks.
    check_cooldown_seconds: float = 600.0
    check_cooldown_max_seconds: float = 7200.0
    check_watch_interval_seconds: float = 10.0  # how often to look whether a check has been solved
    # Pricee's tab for a marketplace closes after this long unused (the next search opens a fresh one);
    # a tab waiting for a person to solve a check stays open. 0 keeps tabs open.
    browser_tab_idle_seconds: float = 120.0

    # Installed Google Chrome ("chrome") rather than Playwright's bundled Chromium (""); marketplaces
    # such as Shopee reject the bundled headless build.
    browser_channel: str = "chrome"
    # When set (e.g. http://127.0.0.1:9222), attach to a normal Chrome started by scripts/start_chrome.py
    # instead of launching an automated one; logins done by hand in that window are then reused.
    browser_cdp_url: str = ""
    chrome_debug_port: int = 9222
    browser_headless: bool = True
    # Hide Playwright's automation tell-tales in launch mode (app/adapters/stealth.py).
    browser_stealth: bool = True
    browser_max_pages: int = 6
    allowed_source_domains: list[str] = [
        "shopee.com.my",
        "shp.ee",
        "lazada.com.my",
        "s.lazada.com.my",
        "shop.tiktok.com",
        "www.tiktok.com",
        "vt.tiktok.com",
        "vm.tiktok.com",
    ]

    # Uploads
    max_image_bytes: int = 5 * 1024 * 1024
    image_retention_seconds: int = 0

    # Storage (browser profile, caches, FAISS index, temporary uploads)
    data_dir: Path = Path(".data")

    cors_origins: list[str] = ["*"]

    # When set, /api requests from outside this PC (e.g. through a tunnel) must send it as X-Pricee-Key.
    access_key: str = ""

    # The exported web app (npx expo export -p web), served at / when it exists.
    web_dir: Path = Path(__file__).resolve().parents[2] / "app" / "dist-web"

    # Fixture adapters for UI development and demos; never enable for evaluation.
    demo_mode: bool = False

    @property
    def browser_profile_dir(self) -> Path:
        """Dedicated Pricee profile (never the user's everyday browser profile)."""
        return self.data_dir / (f"{self.browser_channel}-profile" if self.browser_channel else "browser-profile")


settings = Settings()
