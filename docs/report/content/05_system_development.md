# CHAPTER 5: SYSTEM DEVELOPMENT

## 5.1 OVERVIEW

This chapter describes how Pricee was developed. Section 5.2 lists the tools and the configuration needed to run the system. Sections 5.3 to 5.6 present the four parts that make Pricee unique, each with its development approach, the code that realises it and the advantages of the approach: multi-modal AI matching, the landed-cost engine, photo identification, and polite, resilient retrieval from the marketplaces. Section 5.7 then walks through the remaining system requirements, Section 5.8 records how and why the implementation departed from the proposal, and Section 5.9 summarises the chapter.

Development followed the Agile approach of Section 1.4: each increment (backend core, marketplace connectors, AI matcher and photo search, evaluation, client, then refinements from testing) was working and tested before the next began. The code is kept in one Git repository with a continuous-integration workflow that lints, type-checks and tests every push. Diagram 5.1 and Diagram 5.2 update the class and sequence diagrams of Chapter 3 (Diagrams 3.4 and 3.5) to the system as built: four marketplace adapters wrapped by a cache and a governor, and an asynchronous job that the client polls.

![Diagram 5.1: As-built class diagram](diagrams/as-built/pricee_class_as_built.png){width=6.3}

![Diagram 5.2: As-built sequence of a link comparison, with the job polled by the client](diagrams/as-built/pricee_sequence_as_built.png){width=6.3}

## 5.2 SYSTEM DEVELOPMENT TOOLS AND CONFIGURATION

### 5.2.1 DEVELOPMENT TOOLS

Table 5.1 lists the main tools and the versions used for the final system.

| Layer | Tool (version) | Purpose |
|---|---|---|
| Backend language | Python 3.13.3 | Backend, connectors, AI and evaluation |
| Web framework | FastAPI 0.163.1, Uvicorn 0.54.0, Pydantic 2.14.3 | Asynchronous REST API, validation, OpenAPI documentation |
| Browser automation | Playwright 1.65.2, patchright 1.64.4, Google Chrome 158 | Reading marketplace pages and their own JSON data |
| HTTP | httpx 0.28.1 | Exchange rates, Google Cloud Vision, image downloads |
| AI models | sentence-transformers 6.3.0 (all-MiniLM-L6-v2, clip-ViT-B-32), transformers 5.23.0 (Helsinki-NLP/opus-mt-zh-en), PyTorch 2.15.0 (CPU) | Title and image embeddings, Chinese-to-English translation |
| Vector search | faiss-cpu 1.16.0 | Nearest-neighbour search over product-image embeddings |
| Photo identification | Google Cloud Vision API (Web Detection) | Naming a product photo, Google Lens-style |
| Exchange rates | ExchangeRate-API open endpoint | CNY and USD to MYR, refreshed hourly |
| Client | Expo SDK 58, React Native 0.88.1, React 19.3.0, expo-router 58, TypeScript 6.0.3 | One code base for the web and Android |
| Build and delivery | EAS Build, EAS Update, Cloudflare quick tunnel | Android APK, over-the-air updates, phone access to the backend |
| Quality | pytest 9.2.0, Ruff 0.17.5, ESLint 9, `tsc --noEmit`, GitHub Actions | Tests, linting, type checking, continuous integration |
{widths=1.3,2.9,2.1}
Table: Table 5.1: Development tools and versions

### 5.2.2 BACKEND CONFIGURATION

The backend is installed in a Python virtual environment. The AI models are an optional extra (`pip install -e ".[ml,dev]"` with the CPU build of PyTorch, about 1 GB); without them the backend falls back to lexical matching and photo search is disabled. The three models (about 700 MB) download on first start. Every setting is read from environment variables with the prefix `PRICEE_`, or from `backend/.env`; Table 5.2 lists the ones that shape the system's behaviour.

| Setting | Default | Meaning |
|---|---|---|
| `MATCH_WEIGHTS__IMAGE / __TITLE / __SPECIFICATION / __BRAND_MODEL` | 0.40 / 0.30 / 0.20 / 0.10 | Component weights (Section 2.2.1) |
| `MATCH_THRESHOLD`, `STRONG_MATCH_THRESHOLD` | 0.50, 0.70 | Low/possible and possible/strong boundaries |
| `SST_RATE` | 0.08 | Prototype SST rate (configurable, FR-10) |
| `FX_CACHE_TTL_SECONDS` | 3600 | Exchange rates refreshed hourly |
| `SOURCE_TIMEOUT_SECONDS`, `ADAPTER_TIMEOUT_SECONDS` | 15, 20 | Time limits for reading the source product and for each marketplace search |
| `LISTING_CACHE_TTL_SECONDS`, `STALE_CACHE_SECONDS` | 3600, 86400 | Results reused for an hour, kept a day as a fallback |
| `POLITENESS_GAP_SECONDS` | Shopee 6, Taobao 4, Lazada 3, AliExpress 2 | Minimum gap between requests to each marketplace |
| `HOURLY_REQUEST_BUDGET` | 90 | Requests per marketplace per hour |
| `BROWSER_CDP_URL` | (empty) | Attach to the logged-in Pricee Chrome |
| `GOOGLE_VISION_API_KEY`, `GOOGLE_VISION_MONTHLY_LIMIT` | (empty), 900 | Photo identification and its monthly cap |
| `MAX_IMAGE_BYTES` | 5242880 | 5 MB upload limit (FR-02) |
| `ACCESS_KEY` | (empty) | Required for requests through the tunnel |
{widths=2.6,1.6,2.1}
Table: Table 5.2: Main backend settings

### 5.2.3 MARKETPLACE BROWSER CONFIGURATION

Shopee and Taobao refuse automated and logged-out browsers with a login wall or a verification check. Pricee therefore attaches to a normal Google Chrome that the operator starts with `scripts/start_chrome.py` (its own profile, with the debugging port bound to 127.0.0.1) and logs in to spare marketplace accounts. The backend connects to it through the Chrome DevTools Protocol when `PRICEE_BROWSER_CDP_URL=http://127.0.0.1:9222` is set; without it, the backend launches its own browser and searches only Lazada and AliExpress. Pricee never sees the passwords and never solves a verification check automatically.

### 5.2.4 CLIENT, ANDROID AND REMOTE ACCESS CONFIGURATION

The client is developed with `npx expo start --web`. `npm run export:web` writes a static build that the backend serves at `/`, so one address gives both the app and its API. The Android APK is built in the cloud with EAS (`eas build -p android --profile preview`); afterwards, changes to screens and logic are published with `eas update` and reach installed phones the next time the app opens. To use Pricee from a phone on any network, `scripts/start_tunnel.py` starts a Cloudflare quick tunnel to the backend and prints its public address and the access key, which the shopper enters under Settings (Section 4.10).

### 5.2.5 CONTINUOUS INTEGRATION

A GitHub Actions workflow runs on every push and pull request. The backend job installs Python 3.13, runs Ruff and the pytest suite; the client job installs Node 22, runs the TypeScript compiler without emitting files and runs ESLint. Tests that contact the real marketplaces are marked `live` and run only on request (`pytest -m live`), so the workflow never depends on a marketplace being reachable.

## 5.3 UNIQUENESS OF SYSTEM 1: MULTI-MODAL AI PRODUCT MATCHING

### 5.3.1 DEVELOPMENT APPROACH

Deciding whether two listings are the same product is the central technical problem identified in Section 2.2.1. Pricee follows the weighted multi-modal scheme proposed in Chapter 2:

- **Image (40%)**: cosine similarity of CLIP ViT-B/32 embeddings (Radford et al., 2021) of the source image (or the shopper's photo) and the listing image.
- **Title (30%)**: cosine similarity of all-MiniLM-L6-v2 sentence embeddings (Reimers and Gurevych, 2019; Wang et al., 2020) of the cleaned titles. Chinese Taobao titles are first translated with the OPUS-MT model opus-mt-zh-en (Tiedemann and Thottingal, 2020) so that every listing is compared in English.
- **Specification (20%)**: the share of shared specification keys whose normalised values agree.
- **Brand/model (10%)**: agreement of brand words and model codes.

Raw cosine similarities are not probabilities, so each is calibrated to 0–1 between a floor (unrelated) and a ceiling (identical): 0.50–0.90 for images and 0.30–0.90 for titles. Components that cannot be computed, such as specifications that a listing does not state, are left out and the remaining weights are renormalised.

Testing on real listings showed one systematic weakness of embeddings: sibling models look alike. CLIP rated two different Anker power banks (models A1688 and A1685) as more similar than two photos of the same listing, and "10,000 mAh" and "20,000 mAh" versions of a product have almost identical titles. Three rules were therefore added after the weighted score:

1. **Model-code agreement**: if both titles share a model code (for example A1638 or WH-1000XM5), the confidence is raised to at least the strong threshold (0.70).
2. **Model-code conflict**: if both titles carry model codes but none agree, the confidence is capped just below the match threshold (0.45).
3. **Size conflict**: if both titles state the same kind of size (capacity, power, volume, mass or storage) with no value in common, the confidence is capped at 0.45.

The final confidence places each listing in one of three tiers: **strong** (at least 0.70, or the shopper's own listing), **possible** (0.50 to 0.70) and **low** (below 0.50). Results are ranked by tier first and true total second, and only a strong match can be the Best Deal.

### 5.3.2 CODE DEVELOPMENT

Code 5.1 shows the weighted combination and the rules. The caps are applied after the floor, so a conflict always wins over an agreement.

```python caption="Code 5.1: Weighted combination of the match components and the rules (backend/app/matching/scorer.py)"
def combine(weights: MatchWeights, threshold: float, *, title: float | None, image: float | None,
            specification: float | None, brand_model: float | None,
            model_conflict: bool = False, conflict_cap: float | None = None,
            model_agree: bool = False, agree_floor: float | None = None,
            attribute_conflict: bool = False, attribute_cap: float | None = None) -> MatchScore:
    parts = [
        (image, weights.image),
        (title, weights.title),
        (specification, weights.specification),
        (brand_model, weights.brand_model),
    ]
    available = [(score, weight) for score, weight in parts if score is not None]
    total_weight = sum(weight for _, weight in available)
    confidence = sum(score * weight for score, weight in available) / total_weight if total_weight else 0.0
    if model_agree and agree_floor is not None:
        confidence = max(confidence, agree_floor)
    if model_conflict and conflict_cap is not None:
        confidence = min(confidence, conflict_cap)
    if attribute_conflict and attribute_cap is not None:
        confidence = min(confidence, attribute_cap)
    confidence = round(confidence, 4)
    return MatchScore(title=title, image=image, specification=specification, brand_model=brand_model,
                      confidence=confidence, low_confidence=confidence < threshold)


def calibrate(similarity: float, floor: float, ceiling: float) -> float:
    """Map a raw cosine similarity onto 0–1: at or below `floor` is unrelated, at or above `ceiling` identical."""
    return round(min(1.0, max(0.0, (similarity - floor) / (ceiling - floor))), 4)
```

Model codes and sizes are found with two regular expressions (Code 5.2). A model code is one to three letters followed by three to five digits and an optional short suffix; units such as "10000mah" start with a digit and so never match. Sizes are normalised to one unit per kind (litres to millilitres, kilograms to grams, terabytes to gigabytes) before they are compared.

```python caption="Code 5.2: Model-code and size rules (backend/app/matching/scorer.py)"
_MODEL_CODE = re.compile(r"(?<![a-z0-9])[a-z]{1,3}-?\d{3,5}[a-z0-9]{0,3}(?![a-z0-9])")
_QUANTITY = re.compile(r"(\d+(?:\.\d+)?)\s?(mah|w|ml|l|g|kg|gb|tb)(?![a-z])")
_UNITS = {"mah": ("capacity", 1), "w": ("power", 1), "ml": ("volume", 1), "l": ("volume", 1000),
          "g": ("mass", 1), "kg": ("mass", 1000), "gb": ("storage", 1), "tb": ("storage", 1024)}


def rule_flags(source_text: str, listing_text: str) -> RuleFlags:
    """Model-code agreement/conflict and size conflict between two product descriptions (brand + title)."""
    source_codes, listing_codes = model_codes(source_text), model_codes(listing_text)
    both_coded = bool(source_codes and listing_codes)
    shared = bool(source_codes & listing_codes)
    source_sizes, listing_sizes = quantities(source_text), quantities(listing_text)
    attribute_conflict = any(not (source_sizes[kind] & listing_sizes[kind])
                             for kind in source_sizes.keys() & listing_sizes.keys())
    return RuleFlags(model_conflict=both_coded and not shared, model_agree=shared,
                     attribute_conflict=attribute_conflict)


def rule_settings(settings: Settings) -> dict:
    """Conflicts end just below the threshold (low match); an agreeing model code is at least a strong match."""
    below = round(settings.match_threshold - settings.rule_margin, 4)
    above = round(max(settings.match_threshold + settings.rule_margin, settings.strong_match_threshold), 4)
    return {"conflict_cap": below if settings.rule_model_conflict else None,
            "agree_floor": above if settings.rule_model_agree else None,
            "attribute_cap": below if settings.rule_size_conflict else None}
```

The ML matcher computes the title and image similarities for a whole batch of listings at once: titles are translated and embedded together, images are downloaded, thumbnailed and embedded concurrently, and every listing vector is also added to the FAISS index used by photo search. The raw similarities are kept as a `RawFeatures` record, which has no ML dependencies, so the evaluation in Chapter 6 can re-score stored features under different settings without loading the models. The same rule outcomes are turned into the plain-language reasons shown under "Why this match?", for example "Same model code: A1638". Finally, the comparison service ranks the candidates by tier and total (Code 5.3).

```python caption="Code 5.3: Ranking within match tiers; only a strong match is headlined (backend/app/services/comparison.py)"
kept_all = [c for kept in per_platform.values() for c in kept]
for c in kept_all:
    c.match.strong = c.is_source or c.match.confidence >= self._settings.strong_match_threshold

def tier(c: _Candidate) -> int:  # strong matches first, then possible, then low
    return 0 if c.match.strong else 2 if c.match.low_confidence else 1

ranked = sorted(kept_all, key=lambda c: (tier(c), c.cost.total_myr))
job.results = [
    RankedResult(rank=i, is_best_deal=(i == 1 and c.match.strong), is_source=c.is_source,
                 listing=c.listing, match=c.match, landed_cost=c.cost)
    for i, c in enumerate(ranked, start=1)
]
```

### 5.3.3 ADVANTAGES OF THE APPROACH

- **Measurably better than any single signal.** On 173 hand-labelled pairs, the weighted score with the rules reached F1 0.736, against 0.679 for the image alone and 0.718 for the title alone; with five-fold cross-validation the rules raise F1 from 0.656 to 0.739 (Section 6.2.1).
- **Explainable.** Every result shows its four component scores and the rules that fired, so a shopper can see why a listing was judged the same product.
- **Safe by design.** The tiers mean that a cheap but doubtful listing is shown but never recommended, and a wrong photo identification leads to "no strong match" rather than a wrong Best Deal (Section 4.5).
- **No training data needed.** The pre-trained models work zero-shot across all four categories, and the weights, thresholds, calibration bounds and rules are all configuration, not code (NFR-08).

## 5.4 UNIQUENESS OF SYSTEM 2: LANDED-COST ENGINE

### 5.4.1 DEVELOPMENT APPROACH

The landed-cost engine turns every listing into the amount the shopper would pay in ringgit (Objective 3):

**true total = item price − public discount − shop voucher + SST + shipping**

- Foreign prices (CNY for Taobao) are converted at the latest exchange rate before rounding. Rates come from ExchangeRate-API (ExchangeRate-API, 2026), are cached for an hour, carry the time they were published, and are kept (marked stale) if a refresh fails.
- The **discount** is the difference between the original price and the sale price. The **shop voucher** is the largest public voucher whose minimum spend the sale price meets; it can never exceed the price.
- **SST** is applied to the price after discount and voucher, at a configurable prototype rate of 8% (FR-10).
- **Shipping** is the fee shown by the listing when there is one. Otherwise it is estimated from a rule table (Code 5.6) and labelled "estimated" (FR-15): published domestic rates for Shopee and Lazada, a direct rate for AliExpress, and for Taobao a forwarder rate plus CNY 6 for delivery inside China. The weight is assumed per category when a listing does not state it.
- Every component is rounded to RM0.01 (half up) **before** it is summed, so the breakdown the shopper sees always adds up to the total (NFR-13). All arithmetic uses Python's `Decimal`, never floating point.

Two marketplace details needed care. Shopee's search cards show a "final price" with the recommended shop voucher already deducted; the connector rebuilds the pre-voucher price and keeps the voucher with its minimum spend, so the engine applies it exactly once. And on the client, the shopper's own vouchers (Section 4.7) are applied with the same rule as public ones, before SST.

### 5.4.2 CODE DEVELOPMENT

```python caption="Code 5.4: The landed-cost calculation (backend/app/cost/landed.py)"
def compute_landed_cost(listing: ProductListing, sst_rate: Decimal, shipping_myr: Decimal,
                        shipping_estimated: bool, fx_rate: Decimal = Decimal(1)) -> LandedCost:
    """Pure calculation; every component is rounded to RM0.01 before it is summed so the breakdown adds up."""
    original = listing.original_price if listing.original_price is not None else listing.price
    item_myr = to_cents(max(original, listing.price) * fx_rate)
    sale_myr = to_cents(listing.price * fx_rate)
    discount_myr = item_myr - sale_myr
    voucher_myr = min(to_cents(best_voucher(listing) * fx_rate), sale_myr)
    after_discount = sale_myr - voucher_myr
    sst = to_cents(after_discount * sst_rate)
    shipping = to_cents(shipping_myr)
    return LandedCost(currency_in=listing.currency, item_price_myr=item_myr, discount_myr=discount_myr,
                      voucher_myr=voucher_myr, after_discount_myr=after_discount, sst_rate=sst_rate,
                      sst_myr=sst, shipping_myr=shipping, shipping_estimated=shipping_estimated,
                      total_myr=after_discount + sst + shipping)


class LandedCostEngine:
    async def calculate(self, listing: ProductListing) -> LandedCost:
        """Raises FxUnavailable when a foreign-currency listing cannot be converted."""
        rate = await self._fx.to_myr(listing.currency)
        if listing.shipping_fee is not None:
            shipping, estimated = listing.shipping_fee * rate.rate, False
        else:
            cny = (await self._fx.to_myr(Currency.CNY)).rate if listing.platform == Platform.TAOBAO else None
            shipping, estimated = self._shipping.estimate_myr(listing.platform, listing.category, cny), True
        cost = compute_landed_cost(listing, self._sst_rate, shipping, estimated, rate.rate)
        if listing.currency != Currency.MYR:
            cost.fx = rate
        return cost
```

```yaml caption="Code 5.5: Shipping estimate rules, labelled as prototype values (backend/app/cost/shipping_rules.yaml, condensed)"
checked_on: "2026-11-16"
category_weight_kg: { electronics: 0.3, fashion: 0.5, household: 1.0, beauty: 0.3, default: 0.5 }
domestic:
  shopee: { first_kg: 4.90, additional_kg: 2.00 }
  lazada: { first_kg: 4.90, additional_kg: 2.00 }
cross_border:
  aliexpress: { first_kg: 8.00, additional_kg: 6.00 }      # ships direct to Malaysia
  taobao: { china_domestic_cny: 6.00, first_kg: 12.00, additional_kg: 9.00 }   # via a forwarder
```

```python caption="Code 5.6: Exchange rates with a stale-rate fallback (backend/app/cost/fx.py)"
except (httpx.HTTPError, ValueError, FxUnavailable):
    # Keep serving the previous rates, flagged as stale, rather than failing the comparison.
    self._rates = {c: r.model_copy(update={"is_stale": True}) for c, r in self._rates.items()}
    self._expires_at = time.monotonic() + self._ttl
    return
# The endpoint is based on MYR, so rates are "foreign units per 1 MYR"; invert for foreign -> MYR.
updated = datetime.fromtimestamp(payload["time_last_update_unix"], UTC)
self._rates = {currency: CurrencyRate(from_currency=currency,
                                      rate=(Decimal(1) / Decimal(str(rates[currency.value]))).quantize(RATE_PLACES),
                                      retrieved_at=updated)
               for currency in Currency if currency != Currency.MYR and currency.value in rates}
```

```python caption="Code 5.7: Rebuilding Shopee's pre-voucher price so the voucher is applied once (backend/app/adapters/shopee.py)"
voucher_info = price_info.get("recommended_shop_voucher_info") or {}
voucher = _money(voucher_info.get("voucher_discount"))
sale = _money(price_info["price"]) + voucher  # undo the voucher already deducted on the card
```

```typescript caption="Code 5.8: The shopper's own vouchers, applied before SST and re-ranked on the device (app/src/lib/ranking.ts)"
const myVoucher = Math.min(vouchers[r.listing.platform] ?? 0, backendAfter);
const after = backendAfter - myVoucher;
const sst = myVoucher ? percentOfSen(after, c.sst_rate) : toSen(c.sst_myr);
// ...
views.sort((a, b) => tier(a.match) - tier(b.match) || a.cost.totalSen - b.cost.totalSen);
// Only a strong match is ever headlined as the Best Deal, as on the server.
return views.map((v, i) => ({ ...v, rank: i + 1, isBestDeal: i === 0 && v.match.strong }));
```

### 5.4.3 ADVANTAGES OF THE APPROACH

- **Exact and verifiable.** Decimal arithmetic with per-component rounding gives totals that agree with an independent recalculation to the cent: all 132 ranked results of the live session matched (Section 6.2.2).
- **Transparent.** Each value carries its source: observed shipping versus estimated, the exchange rate and its time, the voucher applied.
- **Configurable.** The SST rate, shipping rules and category weights are configuration, so they can be corrected when official rates change without touching the code (NFR-08).
- **Resilient.** A failed exchange-rate refresh falls back to the last known rate, flagged in the interface, instead of failing the comparison.

## 5.5 UNIQUENESS OF SYSTEM 3: PHOTO IDENTIFICATION

### 5.5.1 DEVELOPMENT APPROACH

The proposal planned photo search as a CLIP nearest-neighbour search over a FAISS index of product images (Section 2.2.2). Building it showed that an index filled only from earlier searches rarely contains the product in a new photo, and that CLIP zero-shot labels can name the *type* of product ("power bank") but seldom the exact model. The final pipeline therefore names the photo in up to four steps and stops at the first that succeeds:

1. a name the shopper chose under "Not right? Try:";
2. **Google Cloud Vision Web Detection**, which finds web pages that use the same image (Google Cloud, 2026). Pricee prefers the title of a product page that at least one other matching page agrees with, then Google's own best guess when it names a brand. Listing pages and videos are used only as a last resort, and up to three alternative names are kept. Calls are counted per calendar month and stop at a configurable cap (900, below the free tier of 1,000);
3. the nearest listing in the **FAISS** index (inner product over 512-dimension normalised CLIP vectors, so the score is the cosine similarity), when its similarity is at least 0.88; the index holds every listing Pricee has scored and can be pre-filled with `scripts/seed_index.py`;
4. **CLIP zero-shot** labels over a vocabulary of 71 product types and 39 brands ("a photo of a power bank"), with a brand kept only if its probability is at least 0.5.

Whichever step names the photo, the comparison then searches the marketplaces with that name and scores every candidate's image against the photo itself.

### 5.5.2 CODE DEVELOPMENT

```python caption="Code 5.9: Naming a photo: chosen name, Google Cloud Vision, FAISS, then CLIP zero-shot (backend/app/visual/search.py)"
async def describe(self, image: bytes, name: str | None = None) -> SourceProduct:
    if name:
        return self._source(name.strip(), f"Searching for “{name.strip()}”", [])
    if self._identifier is not None:
        found = await self._identifier.identify(image)
        if found is not None:
            return self._source(found.name, f"Identified by Google Cloud Vision as “{found.name}”",
                                found.alternatives, brand=found.brand)
    vector = await self._images.for_bytes(image)
    if vector is None:
        raise UnreadableImage("Couldn't read that image. Try a JPEG, PNG or WebP photo.")
    hits = self._index.search(vector, k=5)
    if hits and hits[0][0] >= self._s.visual_match_min_similarity:
        ...  # a close listing already seen lends its (translated) title, brand and category
    type_vectors, brand_vectors = await asyncio.to_thread(self._label_vectors)
    type_probs = softmax(100 * type_vectors @ vector)
    brand_probs = softmax(100 * brand_vectors @ vector)
    ranked_types = [int(i) for i in np.argsort(-type_probs)[:4]]
    label, category = self._types[ranked_types[0]]
    ...
```

### 5.5.3 ADVANTAGES OF THE APPROACH

Web Detection names exact products from the photos that sellers and reviewers publish, which the local index and zero-shot labels cannot; the fallbacks keep photo search working without a key, offline from Google, or after the monthly cap. Offering alternatives turns a wrong guess into a one-tap correction (Figures 4.10 and 4.11), and matching against the photo itself prevents a wrong name from producing a confident recommendation. Photos are kept in memory only for the comparison and are sent to Google only to identify them.

## 5.6 UNIQUENESS OF SYSTEM 4: POLITE AND RESILIENT RETRIEVAL

### 5.6.1 DEVELOPMENT APPROACH

The technical feasibility study (Section 3.1.9) found that the official marketplace APIs serve sellers and affiliates rather than a buyer's marketplace-wide view, and recommended isolating each platform behind a `PlatformAdapter` so that its retrieval route could change without affecting the matcher or the cost engine (NFR-07). The final connectors read each marketplace's own public data in a real browser driven by Playwright (Microsoft, 2026): Shopee's `search_items` and product JSON, Lazada's catalogue JSON and product-page data, Taobao's search JSONP (prices in CNY), and the data embedded in AliExpress search pages with the Malaysia region and ringgit prices.

Reading public pages must not overload the marketplaces or look like an attack, so every adapter is wrapped twice:

- A **GovernedAdapter** makes Pricee behave like one considerate shopper per marketplace: one request at a time, a minimum gap lengthened at random (Shopee 6 s, Taobao 4 s, Lazada 3 s, AliExpress 2 s), and an hourly budget of 90 requests. Reading the shopper's own product goes ahead of searches. When a marketplace shows a verification check or a login page, the governor pauses it for 10 minutes, doubling on repeated checks up to 2 hours; a check watcher brings that tab to the front of the Pricee Chrome, notices when a person has solved it, and resumes. Checks are never solved automatically and there are no rotating proxies.
- A **CachedAdapter** reuses results for an hour and keeps them for a day. When a live search times out, fails or meets a check, it returns the saved results instead, labelled with their age ("Saved results from 12 min ago"). Identical searches running at the same time share one request.

Shopee detected plain Playwright even in a logged-in Chrome, because Playwright enables a DevTools domain that pages can observe. The connectors therefore use patchright, a Playwright build that avoids this, while keeping the normal Chrome, profile and user agent; Pricee never pretends to be a different machine.

### 5.6.2 CODE DEVELOPMENT

```python caption="Code 5.10: The adapter contract (backend/app/adapters/base.py)"
class PlatformAdapter(ABC):
    platform: ClassVar[Platform]

    @abstractmethod
    async def search(self, query: SearchQuery) -> list[ProductListing]:
        """Return candidate listings for the query; an empty list means no results."""

    async def get_product(self, source: ParsedSourceUrl, refresh: bool = False) -> ProductListing:
        """Fetch the full listing behind a source link. Only Shopee and Lazada accept source links."""
        raise NotImplementedError(f"{self.platform} links are not supported as a source.")
```

```python caption="Code 5.11: One request at a time per marketplace, with a gap, an hourly budget and a cool-down (backend/app/adapters/governor.py)"
@asynccontextmanager
async def slot(self, ignore_block: bool = False, priority: int = 1) -> AsyncIterator[None]:
    if self.needs_check() and not ignore_block:
        raise AdapterError(self.check_message(), kind="check")
    await self._acquire(priority)
    try:
        now = self._clock()
        while self._recent and now - self._recent[0] > 3600:
            self._recent.popleft()
        if len(self._recent) >= self._p.hourly_budget:
            raise AdapterError(f"Pricee has reached its hourly limit for {self.name}.", kind="busy")
        gap = self._p.min_gap_seconds * (1 + random.uniform(0, self._p.gap_jitter))
        if self._last_end is not None and (wait := self._last_end + gap - now) > 0:
            await self._sleep(wait)
        self._recent.append(self._clock())
        try:
            yield
        finally:
            self._last_end = self._clock()
    finally:
        self._release()

def report_check(self, reason: str) -> None:
    self._checks_in_a_row += 1
    cooldown = min(self._p.cooldown_base_seconds * 2 ** (self._checks_in_a_row - 1), self._p.cooldown_max_seconds)
    self._blocked_until = self._clock() + cooldown
```

```python caption="Code 5.12: Saved results when a live search fails (backend/app/adapters/cache.py)"
def _fallback(self, exc: BaseException, saved: _Entry | None) -> StaleResults | None:
    if saved is None:
        return None
    if isinstance(exc, TimeoutError):
        reason = "it was slow to answer"
    elif isinstance(exc, AdapterError):
        reason = str(exc)
    else:
        reason = "it couldn't be reached"
    return StaleResults(saved.items, reason, saved.saved_at)
```

### 5.6.3 ADVANTAGES OF THE APPROACH

During the evaluation session of Section 6.2.3, all four marketplaces answered every one of 11 consecutive comparisons with no verification check. The adapter contract kept the matcher, cost engine and interface unchanged while connectors were rewritten several times (for example the move to patchright), and the cache makes repeated searches instant and keeps a marketplace contributing, with an age label, while it is paused.

## 5.7 SYSTEM REQUIREMENTS

### 5.7.1 LINK INPUT AND SOURCE EXTRACTION (FR-01, FR-03)

#### 5.7.1.1 Development Approach

A link is checked against an allow-list of domains, short links are followed to the real product page first, and the product identifiers are extracted with regular expressions. Each rejection carries a message the shopper can act on. The marketplace's adapter then reads the full product (title, price, original price, vouchers, image, brand, specifications, shipping and trust fields) within 15 seconds.

#### 5.7.1.2 Code Development

```python caption="Code 5.13: Recognising Shopee and Lazada product links (backend/app/extraction/url_parser.py)"
SHORT_LINK_HOSTS = {"shp.ee", "s.shopee.com.my", "s.lazada.com.my", "c.lazada.com.my"}
_SHOPEE_SLUG = re.compile(r"-i\.(\d+)\.(\d+)")          # shopee.com.my/Some-Name-i.<shop>.<item>
_SHOPEE_PRODUCT = re.compile(r"^/product/(\d+)/(\d+)")  # shopee.com.my/product/<shop>/<item>
_LAZADA_ITEM = re.compile(r"-i(\d+)(?:-s(\d+))?\.html")  # lazada.com.my/products/name-i<item>(-s<sku>).html

def parse_source_url(url: str, allowed_domains: list[str]) -> ParsedSourceUrl:
    host, path = _split(url)
    if not any(_host_matches(host, d) for d in allowed_domains):
        raise InvalidSourceUrl(
            "Only Shopee Malaysia (shopee.com.my) and Lazada Malaysia (lazada.com.my) links are supported.")
    if _host_matches(host, "shopee.com.my"):
        match = _SHOPEE_PRODUCT.search(path) or _SHOPEE_SLUG.search(path)
        if not match:
            raise InvalidSourceUrl("This Shopee link isn't a product page. Open the product and copy its link.")
        ...
```

### 5.7.2 IMAGE INPUT VALIDATION (FR-02, NFR-05)

#### 5.7.2.1 Development Approach

Uploads are read up to one byte past the 5 MB limit, so an oversized file is refused without reading it whole, and the type is decided from the file's first bytes rather than the name or the content type the client claims. Image links dropped on the web page are fetched by the backend with protection against server-side request forgery: only http/https on standard ports, every resolved address (including each redirect, followed by hand at most three times) must be public, and the body is streamed with the same size cap and an 8-second time limit (OWASP Foundation, 2021).

#### 5.7.2.2 Code Development

```python caption="Code 5.14: Photo upload validation (backend/app/api/routes.py)"
@router.post("/compare/image", status_code=status.HTTP_202_ACCEPTED)
async def compare_image(file: UploadFile, request: Request, refresh: bool = False,
                        name: Annotated[str | None, Form(max_length=200)] = None) -> JobCreated:
    services = _services(request)
    limit = services.settings.max_image_bytes
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"Images must be {limit // (1024 * 1024)} MB or smaller.")
    if sniff_image_type(data[:16]) is None:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Upload a JPEG, PNG or WebP image.")
    job = services.jobs.create(InputType.IMAGE)
    services.jobs.start(job, services.comparison.compare_image(job, data, refresh, name=name or None))
    return JobCreated(job_id=job.id)
```

### 5.7.3 PARALLEL SEARCH WITH PARTIAL RESULTS (FR-05, FR-14, NFR-03, NFR-04)

#### 5.7.3.1 Development Approach

Every comparison endpoint returns `202 Accepted` with a job identifier at once and runs the comparison as a background task. The four marketplace searches run concurrently with `asyncio.gather`, each under its own 20-second limit; whenever one finishes, its listings are scored and costed and the whole ranking is republished on the job. A timeout, a failure or a verification check only marks that marketplace's status and adds a warning. The client polls the job every second, so results appear as soon as the first marketplace answers.

#### 5.7.3.2 Code Development

```python caption="Code 5.15: One marketplace's search inside a comparison (backend/app/services/comparison.py)"
async def search_one(platform: Platform, adapter: PlatformAdapter) -> None:
    status = job.platforms[platform]
    status.state = PlatformState.RUNNING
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
        ...
    found = await self._evaluate(job, source, listings[: query.limit], source_image)
    candidates.extend(found)
    status.state = PlatformState.DONE
    status.result_count = len(found)
    self._publish(job, candidates)        # partial results after every marketplace

await asyncio.gather(*(search_one(p, a) for p, a in self._adapters.items()))
```

```typescript caption="Code 5.16: Polling the comparison job every second (app/src/lib/useComparison.ts)"
const poll = async () => {
  try {
    const next = await getComparison(jobId);
    if (cancelled) return;
    failures = 0;
    setJob(next);
    if (next.state === 'completed' || next.state === 'failed') return;
  } catch (e) {
    const apiError = e instanceof ApiError ? e : new ApiError(String(e));
    if (apiError.status === 404 || ++failures > MAX_NETWORK_RETRIES) {
      setError(apiError.message);
      return;
    }
  }
  timer = setTimeout(poll, POLL_MS);   // POLL_MS = 1000
};
```

### 5.7.4 DEDUPLICATION AND RANKING (FR-11, FR-16)

#### 5.7.4.1 Development Approach

Before ranking, listings with the same platform and product identifier, or the same URL, are counted once; the shopper's own listing comes first so it wins over its own search hit. At most three listings are kept per marketplace, chosen by match confidence, and the remainder are ranked by tier and true total as shown in Code 5.3.

### 5.7.5 OPENING THE MARKETPLACE LISTING (FR-13)

#### 5.7.5.1 Development Approach

On Android, Pricee asks the system to open the product URL in each of the marketplace's app packages in turn (declared in the Android manifest's `queries` element, which Android 11 and later require); if no app accepts it, the listing opens in a Chrome Custom Tab. On the web a new tab opens, and mobile browsers pass it to the marketplace app through App Links.

#### 5.7.5.2 Code Development

```typescript caption="Code 5.17: Opening a listing in the marketplace app, or else an in-app browser tab (app/src/lib/openListing.ts)"
export async function openListing(platform: PlatformId, url: string): Promise<void> {
  if (Platform.OS === 'web') {
    window.open(url, '_blank', 'noopener,noreferrer');
    return;
  }
  if (Platform.OS === 'android') {
    for (const packageName of PLATFORMS[platform].androidPackages) {
      try {
        await IntentLauncher.startActivityAsync('android.intent.action.VIEW', { data: url, packageName });
        return;
      } catch {
        // app not installed (or refused the link): try the next package, then the browser
      }
    }
  }
  await WebBrowser.openBrowserAsync(url);
}
```

### 5.7.6 PRIVACY AND REMOTE ACCESS (NFR-05, NFR-06)

#### 5.7.6.1 Development Approach

Pricee has no accounts. Recent searches, the watchlist, the shopper's vouchers, the server address and the theme are kept in the device's local storage. Uploaded photos stay in memory for their comparison only. When the backend is reachable through the tunnel, every API request must carry the access key; requests made directly on the PC (the local web app) are exempt, while tunnelled requests, which Cloudflare marks with its own headers, are not. The key is compared in constant time.

#### 5.7.6.2 Code Development

```python caption="Code 5.18: Access-key check for requests from outside the PC (backend/app/api/access.py)"
LOOPBACK = {"127.0.0.1", "::1", "localhost"}
TUNNEL_HEADERS = ("cf-connecting-ip", "cf-ray", "x-forwarded-for")

def is_direct_local(request: Request) -> bool:
    host = request.client.host if request.client else ""
    return host in LOOPBACK and not any(h in request.headers for h in TUNNEL_HEADERS)

async def check(request: Request, call_next: CallNext) -> Response:
    if not key or request.method == "OPTIONS" or not request.url.path.startswith("/api"):
        return await call_next(request)
    supplied = request.headers.get(HEADER, "")
    if is_direct_local(request) or hmac.compare_digest(supplied.encode(), key.encode()):
        return await call_next(request)
    return JSONResponse({"detail": MESSAGE}, status_code=401)
```

## 5.8 CHANGES FROM THE PROPOSAL

Chapters 1 to 3 are presented as they were submitted. Table 5.3 records where the final system departs from them and why. Each change was a response to evidence gathered while building and testing, and none reduces the five objectives.

| Change | Reason | Impact |
|---|---|---|
| TikTok Shop removed (5 → 4 marketplaces) | TikTok Shop Malaysia has no product search on the web (tiktok.com search returns videos) and its shop pages are behind a CAPTCHA; product search is available only to sellers through the Partner API | Survey users of TikTok Shop (40.4%) are not served; the adapter contract allows it to be added if API access is granted |
| React PWA → Expo (React Native) for web and Android | 51.1% of respondents preferred a mobile app; Expo gives a real Android app (camera, marketplace-app intents) and the web app from one code base | Android and web share all screens and logic; iOS was not built |
| Official APIs → public-data connectors in a logged-in Chrome | The feasibility study found the APIs serve sellers' own shops or partners, not a buyer's marketplace-wide view (Shopee, 2026b; Lazada, 2024b; Taobao Open Platform, 2026; TikTok Shop, 2026b); no API keys were available | Needs a logged-in Chrome for Shopee and Taobao and polite pacing (Section 5.6) |
| Proxy rotation → per-marketplace governor | Rotating proxies to evade limits would be inappropriate; pacing like one shopper and pausing on checks respects the marketplaces | Slower bursts, but no verification checks in the evaluation session |
| Pinecone → local FAISS index | The prototype runs on one PC; a managed service added cost without benefit at this scale | Index held locally (1,680 listings at the time of writing) |
| CLIP-only photo search → Google Cloud Vision first | An index filled from earlier searches rarely contains a new product; Web Detection names exact models | Needs an API key (free tier, capped at 900 a month); CLIP and FAISS remain as fallbacks |
| Rules and tiers added to the 40/30/20/10 score | Sibling models (A1688 vs A1685) and sizes (10,000 vs 20,000 mAh) were confused by embeddings | F1 +0.08 (cross-validated); only strong matches are recommended |
| 200 planned evaluation pairs → 173 labelled pairs | 174 pairs were built from 36 queries; one was marked "unsure" and excluded | Evaluation is slightly smaller than planned (Section 6.2.1) |
| Name search, compare, watchlist, recent searches, own vouchers, trust and delivery filters added | Testing showed shoppers often start from a name, and the survey asked for saved comparisons and voucher accuracy | Delivered on the device without accounts, keeping the MVP's privacy boundary |
{widths=1.8,2.6,1.9}
Table: Table 5.3: Changes from the proposal and their reasons

## 5.9 SUMMARY

This chapter described the development of Pricee: the tools and configuration (Section 5.2), the four unique parts of the system with their code and advantages (Sections 5.3 to 5.6), the remaining requirements from link parsing to remote access (Section 5.7) and the changes from the proposal (Section 5.8). In a nutshell, the system combines pre-trained vision and language models with simple, explainable rules to recognise the same product, prices every listing exactly in ringgit, names photos with Google Cloud Vision, and retrieves marketplace data politely and resiliently behind a common adapter contract. Chapter 6 tests whether these parts work as intended.
