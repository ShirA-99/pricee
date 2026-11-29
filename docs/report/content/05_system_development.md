# CHAPTER 5: SYSTEM DEVELOPMENT

## 5.1 OVERVIEW

This chapter describes how Pricee was developed. Section 5.2 lists the tools and the configuration needed to run the system. Sections 5.3 to 5.6 present four parts that make Pricee unique, each with its development approach, the code that realises it and the advantages of the approach: multi-modal AI matching, the landed-cost engine, photo identification, and polite, resilient retrieval from the marketplaces. Section 5.7 then walks through the remaining system requirements, including the features of version 2.0 (the TikTok Shop connector, the "too cheap" warning, the basket, the interface languages and Share to Pricee). Section 5.8 presents the fifth unique part, review insights and buying advice grounded in rules, Section 5.9 records how and why the implementation departed from the proposal, and Section 5.10 summarises the chapter.

Development followed the Agile approach of Section 1.4: each increment (backend core, marketplace connectors, AI matcher and photo search, evaluation, client, refinements from testing, then the version 2.0 features) was working and tested before the next began. The code is kept in one Git repository (https://github.com/ShirA-99/pricee) with a continuous-integration workflow that lints, type-checks and tests every push. Diagram 5.1 and Diagram 5.2 update the class and sequence diagrams of Chapter 3 (Diagrams 3.4 and 3.5) to the system as built: five marketplace adapters wrapped by a cache and a governor, an asynchronous job that the client polls, and the enrichment step that follows the ranking.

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
| AI models | sentence-transformers 6.3.0 (all-MiniLM-L6-v2, clip-ViT-B-32), transformers 5.23.0 (Helsinki-NLP/opus-mt-zh-en, Qwen/Qwen2.5-1.5B-Instruct), PyTorch 2.15.0 (CPU) | Title and image embeddings, Chinese-to-English translation, local rewording of buying advice |
| Language model API (optional) | Anthropic Python SDK 2.14.0 (Claude, model `claude-opus-5-5`) | Rewording buying advice and review summaries when an API key is set |
| Vector search | faiss-cpu 1.16.0 | Nearest-neighbour search over product-image embeddings |
| Photo identification | Google Cloud Vision API (Web Detection) | Naming a product photo, Google Lens-style |
| Exchange rates | ExchangeRate-API open endpoint | CNY and USD to MYR, refreshed hourly |
| Client | Expo SDK 58, React Native 0.88.1, React 19.3.0, expo-router 58, TypeScript 6.0.3, react-native-svg 15.16.0, expo-localization 58.0.5, expo-share-intent 9.0.0 | One code base for the web and Android; logo, interface languages, Android share target |
| Build and delivery | EAS Build, EAS Update, Cloudflare quick tunnel | Android APK, over-the-air updates, phone access to the backend |
| Quality | pytest 9.2.0, Ruff 0.17.5, ESLint 9, `tsc --noEmit`, GitHub Actions | Tests, linting, type checking, continuous integration |
{widths=1.3,2.9,2.1}
Table: Table 5.1: Development tools and versions

### 5.2.2 BACKEND CONFIGURATION

The backend is installed in a Python virtual environment. The AI models are an optional extra (`pip install -e ".[ml,dev]"` with the CPU build of PyTorch, about 1 GB); without them the backend falls back to lexical matching and photo search is disabled. The three matching models (about 700 MB) download on first start, and the local advice writer, Qwen2.5-1.5B-Instruct (Qwen Team, 2024), about 3 GB more the first time it is used; Claude is used instead when `pip install -e ".[ai]"` has been run and an Anthropic API key is set. Every setting is read from environment variables with the prefix `PRICEE_`, or from `backend/.env`; Table 5.2 lists the ones that shape the system's behaviour.

| Setting | Default | Meaning |
|---|---|---|
| `MATCH_WEIGHTS__IMAGE / __TITLE / __SPECIFICATION / __BRAND_MODEL` | 0.40 / 0.30 / 0.20 / 0.10 | Component weights (Section 2.2.1) |
| `MATCH_THRESHOLD`, `STRONG_MATCH_THRESHOLD` | 0.50, 0.70 | Low/possible and possible/strong boundaries |
| `SST_RATE` | 0.08 | Prototype SST rate (configurable, FR-10) |
| `FX_CACHE_TTL_SECONDS` | 3600 | Exchange rates refreshed hourly |
| `SOURCE_TIMEOUT_SECONDS`, `ADAPTER_TIMEOUT_SECONDS` | 15, 20 | Time limits for reading the source product and for each marketplace search |
| `LISTING_CACHE_TTL_SECONDS`, `STALE_CACHE_SECONDS` | 3600, 86400 | Results reused for an hour, kept a day as a fallback |
| `POLITENESS_GAP_SECONDS` | Shopee 6, TikTok Shop 5, Taobao 4, Lazada 3, AliExpress 2 | Minimum gap between requests to each marketplace |
| `HOURLY_REQUEST_BUDGET` | 90 | Requests per marketplace per hour |
| `BROWSER_CDP_URL` | (empty) | Attach to the logged-in Pricee Chrome |
| `GOOGLE_VISION_API_KEY`, `GOOGLE_VISION_MONTHLY_LIMIT` | (empty), 900 | Photo identification and its monthly cap |
| `MAX_IMAGE_BYTES` | 5242880 | 5 MB upload limit (FR-02) |
| `ACCESS_KEY` | (empty) | Required for requests through the tunnel |
| `SUSPICIOUS_PRICE_RATIO` | 0.5 | "Too cheap" below this share of the strong matches' median total |
| `REVIEW_INSIGHTS_TOP`, `ENRICHMENT_TIMEOUT_SECONDS` | 3, 60 | Results whose reviews are read, and the time allowed for reading them |
| `ANTHROPIC_API_KEY`, `AI_MODEL`, `LOCAL_LLM_MODEL` | (empty), claude-opus-5-5, Qwen/Qwen2.5-1.5B-Instruct | Advice writers: Claude if a key is set, then the local model, else rules only |
{widths=2.6,1.6,2.1}
Table: Table 5.2: Main backend settings

### 5.2.3 MARKETPLACE BROWSER CONFIGURATION

Shopee, Taobao and TikTok Shop refuse automated and logged-out browsers with a login wall or a verification check (TikTok Shop's search asks for a login). Pricee therefore attaches to a normal Google Chrome that the operator starts with `scripts/start_chrome.py` (its own profile, with the debugging port bound to 127.0.0.1) and logs in to spare marketplace accounts. The backend connects to it through the Chrome DevTools Protocol when `PRICEE_BROWSER_CDP_URL=http://127.0.0.1:9222` is set; without it, the backend launches its own browser and searches only Lazada and AliExpress. Pricee never sees the passwords and never solves a verification check automatically.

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

- **Exact and verifiable.** Decimal arithmetic with per-component rounding gives totals that agree with an independent recalculation to the cent: all 177 ranked results of the live session matched (Section 6.2.2).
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

Web Detection names exact products from the photos that sellers and reviewers publish, which the local index and zero-shot labels cannot; the fallbacks keep photo search working without a key, offline from Google, or after the monthly cap. Offering alternatives turns a wrong guess into a one-tap correction (Figures 4.11 and 4.12), and matching against the photo itself prevents a wrong name from producing a confident recommendation. Photos are kept in memory only for the comparison and are sent to Google only to identify them.

## 5.6 UNIQUENESS OF SYSTEM 4: POLITE AND RESILIENT RETRIEVAL

### 5.6.1 DEVELOPMENT APPROACH

The technical feasibility study (Section 3.1.9) found that the official marketplace APIs serve sellers and affiliates rather than a buyer's marketplace-wide view, and recommended isolating each platform behind a `PlatformAdapter` so that its retrieval route could change without affecting the matcher or the cost engine (NFR-07). The final connectors read each marketplace's own public data in a real browser driven by Playwright (Microsoft, 2026): Shopee's `search_items` and product JSON, Lazada's catalogue JSON and product-page data, Taobao's search JSONP (prices in CNY), the data embedded in AliExpress search pages with the Malaysia region and ringgit prices, and the page data of the TikTok Shop Malaysia storefront at shop.tiktok.com (Section 5.7.7).

Reading public pages must not overload the marketplaces or look like an attack, so every adapter is wrapped twice:

- A **GovernedAdapter** makes Pricee behave like one considerate shopper per marketplace: one request at a time, a minimum gap lengthened at random (Shopee 6 s, TikTok Shop 5 s, Taobao 4 s, Lazada 3 s, AliExpress 2 s), and an hourly budget of 90 requests. Reading the shopper's own product goes ahead of searches, and reading reviews for the review insights comes last. When a marketplace shows a verification check or a login page, the governor pauses it for 10 minutes, doubling on repeated checks up to 2 hours; a check watcher brings that tab to the front of the Pricee Chrome, notices when a person has solved it, and resumes. Checks are never solved automatically and there are no rotating proxies.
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
        """Fetch the full listing behind a source link (Shopee, Lazada and TikTok Shop accept source links)."""
        raise NotImplementedError(f"{self.platform} links are not supported as a source.")

    async def get_reviews(self, listing: ProductListing) -> "ReviewSet":
        """A listing's rating breakdown and recent reviews (review insights). Optional per marketplace."""
        raise NotImplementedError(f"{self.platform} reviews are not supported.")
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

During the evaluation session of Section 6.2.3, the five marketplaces answered 59 of the 60 searches in 12 consecutive comparisons. The one verification check, from AliExpress, left that comparison running with the other four marketplaces, and AliExpress answered normally again for the following searches. The adapter contract kept the matcher, cost engine and interface unchanged while connectors were rewritten several times (for example the move to patchright), and the cache makes repeated searches instant and keeps a marketplace contributing, with an age label, while it is paused.

## 5.7 SYSTEM REQUIREMENTS

### 5.7.1 LINK INPUT AND SOURCE EXTRACTION (FR-01, FR-03)

#### 5.7.1.1 Development Approach

A link is checked against an allow-list of domains, short links are followed to the real product page first, and the product identifiers are extracted with regular expressions. Each rejection carries a message the shopper can act on. The marketplace's adapter then reads the full product (title, price, original price, vouchers, image, brand, specifications, shipping and trust fields) within 15 seconds.

#### 5.7.1.2 Code Development

```python caption="Code 5.13: Recognising Shopee, Lazada and TikTok Shop product links (backend/app/extraction/url_parser.py)"
SHORT_LINK_HOSTS = {"shp.ee", "s.shopee.com.my", "s.lazada.com.my", "c.lazada.com.my", "vt.tiktok.com",
                    "vm.tiktok.com"}
_SHOPEE_SLUG = re.compile(r"-i\.(\d+)\.(\d+)")          # shopee.com.my/Some-Name-i.<shop>.<item>
_SHOPEE_PRODUCT = re.compile(r"^/product/(\d+)/(\d+)")  # shopee.com.my/product/<shop>/<item>
_LAZADA_ITEM = re.compile(r"-i(\d+)(?:-s(\d+))?\.html")  # lazada.com.my/products/name-i<item>(-s<sku>).html
_TIKTOK_PRODUCT = re.compile(r"/(?:pdp(?:/[^/?#]+)?|view/product|product)/(\d{12,})")  # shop.tiktok.com/my/pdp/<slug>/<id>

def parse_source_url(url: str, allowed_domains: list[str]) -> ParsedSourceUrl:
    host, path = _split(url)
    if not any(_host_matches(host, d) for d in allowed_domains):
        raise InvalidSourceUrl(
            "Only Shopee Malaysia (shopee.com.my), Lazada Malaysia (lazada.com.my) and TikTok Shop "
            "(shop.tiktok.com) product links are supported.")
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

Every comparison endpoint returns `202 Accepted` with a job identifier at once and runs the comparison as a background task. The five marketplace searches run concurrently with `asyncio.gather`, each under its own 20-second limit; whenever one finishes, its listings are scored and costed and the whole ranking is republished on the job. A timeout, a failure or a verification check only marks that marketplace's status and adds a warning. The client polls the job every second, so results appear as soon as the first marketplace answers.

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

On Android, Pricee first checks whether one of the marketplace's apps is installed (the packages, for TikTok Shop `com.ss.android.ugc.trill` and `com.zhiliaoapp.musically`, are declared in the Android manifest's `queries` element, which Android 11 and later require). If one is, the product URL is opened as a new task, so the marketplace app comes to the front as an app of its own rather than inside Pricee; because Shopee, Lazada, TikTok and AliExpress verify their web domains for their apps (App Links), Android hands the link straight to the installed app. Otherwise, and for Taobao, whose links are not verified, the listing opens in a Chrome Custom Tab. Testing on a phone showed why the new task matters: the first version named the app's package, which the intent library ignores without a screen name, and launched the link for a result, so the app opened inside Pricee's task (Section 6.3.3). On the web a new tab opens, and mobile browsers pass it to the marketplace app through App Links.

#### 5.7.5.2 Code Development

```typescript caption="Code 5.17: Opening a listing in the marketplace app as its own app, or else an in-app browser tab (app/src/lib/openListing.ts)"
const FLAG_ACTIVITY_NEW_TASK = 0x10000000;

async function appInstalled(packages: string[]): Promise<boolean> {
  for (const packageName of packages) {
    try {
      await IntentLauncher.getApplicationIconAsync(packageName);   // throws if not installed
      return true;
    } catch {
      // try the next package
    }
  }
  return false;
}

export async function openListing(platform: PlatformId, url: string): Promise<void> {
  if (Platform.OS === 'web') {
    window.open(url, '_blank', 'noopener,noreferrer');
    return;
  }
  if (Platform.OS === 'android' && (await appInstalled(PLATFORMS[platform].androidPackages))) {
    try {   // a new task, routed by App Links to the marketplace app
      await IntentLauncher.startActivityAsync('android.intent.action.VIEW',
        { data: url, flags: FLAG_ACTIVITY_NEW_TASK });
      return;
    } catch {
      // nothing could open the link: fall back to the in-app browser tab
    }
  }
  await WebBrowser.openBrowserAsync(url);
}
```

### 5.7.6 PRIVACY AND REMOTE ACCESS (NFR-05, NFR-06)

#### 5.7.6.1 Development Approach

Pricee has no accounts. Recent searches, the watchlist, the basket, the shopper's vouchers, the server address, the theme and the language are kept in the device's local storage. Review insights and buying advice use only public listing and review data; when Claude rewords them, only those public facts and three review snippets of at most 120 characters are sent. Uploaded photos stay in memory for their comparison only. When the backend is reachable through the tunnel, every API request must carry the access key; requests made directly on the PC (the local web app) are exempt, while tunnelled requests, which Cloudflare marks with its own headers, are not. The key is compared in constant time.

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

### 5.7.7 TIKTOK SHOP CONNECTOR (FR-01, FR-05)

#### 5.7.7.1 Development Approach

TikTok Shop was dropped from the first release because tiktok.com search in Malaysia returns only videos (Section 5.9). Its web storefront, shop.tiktok.com (TikTok Shop, 2026c), was examined again for version 2.0 in the logged-in Pricee Chrome: its search page (`/my/s?q=…`, which asks for a login) and its product pages (`/my/pdp/<name>/<id>`) render from a JSON document embedded in the page, `__MODERN_ROUTER_DATA__`, which holds the same product cards and product details that the page displays. The connector opens the page in the attached Chrome, reads that JSON once it is present (checking every 0.5 s for up to 12 s, with one reload), and parses the search component (`feed_list_search_word`) or the product component (`product_info`): title, price, original price, shipping fee, delivery days, rating and review count, units sold, shop and brand. A verification check is recognised only by a login or verification address or a visible check dialog, because every page loads the check script in the background; checks are left to the person at the Pricee Chrome, as for the other marketplaces.

One pricing detail needed a rule. Some product cards show a first-order price for new customers at 90% or more off (for example RM1.44 for a RM100 product). Like AliExpress's new-user deals, such a price is not available to every shopper, so the connector uses the normal one-unit price instead (Code 5.20). TikTok links shared from the app are short links (`vt.tiktok.com`), which are followed to the product page before the identifier is read. Shipping that a card does not state is estimated with the domestic rate used for Shopee and Lazada.

#### 5.7.7.2 Code Development

```python caption="Code 5.19: Reading a TikTok Shop page's own data in the Pricee Chrome (backend/app/adapters/tiktok.py)"
async def _state(self, url: str) -> dict[str, Any]:
    async with self._browser.page("tiktok") as page:
        await page.goto(url, wait_until="domcontentloaded", referer=HOME_URL)
        raw = await self._read_state(page)
        if not raw:  # a slow first load: one reload, as a shopper would
            await page.reload(wait_until="domcontentloaded")
            raw = await self._read_state(page)
        if not raw:
            raise AdapterError("TikTok Shop didn't load this page in time.")
    return json.loads(raw)

async def _read_state(self, page: Page) -> str | None:
    for _ in range(24):
        await self._raise_if_check(page)   # login/verify address or a visible check: pause, never solve
        raw = await evaluate_in_page(page, READ_STATE_JS)   # the page's __MODERN_ROUTER_DATA__ JSON
        if raw:
            return raw
        await page.wait_for_timeout(500)
    return None
```

```python caption="Code 5.20: TikTok Shop prices: new-customer prices at 90% off or more are not counted (backend/app/adapters/tiktok.py)"
NEW_CUSTOMER_DISCOUNT = Decimal("0.9")

for item in data.get("products") or []:
    info = item.get("product_price_info") or {}
    if info.get("currency_name", "MYR") != "MYR" or not item.get("product_id") or not item.get("title"):
        continue
    price = _money(info.get("sale_price_decimal"))
    if price is None or _discount(info) >= NEW_CUSTOMER_DISCOUNT:
        price = _money(info.get("single_product_price_decimal")) or price
```

### 5.7.8 "TOO CHEAP" WARNING (FR-11)

#### 5.7.8.1 Development Approach

A listing that matches strongly but costs a fraction of the others is more likely fake, used, a part or a different variant than a bargain. After matching and costing, the service takes the median true total of the strong matches; a listing below half of it (configurable) is flagged with a reason and loses its strong status, so it ranks with the possible matches and cannot be the Best Deal or enter the basket. The rule needs at least three strong matches, and it does nothing when more than a third of them would be flagged: testing showed that in that case the expensive "strong" matches are the odd ones (for example power banks matched by title to a search for chargers), not the cheap ones.

#### 5.7.8.2 Code Development

```python caption="Code 5.21: Flagging strong matches priced far below the others (backend/app/services/comparison.py)"
def _flag_too_cheap(self, candidates: list[_Candidate]) -> None:
    strong = [c.cost.total_myr for c in candidates if c.match.strong]
    if len(strong) < 3:
        return
    typical = statistics.median(strong)
    limit = typical * Decimal(str(self._settings.suspicious_price_ratio))
    flagged = [c for c in candidates
               if not c.is_source and not c.match.low_confidence and c.cost.total_myr < limit]
    if len(flagged) > len(strong) / 3:   # outliers are a minority
        return
    for c in flagged:
        c.match.price_warning = (f"Price far below the other matches (RM{c.cost.total_myr} vs typical "
                                 f"RM{typical:.2f}): it could be fake, used or a different variant")
        c.match.strong = False
```

### 5.7.9 BASKET

#### 5.7.9.1 Development Approach

The basket is computed on the device from the strong matches stored with each product, so it needs no new server endpoint and no account. The "cheapest overall" plan takes the cheapest option for every product; one plan per marketplace is added when that marketplace has an option for every product. Within a plan, products bought from the same seller on the same marketplace are one order, so only the highest of their shipping fees is paid; sellers without a name are never merged. Plans are sorted by total.

#### 5.7.9.2 Code Development

```typescript caption="Code 5.22: Planning the cheapest way to buy the whole basket (app/src/lib/basket.ts)"
export function planBasket(items: BasketItem[]): { plans: BasketPlan[]; unmatched: BasketItem[] } {
  const matched = items.filter((i) => i.options.length > 0);
  const unmatched = items.filter((i) => i.options.length === 0);
  if (!matched.length) return { plans: [], unmatched };
  const cheapest = (options: BasketOption[]) => options.reduce((a, b) => (b.totalSen < a.totalSen ? b : a));
  const plans = [plan('cheapest', 'cheapest', matched.map((item) => ({ item, option: cheapest(item.options) })))];
  for (const platform of new Set(matched.flatMap((i) => i.options.map((o) => o.platform)))) {
    const choices = matched.map((item) => {
      const here = item.options.filter((o) => o.platform === platform);
      return { item, option: here.length ? cheapest(here) : undefined };
    });
    if (choices.every((c) => c.option)) plans.push(plan(`platform:${platform}`, 'platform', choices, platform));
  }
  plans.sort((a, b) => a.totalSen - b.totalSen || (a.kind === 'cheapest' ? -1 : 1));
  return { plans, unmatched };
}
```

### 5.7.10 INTERFACE LANGUAGES

#### 5.7.10.1 Development Approach

The client uses the English text itself as the translation key, so a missing Malay or Chinese entry shows English rather than a blank. A small module keeps the current language (from the device locale through expo-localization, or the shopper's choice saved on the device), translates with placeholders such as `{n}`, and notifies subscribers when the language changes. Every component that reads the theme colours also subscribes to the language, so a change re-renders the page in place. The React Compiler was switched off because its automatic memoisation kept already-translated text from updating. Each API request carries an `Accept-Language` header, from which the backend chooses the language of the buying advice and review insights.

#### 5.7.10.2 Code Development

```typescript caption="Code 5.23: Translation with English keys and live switching (app/src/i18n/index.ts)"
export function t(text: string, vars?: Record<string, string | number>): string {
  const translated = DICTIONARIES[current][text] ?? text;   // English is the key and the fallback
  return vars ? translated.replace(/\{(\w+)\}/g, (_, k: string) => String(vars[k] ?? `{${k}}`)) : translated;
}

export function setLanguage(language: Language, persist = true): void {
  if (language === current) return;
  current = language;
  listeners.forEach((l) => l());
  if (persist) AsyncStorage.setItem(STORAGE_KEY, language).catch(() => {});
}

export function useLanguage(): Language {
  return useSyncExternalStore(subscribe, getLanguage, getLanguage);
}
```

### 5.7.11 SHARE TO PRICEE (ANDROID)

#### 5.7.11.1 Development Approach

The Android app registers as a share target for text and images through the expo-share-intent config plugin, which adds the intent filters to the generated manifest at build time (iOS is disabled). When something is shared to Pricee, the first link in the shared text is compared if it is a Shopee, Lazada or TikTok link; otherwise a shared image starts a photo search and other text a name search. Expo Router's native-intent hook sends the internal share link to the home screen instead of a "not found" page.

#### 5.7.11.2 Code Development

```typescript caption="Code 5.24: Starting a comparison from something shared to Pricee (app/src/components/ShareIntentHandler.native.tsx)"
const text = (shareIntent.text ?? '').trim();
const link = shareIntent.webUrl ?? text.match(LINK)?.[0] ?? null;
const image = shareIntent.files?.find((f) => f.mimeType?.startsWith('image/'));
if (link && looksLikeLink(link)) {
  const jobId = await compareLink(link);
  router.push({ pathname: '/results/[jobId]', params: { jobId, url: link } });
} else if (image) {
  await startPhotoComparison({ uri: image.path, name: image.fileName ?? 'shared-photo.jpg', mimeType: image.mimeType });
} else if (text.length >= 2) {
  const query = (shareIntent.meta?.title ?? text).slice(0, 150);
  const jobId = await compareText(query);
  router.push({ pathname: '/results/[jobId]', params: { jobId, q: query } });
}
```

## 5.8 UNIQUENESS OF SYSTEM 5: REVIEW INSIGHTS AND GROUNDED BUYING ADVICE

### 5.8.1 DEVELOPMENT APPROACH

Shoppers weigh reviews and delivery as well as price, but reading reviews on five marketplaces is slow. Version 2.0 adds an enrichment step that runs after the ranking is complete, so it never delays the comparison:

1. **Reviews.** For the top three results, each marketplace's connector reads the product page and captures the review data the page itself requests while the shopper would scroll: Shopee's ratings API, Lazada's and AliExpress's review lists, and TikTok Shop's product data; Taobao gives the rating only. This runs through the governor at the lowest priority, one marketplace page at a time, and is cached for 24 hours.
2. **Rules decide the facts.** A rule-based writer turns the ranking and the reviews into the advice and the insights: the recommended listing and why, the saving against the shopper's link, a faster or better-rated alternative and its extra cost, estimated shipping to check, listings flagged too cheap, the star distribution, the share of positive recent reviews, and the aspects buyers praise or complain about, found with keyword lists in English, Malay and Chinese. The text is written in the shopper's language from templates, and is shown at once.
3. **A language model only rewords.** If a writer is available, the facts and three short review snippets are sent to it with a fixed JSON schema and a system prompt that forbids new facts. Claude is used when an Anthropic API key is set (structured output, low effort (Anthropic, 2026), with the API's server-side fallback on a policy decline); otherwise Qwen2.5-1.5B-Instruct (Qwen Team, 2024) runs locally on the CPU with greedy decoding and at most 256 new tokens. A reply is accepted only if **every number in it appears in the facts** (the grounding check, Code 5.25), and a review summary is reworded only when at least three review texts exist. Any refusal, timeout, malformed reply or failed check leaves the rule text in place, and each text records who wrote it, which the interface shows.

This order (rules, then optional rewording, then a check) was chosen after testing the local model alone: asked to summarise reviews freely, Qwen2.5-1.5B invented review content for a product with only two reviews. Restricting it to rewording supplied facts, and rejecting any number it did not receive, removed that failure.

### 5.8.2 CODE DEVELOPMENT

```python caption="Code 5.25: Rewording is kept only when it is grounded in the facts (backend/app/ai/__init__.py)"
def grounded(text: str, facts: str) -> bool:
    """True when every number in `text` also appears in `facts`: the writers may reword, not invent figures."""
    known = {n.replace(",", "") for n in _NUMBER.findall(facts)}
    return all(n.replace(",", "") in known for n in _NUMBER.findall(text))

for writer in self._writers:                      # Claude (if a key is set), then the local Qwen model
    try:
        async with asyncio.timeout(self._timeout):
            reply = await writer.write(prompt)
    except Exception:
        reply = None
    if not reply:
        continue
    advice_facts = " ".join([advice.headline, *advice.points])
    headline = reply["headline"].strip()
    points = [p.strip() for p in reply.get("points", []) if isinstance(p, str) and p.strip()][:3]
    if headline and grounded(headline, advice_facts) and all(grounded(p, advice_facts) for p in points):
        advice = advice.model_copy(update={"source": writer.name, "headline": headline,
                                           "points": points or advice.points})
```

```python caption="Code 5.26: The optional Claude writer: structured output, low effort, refusals fall back to the rules (backend/app/ai/writers.py)"
response = await self._client.beta.messages.create(
    model=self._model,                                  # claude-opus-5-5 by default
    max_tokens=4000,
    betas=["server-side-fallback-2026-07-01"],
    fallbacks="default",          # on a policy decline the API re-runs the request on a fallback model
    system=SYSTEM,
    messages=[{"role": "user", "content": prompt}],
    output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
)
if response.stop_reason == "refusal":
    return None
text = next((b.text for b in response.content if b.type == "text"), "")
return parse_reply(text)
```

### 5.8.3 ADVANTAGES OF THE APPROACH

- **Cannot invent facts.** Prices, ratings, review counts and savings come from rules over observed data; a model's wording is discarded if it contains any number it was not given.
- **Works without cost or a network service.** With no API key the local model runs on the same PC, and without either the rule text is complete on its own. In testing, the rule-based advice appeared about six seconds after the ranking and Qwen's rewording after about 80 seconds (Section 6.2.3).
- **Honest about authorship.** Each card states whether its wording came from Pricee's rules, Qwen or Claude.
- **Multilingual.** The same facts are written in English, Malay or Chinese.
- **Limitation.** Qwen2.5-1.5B mostly restates the rule text with small changes in wording, so its benefit over the rules is small; its value is as a free fallback. Claude was tested only through the writer interface with stand-in replies, because no API key was available.

## 5.9 CHANGES FROM THE PROPOSAL

Chapters 1 to 3 are presented as they were submitted. Table 5.3 records where the final system departs from them and why. Each change was a response to evidence gathered while building and testing, and none reduces the five objectives.

| Change | Reason | Impact |
|---|---|---|
| TikTok Shop dropped in version 1.0, re-added in version 2.0 | tiktok.com search in Malaysia returns only videos and the Partner API serves sellers; version 2.0 reads the TikTok Shop web storefront (shop.tiktok.com) in the logged-in Chrome instead | All five planned marketplaces are compared; TikTok Shop needs a logged-in account and is paced like the others (Section 5.7.7) |
| React PWA → Expo (React Native) for web and Android | 51.1% of respondents preferred a mobile app; Expo gives a real Android app (camera, marketplace-app intents) and the web app from one code base | Android and web share all screens and logic; iOS was not built |
| Official APIs → public-data connectors in a logged-in Chrome | The feasibility study found the APIs serve sellers' own shops or partners, not a buyer's marketplace-wide view (Shopee, 2026b; Lazada, 2024b; Taobao Open Platform, 2026; TikTok Shop, 2026b); no API keys were available | Needs a logged-in Chrome for Shopee and Taobao and polite pacing (Section 5.6) |
| Proxy rotation → per-marketplace governor | Rotating proxies to evade limits would be inappropriate; pacing like one shopper and pausing on checks respects the marketplaces | Slower bursts; one verification check in 60 marketplace searches in the evaluation session |
| Pinecone → local FAISS index | The prototype runs on one PC; a managed service added cost without benefit at this scale | Index held locally (1,680 listings at the time of writing) |
| CLIP-only photo search → Google Cloud Vision first | An index filled from earlier searches rarely contains a new product; Web Detection names exact models | Needs an API key (free tier, capped at 900 a month); CLIP and FAISS remain as fallbacks |
| Rules and tiers added to the 40/30/20/10 score | Sibling models (A1688 vs A1685) and sizes (10,000 vs 20,000 mAh) were confused by embeddings | F1 +0.08 (cross-validated); only strong matches are recommended |
| 200 planned evaluation pairs → 173 labelled pairs | 174 pairs were built from 36 queries; one was marked "unsure" and excluded | Evaluation is slightly smaller than planned (Section 6.2.1) |
| Name search, compare, watchlist, recent searches, own vouchers, trust and delivery filters added | Testing showed shoppers often start from a name, and the survey asked for saved comparisons and voucher accuracy | Delivered on the device without accounts, keeping the MVP's privacy boundary |
| Version 2.0: review insights, buying advice, "too cheap" warning, basket, Bahasa Melayu and Chinese, Share to Pricee, new logo | Price alone did not answer "which should I buy?"; very cheap strong matches were a risk; shoppers buy several items and read several languages; most shop inside marketplace apps | Rules decide every fact and language models only reword them (Section 5.8); the basket and languages need no account; an optional Claude key adds API cost |
{widths=1.8,2.6,1.9}
Table: Table 5.3: Changes from the proposal and their reasons

## 5.10 SUMMARY

This chapter described the development of Pricee: the tools and configuration (Section 5.2), five unique parts of the system with their code and advantages (Sections 5.3 to 5.6 and 5.8), the remaining requirements from link parsing to the version 2.0 features (Section 5.7) and the changes from the proposal (Section 5.9). In a nutshell, the system combines pre-trained vision and language models with simple, explainable rules to recognise the same product, prices every listing exactly in ringgit, names photos with Google Cloud Vision, retrieves data from five marketplaces politely and resiliently behind a common adapter contract, and explains its recommendation with review insights and advice whose facts are always decided by rules. Chapter 6 tests whether these parts work as intended.
