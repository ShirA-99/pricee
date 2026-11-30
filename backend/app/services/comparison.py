"""Comparison orchestrator: source → parallel platform search → match → landed cost → rank.

Results are republished on the job after every platform finishes, so the client sees partial results
early and a slow or failing platform never blocks the others (NFR Availability and resilience).
"""

import asyncio
import logging
import statistics
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from app.adapters.base import AdapterError, PlatformAdapter, SearchQuery, StaleResults
from app.adapters.governor import PlatformGovernor
from app.adapters.reviews import from_listing
from app.config import Settings
from app.cost.fx import FxUnavailable
from app.cost.landed import LandedCostEngine
from app.extraction.normalizer import build_search_terms, infer_category
from app.extraction.url_parser import ParsedSourceUrl
from app.matching.scorer import BasicMatcher, Matcher, match_reasons
from app.schemas import (
    ComparisonJob,
    InputType,
    JobState,
    LandedCost,
    MatchScore,
    Platform,
    PlatformState,
    PlatformStatus,
    ProductListing,
    RankedResult,
    ReviewSet,
    SourceProduct,
)
from app.services.deals import DealLog
from app.services.popular import PopularLog

if TYPE_CHECKING:  # the ML stack is optional
    from app.ai import Enricher
    from app.schemas import Advice, ReviewInsight
    from app.visual.search import VisualSearch

log = logging.getLogger(__name__)

PLATFORM_NAMES = {
    Platform.SHOPEE: "Shopee",
    Platform.LAZADA: "Lazada",
    Platform.TAOBAO: "Taobao",
    Platform.ALIEXPRESS: "AliExpress",
    Platform.TIKTOK: "TikTok Shop",
}

# Why a platform without an adapter is missing, shown to the shopper.
UNAVAILABLE_REASONS = {
    Platform.SHOPEE: "Needs Pricee's Chrome",
    Platform.TAOBAO: "Needs Pricee's Chrome",
    Platform.TIKTOK: "Needs Pricee's Chrome",
}

EXACT_MATCH =MatchScore(title=1.0, image=1.0, specification=1.0, brand_model=1.0, confidence=1.0,
                         low_confidence=False)


def _age(saved_at: datetime) -> str:
    minutes = max(1, int((datetime.now(UTC) - saved_at).total_seconds() // 60))
    if minutes < 60:
        return f"{minutes} min ago"
    hours = minutes // 60
    return f"{hours} h ago"


def _reason(reason: str, name: str) -> str:
    """Short why-not-live text: the governor's check message is long, so it is summarised here."""
    if "needs a quick check" in reason or "verification" in reason or "login" in reason:
        return f"{name} asked for a check"
    if "busy" in reason or "hourly limit" in reason:
        return f"{name} was busy"
    return f"{name} {reason}" if reason.startswith(("it ", "was ")) else reason.rstrip(".")


@dataclass
class _Candidate:
    listing: ProductListing
    match: MatchScore
    cost: LandedCost
    is_source: bool = False


class ComparisonService:
    def __init__(
        self,
        adapters: dict[Platform, PlatformAdapter],
        matcher: Matcher,
        cost_engine: LandedCostEngine,
        settings: Settings,
        visual: "VisualSearch | None" = None,
        deals: DealLog | None = None,
        governors: dict[Platform, PlatformGovernor] | None = None,
        enricher: "Enricher | None" = None,
        popular: "PopularLog | None" = None,
    ) -> None:
        self._adapters = adapters
        self._matcher = matcher
        self._costs = cost_engine
        self._settings = settings
        self._visual = visual
        self._deals = deals
        self._governors = governors or {}
        self._enricher = enricher
        self._popular = popular
        self._fallback = BasicMatcher(settings)
        # Last outcome per platform, for the header status dots (GET /api/health).
        self._last_status: dict[Platform, tuple[PlatformState, str | None, datetime]] = {}

    @property
    def image_search_available(self) -> bool:
        return self._visual is not None

    def reads_links(self, platform: Platform) -> bool:
        return platform in (Platform.SHOPEE, Platform.LAZADA, Platform.TIKTOK) and platform in self._adapters

    def platform_health(self) -> dict[str, dict]:
        health = {}
        for p in Platform:
            state, message, at = self._last_status.get(p, (None, None, None))
            governor = self._governors.get(p)
            needs_check = governor is not None and governor.needs_check()
            health[p.value] = {
                "connected": p in self._adapters,
                "last_state": state.value if state else None,
                "message": (governor.check_message() if needs_check else message) if p in self._adapters
                else UNAVAILABLE_REASONS.get(p, "Not connected"),
                "checked_at": at.isoformat() if at else None,
                "needs_check": needs_check,
                "check_until": governor.status()["until"] if needs_check else None,
            }
        return health

    def _needs_check(self, platform: Platform) -> bool:
        governor = self._governors.get(platform)
        return governor is not None and governor.needs_check()

    async def compare_image(self, job: ComparisonJob, image: bytes, refresh: bool = False,
                            name: str | None = None) -> None:
        """Name the photo (Google Vision, visual index or zero-shot, or the shopper's chosen `name`), search with
        that name, and match on the photo itself.

        The uploaded bytes stay in memory for this job only and are never written to disk (NFR Privacy).
        """
        job.state = JobState.RUNNING
        if self._visual is None:
            return self._fail(job, "Image search isn't available on this server.")
        try:
            source = await self._visual.describe(image, name=name)
        except ValueError as exc:
            return self._fail(job, str(exc))
        job.source = source
        await self._search_all(job, source, SearchQuery(source.search_terms, self._settings.search_limit, refresh),
                               seed=[], source_image=image)

    async def compare_text(self, job: ComparisonJob, query: str, refresh: bool = False) -> None:
        """Search by a product name the shopper typed: every marketplace is searched for it and listings are
        matched against the name (title, model code and stated sizes; there is no photo to compare)."""
        job.state = JobState.RUNNING
        title = " ".join(query.split())
        terms = build_search_terms(title, None)
        if not terms:
            return self._fail(job, "Type a product name to search for, e.g. 'Anker power bank 10000mAh'.")
        source = SourceProduct(
            input_type=InputType.TEXT,
            title=title,
            category=infer_category(title),
            search_terms=terms,
            note="Matched against the name you typed",
        )
        job.source = source
        await self._search_all(job, source, SearchQuery(terms, self._settings.search_limit, refresh), seed=[])

    async def compare_listing(self, job: ComparisonJob, listing: ProductListing, refresh: bool = False) -> None:
        """Compare a listing Pricee already knows (e.g. a 'Popular to compare' card) as the source."""
        job.state = JobState.RUNNING
        await self._compare_from_source_listing(job, listing, refresh)

    async def compare_link(self, job: ComparisonJob, parsed: ParsedSourceUrl, refresh: bool = False) -> None:
        job.state = JobState.RUNNING
        name = PLATFORM_NAMES[parsed.platform]
        adapter = self._adapters.get(parsed.platform)
        if adapter is None:
            return self._fail(job, f"Reading {name} links isn't available yet.")
        try:
            async with asyncio.timeout(self._settings.source_timeout_seconds):
                source_listing = await adapter.get_product(parsed, refresh=refresh)
        except StaleResults as stale:
            source_listing = stale.listings[0]
            job.warnings.append(f"Using this product's details saved {_age(stale.saved_at)}, because "
                                f"{_reason(stale.reason, name)}.")
        except TimeoutError:
            return self._fail(job, f"{name} took too long to load this product. Please try again.")
        except AdapterError as exc:
            return self._fail(job, str(exc))
        except Exception:
            log.exception("Source extraction failed for %s", parsed.canonical_url)
            return self._fail(job, f"Couldn't read this product from {name}. Check the link or try again.")
        await self._compare_from_source_listing(job, source_listing, refresh)

    async def _compare_from_source_listing(self, job: ComparisonJob, source_listing: ProductListing,
                                           refresh: bool) -> None:
        source = SourceProduct(
            input_type=InputType.LINK,
            title=source_listing.title,
            platform=source_listing.platform,
            product_id=source_listing.product_id,
            product_url=source_listing.product_url,
            image_url=source_listing.image_url,
            brand_model=source_listing.brand_model,
            specifications=source_listing.specifications,
            category=source_listing.category,
            search_terms=build_search_terms(source_listing.title, source_listing.brand_model),
        )
        job.source = source

        seed: list[_Candidate] = []
        if source_listing.price > 0:  # a known listing without a recorded price is searched for, not ranked
            try:
                seed.append(_Candidate(source_listing, EXACT_MATCH, await self._costs.calculate(source_listing),
                                       is_source=True))
            except FxUnavailable:
                job.warnings.append("Exchange rates are unavailable, so foreign prices can't be converted.")
        await self._search_all(job, source, SearchQuery(source.search_terms, self._settings.search_limit, refresh),
                               seed)

    async def _search_all(
        self, job: ComparisonJob, source: SourceProduct, query: SearchQuery, seed: list[_Candidate],
        source_image: bytes | None = None,
    ) -> None:
        job.state = JobState.RUNNING
        job.platforms = {
            p: PlatformStatus() if p in self._adapters
            else PlatformStatus(state=PlatformState.UNSUPPORTED, message=UNAVAILABLE_REASONS.get(p, "Not connected"))
            for p in Platform
        }
        candidates = list(seed)
        self._publish(job, candidates)

        async def search_one(platform: Platform, adapter: PlatformAdapter) -> None:
            status = job.platforms[platform]
            status.state = PlatformState.RUNNING
            name = PLATFORM_NAMES[platform]
            saved: StaleResults | None = None
            try:
                async with asyncio.timeout(self._settings.adapter_timeout_seconds):
                    listings = await adapter.search(query)
            except StaleResults as stale:  # live search not possible: use the saved results, and say so
                saved, listings = stale, stale.listings
            except TimeoutError:
                status.state = PlatformState.TIMEOUT
                status.message = f"No response within {self._settings.adapter_timeout_seconds:g} s"
                job.warnings.append(f"{name} didn't respond in time, so it's missing from the results.")
                return
            except AdapterError as exc:
                status.state = PlatformState.FAILED
                status.needs_check = exc.kind == "check" or self._needs_check(platform)
                if exc.kind == "check":
                    status.message = str(exc)
                    job.warnings.append(str(exc))
                    return
                status.message = str(exc)  # e.g. "Shopee is asking for a login or a verification check…"
                job.warnings.append(f"{exc} {name} is missing from the results.")
                return
            except Exception:
                log.exception("Search failed on %s", platform)
                status.state = PlatformState.FAILED
                status.message = "Search failed"
                job.warnings.append(f"{name} is unavailable right now, so it's missing from the results.")
                return

            if saved is not None:
                status.saved_at = saved.saved_at
                status.needs_check = self._needs_check(platform)
                status.message = f"Saved results from {_age(saved.saved_at)} ({_reason(saved.reason, name)})"

            found = await self._evaluate(job, source, listings[: query.limit], source_image)
            candidates.extend(found)
            status.state = PlatformState.DONE
            status.result_count = len(found)
            self._publish(job, candidates)

        await asyncio.gather(*(search_one(p, a) for p, a in self._adapters.items()))
        self._publish(job, candidates)
        if not job.results:
            job.warnings.append("No comparable listings were found on the supported platforms.")
        job.state = JobState.COMPLETED
        job.completed_at = datetime.now(UTC)
        for platform in self._adapters:
            status = job.platforms[platform]
            self._last_status[platform] = (status.state, status.message, job.completed_at)
        if self._deals is not None:
            self._deals.record(job)
        if self._popular is not None:
            self._popular.record(job)
        await self._enrich(job)

    async def _enrich(self, job: ComparisonJob) -> None:
        """Review insights for the top results and buying advice, after the ranking is already shown. Never fails
        the comparison: on any problem the job simply has no advice (enrichment 'skipped')."""
        if self._enricher is None or not job.results:
            job.enrichment = "skipped"
            return
        job.enrichment = "pending"
        top = job.results[: self._settings.review_insights_top]

        async def reviews_for(result: RankedResult) -> ReviewSet:
            adapter = self._adapters.get(result.listing.platform)
            if adapter is not None and adapter.reads_reviews():
                try:
                    async with asyncio.timeout(self._settings.review_timeout_seconds):
                        return await adapter.get_reviews(result.listing)
                except Exception as exc:  # check, busy, slow or changed page: use what the search showed
                    log.warning("Reviews unavailable for %s %s: %s", result.listing.platform,
                             result.listing.product_id, exc)
                    return from_listing(result.listing, "not_read")
            return from_listing(result.listing)

        async def platform_reviews(results: list[RankedResult]) -> dict[int, ReviewSet]:
            # one marketplace's review pages one after another (its governor allows one request at a time anyway)
            return {r.rank: await reviews_for(r) for r in results}

        by_platform: dict[Platform, list[RankedResult]] = {}
        for result in top:
            by_platform.setdefault(result.listing.platform, []).append(result)
        def show(advice: "Advice", insights: dict[int, "ReviewInsight"]) -> None:
            for result in job.results:
                result.review_insight = insights.get(result.rank)
            job.advice = advice

        try:
            async with asyncio.timeout(self._settings.enrichment_timeout_seconds):
                reviews: dict[int, ReviewSet] = {}
                for part in await asyncio.gather(*(platform_reviews(rs) for rs in by_platform.values())):
                    reviews.update(part)
            advice, insights = self._enricher.base(job, reviews, job.language)
            show(advice, insights)  # the rule-based text right away; an AI writer may reword it below
            if self._enricher.has_writers:
                show(*await self._enricher.reword(job, reviews, advice, insights, job.language))
        except Exception:
            log.exception("Enrichment failed for job %s", job.id)
            job.enrichment = "done" if job.advice else "skipped"
            return
        job.enrichment = "done"

    async def _evaluate(
        self, job: ComparisonJob, source: SourceProduct, listings: list[ProductListing],
        source_image: bytes | None = None,
    ) -> list[_Candidate]:
        if not listings:
            return []
        try:
            matches = await self._matcher.score_many(source, listings, source_image)
        except Exception:
            # e.g. a model failed to load: fall back to lexical matching rather than losing the platform
            log.exception("Matcher failed; using lexical matching")
            matches = await self._fallback.score_many(source, listings)
        found: list[_Candidate] = []
        source_text = f"{source.brand_model or ''} {source.title}"
        for listing, match in zip(listings, matches, strict=True):
            match.reasons = match_reasons(source_text, f"{listing.brand_model or ''} {listing.title}")
            try:
                cost = await self._costs.calculate(listing)
            except FxUnavailable:
                warning = f"No {listing.currency} exchange rate, so some {PLATFORM_NAMES[listing.platform]} " \
                          "listings were skipped."
                if warning not in job.warnings:
                    job.warnings.append(warning)
                continue
            found.append(_Candidate(listing, match, cost))
        return found

    def _publish(self, job: ComparisonJob, candidates: list[_Candidate]) -> None:
        """Dedupe, keep the best matches per platform, then rank by true total within each match tier."""
        seen: set[tuple[Platform, str] | str] = set()
        unique: list[_Candidate] = []
        for c in candidates:  # source listing comes first, so it wins over its own search hit
            keys = {(c.listing.platform, c.listing.product_id), c.listing.product_url}
            if keys & seen:
                continue
            seen |= keys
            unique.append(c)

        per_platform: dict[Platform, list[_Candidate]] = {}
        for c in sorted(unique, key=lambda c: (not c.is_source, -c.match.confidence)):
            kept = per_platform.setdefault(c.listing.platform, [])
            if len(kept) < self._settings.max_results_per_platform:
                kept.append(c)

        kept_all = [c for kept in per_platform.values() for c in kept]
        for c in kept_all:  # recomputed on every publish, as more marketplaces answer
            c.match.strong = c.is_source or c.match.confidence >= self._settings.strong_match_threshold
            c.match.price_warning = None
        self._flag_too_cheap(kept_all)

        def tier(c: _Candidate) -> int:  # strong matches first, then possible, then low
            return 0 if c.match.strong else 2 if c.match.low_confidence else 1

        ranked = sorted(kept_all, key=lambda c: (tier(c), c.cost.total_myr))
        job.results = [
            RankedResult(
                rank=i,
                is_best_deal=(i == 1 and c.match.strong),  # only a strong match is ever headlined
                is_source=c.is_source,
                listing=c.listing,
                match=c.match,
                landed_cost=c.cost,
            )
            for i, c in enumerate(ranked, start=1)
        ]

    def _flag_too_cheap(self, candidates: list[_Candidate]) -> None:
        """A strong match priced far below the others is more likely fake, used or a different variant than a
        bargain: warn, and keep it out of the Best Deal (it ranks with the possible matches)."""
        strong = [c.cost.total_myr for c in candidates if c.match.strong]
        if len(strong) < 3:
            return
        typical = statistics.median(strong)
        limit = typical * Decimal(str(self._settings.suspicious_price_ratio))
        flagged = [c for c in candidates
                   if not c.is_source and not c.match.low_confidence and c.cost.total_myr < limit]
        # Outliers are a minority of the strong matches. When many strong matches sit far below the median, the
        # expensive ones are the odd ones (e.g. a power bank matched to a charger by its title), so nothing is flagged.
        if sum(1 for c in flagged if c.match.strong) > len(strong) / 3:
            return
        for c in flagged:
            c.match.price_warning = (f"Price far below the other matches (RM{c.cost.total_myr} vs typical "
                                     f"RM{typical:.2f}): it could be fake, used or a different variant")
            c.match.strong = False

    @staticmethod
    def _fail(job: ComparisonJob, message: str) -> None:
        job.state = JobState.FAILED
        job.error = message
        job.completed_at = datetime.now(UTC)
