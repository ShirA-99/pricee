# CHAPTER 4: SYSTEM DESIGN

## 4.1 OVERVIEW

Chapter 3 specified the Pricee MVP through primary and secondary fact-finding, a Software Requirements Specification (FR-01 to FR-16 and NFR-01 to NFR-14) and five design diagrams. This chapter presents the final design of the system as it was built, including the second release (version 2.0) that added TikTok Shop and the features described in Sections 4.12 to 4.14, organised by user interface, as the faculty guideline recommends (Rosely and Maidin, 2024). Each interface is described in three parts: what it is for, the features and services it offers, and its strength or uniqueness compared with the existing systems reviewed in Chapter 2 (Google Shopping, iPrice and ShopBack).

Diagram 4.1 shows the architecture of the final system. Shoppers use one Expo application that is exported as a web application and built as an Android application. The client talks to a FastAPI backend running on the developer's PC, either directly or, from a phone on any network, through a Cloudflare quick tunnel protected by an access key. A comparison is a background job: the ComparisonService searches the five marketplaces (Shopee, Lazada, TikTok Shop, Taobao and AliExpress) in parallel through a retrieval chain of cache, politeness governor and connector, scores every listing with the multi-modal matcher, prices it with the landed-cost engine and republishes the ranking after each marketplace answers. Once the ranking is complete, an enrichment step reads the reviews of the top three results and writes buying advice, optionally reworded by a language model. The client polls the job once a second, and every two seconds while the enrichment is still running.

![Diagram 4.1: As-built architecture of Pricee](diagrams/as-built/pricee_architecture.png){width=6.2}

The design in Chapter 3 was followed closely, but implementation and testing changed it in a few places. Table 4.1 summarises how the final system differs from the Chapter 3 design; Section 5.9 explains the reasons in full.

| Design aspect | Chapter 3 design | Final system |
|---|---|---|
| Marketplaces searched | Shopee, Lazada, Taobao, AliExpress, TikTok Shop | All five; TikTok Shop is read from its Malaysian web storefront, shop.tiktok.com (Section 5.7.7) |
| Inputs | Shopee/Lazada link, product photo | Shopee, Lazada or **TikTok Shop** link, photo, **product name**, image link, a "Popular to compare" product, and links or photos **shared to Pricee** from other Android apps |
| Client | React progressive web app | Expo (React Native) app exported for the web and built for Android |
| Request flow | Single request and response | Background job with partial results, polled every second |
| Photo identification | CLIP search over a FAISS index | Google Cloud Vision Web Detection, then FAISS, then CLIP zero-shot labels |
| Matching | 40/30/20/10 weighted score | Same weights, plus model-code and size rules and three match tiers |
| Additions | (not in the MVP) | Side-by-side compare, watchlist with price history, recent searches, own vouchers, trust and delivery filters, a **basket** of several products, all stored on the device; **review insights and buying advice**; a **"too cheap" warning**; the interface in **Bahasa Melayu and Chinese** |
{widths=1.5,2.3,2.6}
Table: Table 4.1: Chapter 3 design compared with the final system

Table 4.2 traces every functional requirement of Table 3.3 to the interface that realises it, so the sections that follow can be read against the SRS.

| Requirement | Realised in | Section |
|---|---|---|
| FR-01 Shopee/Lazada link input (and TikTok Shop) | Search bar; link validation messages; Share to Pricee | 4.3, 4.11 |
| FR-02 Product image input (JPEG/PNG/WebP, 5 MB) | Search bar camera button, drag and drop, paste | 4.3, 4.5 |
| FR-03, FR-04 Source product and normalised search terms | Source card on the results page | 4.4, 4.5 |
| FR-05 Search every supported marketplace | Platform progress bars ("Compared 5 platforms") | 4.4 |
| FR-06, FR-07 Component scores and match confidence | Match badge, match tiers, "Why this match?" panel | 4.4 |
| FR-08 to FR-10 Price, discount, voucher, shipping, FX and SST | Cost breakdown panel, exchange-rate note | 4.4 |
| FR-11 Rank by true total and mark the Best Deal | Ranked cards and table, Best deal card, buying advice, "too cheap" warning | 4.4, 4.12 |
| FR-12 Show the evidence for each rank | Result cards, table view, Compare sheet | 4.4, 4.6 |
| FR-13 Link to the marketplace listing | "Buy on …" buttons (marketplace app on Android) | 4.4, 4.11 |
| FR-14 Partial results when a marketplace fails | Platform progress states, warnings, saved-results labels | 4.4 |
| FR-15 Mark estimated or unavailable values | "(est.)" shipping, "n/a" match components | 4.4 |
| FR-16 Remove duplicate listings | (backend ranking; one card per listing) | 4.4 |
{widths=2.6,2.8,0.8}
Table: Table 4.2: Traceability from functional requirements to interfaces

## 4.2 USER INTERFACE 1: HOME (STOREFRONT)

### 4.2.1 INTERFACE DESCRIPTION

The home page is the entry point on both the web and Android. It explains in one sentence what Pricee does ("Find the same product. Pay the lowest total.") and offers every way of starting a comparison without needing instructions, which responds to the survey finding that 66.0% of respondents expected to use Pricee without a tutorial (Section 3.1.6).

![Figure 4.1: Home page on a desktop browser](screens/home_desktop.png){width=6.2}

### 4.2.2 AVAILABLE FEATURES AND SERVICES

- **Header search bar**, present on every page (Section 4.3), with help, light/dark theme and settings buttons, and a category row (Electronics, Fashion, Household, Beauty).
- **Hero carousel** of three slides on the core value: true total cost, photo search, and shipping, SST and currency included. Each slide's button starts the matching action: "Paste a link" moves the cursor into the search bar, and the photo slide opens the photo picker.
- **Live savings panel** (wide screens): the latest savings found and each marketplace's status ("Live prices", "Not connected" or "Needs a check") read from `GET /api/health`.
- **Shop by category** tiles and **Popular to compare**: products Pricee has already seen (from the FAISS index metadata through `GET /api/featured`); tapping one starts a comparison immediately.
- **Biggest savings found** (`GET /api/deals`), a photo-search promotion, three "How it works" steps and a frequently-asked-questions accordion.

![Figure 4.2: Category tiles and "Popular to compare" on the home page](screens/home_sections.png){width=6.2}

### 4.2.3 STRENGTH AND UNIQUENESS

Unlike Google Shopping and iPrice, which start from a keyword search, the home page accepts the shopper's own link or photo and also lets an undecided shopper start from a product card. The marketplace status panel is honest about availability: if a marketplace is paused for a verification check the shopper sees it before searching. The layout is responsive (NFR-02): Figure 4.3 shows the same page at a 390-pixel phone width, where the navigation moves to a bottom tab bar.

![Figure 4.3: Phone-width layout: home, a comparison in progress, and the Best Deal with the sticky Buy bar](screens/phone_trio.png){width=6.2}

## 4.3 USER INTERFACE 2: SEARCH BAR AND INPUT METHODS

### 4.3.1 INTERFACE DESCRIPTION

A single search bar accepts the three kinds of input the survey asked about: a product link (FR-01), a product photo (FR-02) and, added during development, a product name. Detecting the kind of input automatically keeps the interface to one control, which supports the learnability result of Section 3.1.6 (70.2% expected learning Pricee to be straightforward).

![Figure 4.4: Search bar with a Shopee product link](screens/searchbar.png){width=6.2}

![Figure 4.5: A TikTok Shop product link compared across the five marketplaces](screens/tiktok_link.png){width=6.2}

### 4.3.2 AVAILABLE FEATURES AND SERVICES

- **Product name**: any text of 2 to 150 characters starts a name search (`POST /api/compare/text`).
- **Shopee, Lazada or TikTok Shop link**: recognised by the client and validated by the backend. Full product links, `shopee.com.my/product/<shop>/<item>` links, TikTok Shop product pages (`shop.tiktok.com/my/pdp/…`) and the short links `shp.ee`, `s.shopee.com.my`, `s.lazada.com.my`, `c.lazada.com.my`, `vt.tiktok.com` and `vm.tiktok.com` (the links the TikTok app shares) are accepted. Anything else is refused with a message explaining what to paste instead, for example "Only Shopee Malaysia (shopee.com.my), Lazada Malaysia (lazada.com.my) and TikTok Shop (shop.tiktok.com) product links are supported." Figure 4.5 shows a TikTok Shop product compared across all five marketplaces.
- **Photo**: the camera button opens the camera or the gallery on Android and a file chooser on the web. Only JPEG, PNG and WebP images of at most 5 MB are accepted. On the web a photo, a link or an image link can also be dragged onto the page or pasted with Ctrl+V; the bar then shows "Photo ready to search" (Figure 4.6).

![Figure 4.6: A photo chosen and ready to search](screens/photo_chosen.png){width=6.2}

### 4.3.3 STRENGTH AND UNIQUENESS

None of the three existing systems accepts a Shopee, Lazada or TikTok Shop link as a query, and only Google Lens accepts a photo, without a structured price comparison afterwards. Pricee accepts all three inputs in one place and sends them all into the same comparison pipeline, so the results page looks and works the same whichever input was used.

## 4.4 USER INTERFACE 3: COMPARISON RESULTS

### 4.4.1 INTERFACE DESCRIPTION

The results page is the core of the system. It answers the shopper's question ("where is this product cheapest once everything is paid?") and shows the evidence needed to trust the answer: which listings are really the same product, what each one costs in total, and which values were estimated. It realises FR-05 to FR-16.

![Figure 4.7: Results of a name search while the five marketplaces are compared](screens/results_top.png){width=6.2}

### 4.4.2 AVAILABLE FEATURES AND SERVICES

- **Source card**: what is being compared (the product from the link, the name typed, or the photo), with Refresh prices (bypasses the one-hour cache), Watch price and Share.
- **Platform progress**: one bar per marketplace that fills as its search runs and ends as "10 found", "No response within 20 s", "Saved results from 12 min ago" or "Needs a check". Results appear as soon as the first marketplace answers (FR-14, NFR-03).
- **Best deal card**: the cheapest **strong** match only, with its true total and a Buy button. When a cheaper listing exists that is only a *possible* match, the card warns "4 cheaper possible matches below: check it's the same model before buying" instead of headlining it. A strong match priced far below the others is flagged "Too cheap? Check it" and is not headlined either (Section 4.12). Beneath the card, **Buying advice** explains the recommendation (Section 4.12).
- **Cost breakdown** of the selected result: item price, discount, shop voucher, own voucher, price after discount, SST (8%), shipping to Malaysia (marked "estimated from rate tables" when the listing did not state it) and the true total in MYR, with the retrieval time (FR-08 to FR-10, FR-15, NFR-09).
- **Match tiers and filters**: All, Strong (confidence at least 0.70), Possible and Low (below 0.50), with counts. Refine chips filter by official store, 4 stars and above, ships from Malaysia and free shipping, and the list can be sorted by lowest true total, fastest delivery or top rated. Filters change what is shown but never the rank numbers.
- **Result cards** (Figure 4.8) with rank, photo, trust badges (Preferred, Shopee Mall, LazMall, Tmall, Choice), rating and units sold, ships-from location and delivery time, true total, match badge and **"Why this match?"**: four meters for photo (40), title (30), specifications (20) and brand/model (10), "n/a" where a component could not be computed, and the rule outcomes such as "Same model code: A1638" or "Different capacity: 10000 mAh vs 20000 mAh".
- **Table view** (Figure 4.9) with every cost component in columns, for shoppers who prefer to scan numbers.
- **Exchange-rate note** for foreign-currency listings ("Exchange rate used: 1 CNY = 0.6152 MYR, updated 27 Nov 2026, 08:02 am"), and **warnings** for any marketplace that could not be searched (Figure 4.10).

![Figure 4.8: Result cards with trust badges and an open "Why this match?" panel](screens/results_cards.png){width=6.2}

![Figure 4.9: Table view of the ranked results with every cost component](screens/results_table.png){width=6.2}

![Figure 4.10: Low matches from Taobao, the exchange-rate note and the My vouchers panel](screens/results_bottom.png){width=6.2}

### 4.4.3 STRENGTH AND UNIQUENESS

The results page ranks by the true landed cost in ringgit rather than by the displayed price, which none of the three existing systems does (Table 2.1). Every number in the ranking can be checked: the breakdown adds up to the total to the cent (verified in Section 6.2.2), estimated shipping is labelled, and the exchange rate and its time are shown. Ranking within match tiers means that a cheap but doubtful listing never becomes the recommendation, which addresses the accuracy concern raised by 87.2% of respondents who would recommend Pricee only "if it worked as described" (Section 3.1.5). Partial results keep the page useful when one marketplace is slow or asks for a verification check (NFR-04).

## 4.5 USER INTERFACE 4: PHOTO SEARCH

### 4.5.1 INTERFACE DESCRIPTION

Photo search implements Objective 4 (Section 1.2): the shopper photographs a product, or uses a photo from social media, and Pricee finds it on the marketplaces. The results page is the same as for the other inputs; only the source card differs.

### 4.5.2 AVAILABLE FEATURES AND SERVICES

- The photo is named by **Google Cloud Vision Web Detection**, the service behind Google Lens, when an API key is configured. Otherwise Pricee uses the nearest product in its own FAISS index of listings already seen, and failing that a CLIP zero-shot label such as "Anker power bank" (Section 5.5).
- The source card states how the photo was identified, for example "Identified by Google Cloud Vision as …", and offers up to three other names under **"Not right? Try:"**. Choosing one searches again with that name without calling Google again.
- Whatever names the photo, every candidate listing is still compared with the photo itself by CLIP (the 40% image component).
- The photo is kept in memory for that comparison only and is never stored (NFR-06).

Figure 4.11 shows a real case from testing. Cloud Vision named a photo of an Anker 25,000 mAh power bank "Best Smartphone 2022", taken from the title of a web page that used the photo. Because the photo did not resemble any smartphone listing, no result reached the strong tier and **no Best Deal was recommended**. The correct name was offered under "Not right? Try:", and choosing it (Figure 4.12) produced a strong match (76%) and a Best Deal of RM358.05 on AliExpress.

![Figure 4.11: Photo search where the identification was wrong: no strong match, so no Best Deal](screens/photo_results.png){width=6.2}

![Figure 4.12: The same photo after choosing "NEW Anker 165W Max Power Bank 25000mAh" under "Not right? Try:"](screens/photo_recovered.png){width=6.2}

### 4.5.3 STRENGTH AND UNIQUENESS

Google Lens identifies a product but leaves the shopper on a page of search results. Pricee turns the identification into a ranked landed-cost comparison across five marketplaces, and because it matches candidates against the photo itself, a wrong name produces "no strong match" rather than a confident wrong recommendation. The alternatives give the shopper a one-tap recovery.

## 4.6 USER INTERFACE 5: SIDE-BY-SIDE COMPARE

### 4.6.1 INTERFACE DESCRIPTION

Ticking "Compare" on up to three results opens a tray at the bottom of the page, and the tray opens a sheet that sets the listings side by side. It helps when the cheapest strong match is not obviously the best purchase, for example when another listing has faster delivery or a better-rated store.

![Figure 4.13: Three listings compared side by side; the best value in each row is marked](screens/compare_sheet.png){width=6.2}

### 4.6.2 AVAILABLE FEATURES AND SERVICES

The rows are true total, item after discounts, shipping, SST, delivery time, ships from, rating, units sold, store type and match. The best value in each row is highlighted with an icon as well as colour, and each column has its own Buy button.

### 4.6.3 STRENGTH AND UNIQUENESS

The sheet keeps the landed-cost view while adding the trust and delivery factors that survey respondents also weighed (product variety, vouchers and lowest price were the top reasons for choosing a platform, Section 3.1.3). Marking with icons as well as colour supports NFR-11.

## 4.7 USER INTERFACE 6: MY VOUCHERS

### 4.7.1 INTERFACE DESCRIPTION

Pricee can only see public discounts and shop vouchers (Section 1.3.4). The My vouchers panel lets shoppers add vouchers from their own accounts, such as "RM10 off on Shopee", so that the ranking reflects what they will really pay.

![Figure 4.14: The My vouchers panel next to the ranked results](screens/vouchers.png){width=6.2}

### 4.7.2 AVAILABLE FEATURES AND SERVICES

An amount in ringgit can be entered for each marketplace. It is subtracted before SST, exactly as the backend treats public shop vouchers, SST is recomputed, and the results are re-ranked at once with the same tier rule (Section 5.4). The amounts are saved on the device only.

### 4.7.3 STRENGTH AND UNIQUENESS

This resolves the limitation identified in the proposal (voucher accuracy) without asking for marketplace passwords, which the security requirement forbids (NFR-05).

## 4.8 USER INTERFACE 7: RECENT SEARCHES AND WATCHLIST

### 4.8.1 INTERFACE DESCRIPTION

The Recent page has two tabs. **Recent** keeps the last 20 comparisons with their best deal and the saving against the shopper's own link. **Watching** keeps products the shopper wants to follow; each "Check again" runs a fresh comparison and adds the best total to a price-history chart.

![Figure 4.15: Recent searches, saved on the device only](screens/recent.png){width=6.2}

![Figure 4.16: A watched product with its best current total](screens/watchlist.png){width=6.2}

### 4.8.2 AVAILABLE FEATURES AND SERVICES

Compare again, remove and clear all on the Recent tab; check again, a column chart of up to 60 price points, "Best now" with the change since the last check, a "Lowest in 30 days" tag and stop watching on the Watching tab. Everything is stored in the browser's or phone's local storage (up to 20 searches and 30 watched products) and the page says so: "Saved on this device only. No account needed."

### 4.8.3 STRENGTH AND UNIQUENESS

The MVP in Chapter 3 deferred history and saved items because they would require accounts and personal data (Table 3.6). Keeping them on the device delivers the convenience (27.7% of respondents wanted saved comparisons) without accounts, which keeps the privacy requirement (NFR-06).

## 4.9 USER INTERFACE 8: HOW IT WORKS

### 4.9.1 INTERFACE DESCRIPTION

The How it works page explains, in plain language, how Pricee reaches its ranking, for shoppers who want to understand the result before trusting it.

![Figure 4.17: The true-total formula with a worked Taobao example](screens/about_formula.png){width=6.2}

### 4.9.2 AVAILABLE FEATURES AND SERVICES

Four steps (start with a link or photo, search five marketplaces, match the same product, rank by true total); the true-total formula with a worked example (RM368.12 − RM19.56 + SST RM27.88 + shipping RM45.00 = RM421.44); the three match tiers and the measured accuracy (Figure 4.18); where each marketplace's prices come from, with its live connection status; photo privacy; limitations; and the FAQ.

![Figure 4.18: Match tiers, the measured matching accuracy and the source of each marketplace's prices](screens/about_tiers.png){width=6.2}

### 4.9.3 STRENGTH AND UNIQUENESS

Publishing the method and its measured accuracy (precision 0.73, recall 0.75, F1 0.74) in the application itself supports the transparency requirement (NFR-09) and the informed-decision benefit that 72.3% of respondents expected (Section 3.1.5).

## 4.10 USER INTERFACE 9: SETTINGS

### 4.10.1 INTERFACE DESCRIPTION

The Settings page connects the app to a Pricee server and sets the appearance and the language. On the web it normally needs no change; on Android it is where the shopper enters the tunnel address.

![Figure 4.19: Settings after a successful connection test, with each marketplace ready](screens/settings_tested.png){width=6.2}

### 4.10.2 AVAILABLE FEATURES AND SERVICES

- **Pricee server**: the server address (validated), the access key (shown or hidden), Test connection (8-second timeout), Save and Use default. After a successful test each marketplace is listed as "Ready" or "Needs a quick check in the Pricee Chrome", with a Resume button that asks the backend to check again (`POST /api/platforms/{platform}/resume`).
- **Appearance**: System, Light or Dark.
- **Language**: English, Bahasa Melayu or 中文 (Section 4.14).

### 4.10.3 STRENGTH AND UNIQUENESS

Because the backend runs on a PC, the phone needs a way to reach it on any network; the access key keeps that tunnel private (NFR-05, Section 5.7.6). The per-marketplace status turns an operational problem (a verification check) into one clear instruction.

## 4.11 USER INTERFACE 10: ANDROID APPLICATION

### 4.11.1 INTERFACE DESCRIPTION

89.4% of respondents would use Pricee on a smartphone and 51.1% preferred a mobile application (Section 3.1.7). The Android application is built from the same code as the web application, so it offers every interface above, adapted to the phone.

![Figure 4.20: Pricee on an Android phone: a Lazada link compared across the five marketplaces, with the Best deal and buying advice](screens/android_phone.png){width=2.4}

### 4.11.2 AVAILABLE FEATURES AND SERVICES

- The camera button offers **Camera** or **Gallery** (the microphone permission is blocked because it is not used).
- A **sticky Buy bar** keeps the best deal and its Buy button on screen while scrolling (Figure 4.3), together with pull-to-refresh and the system share sheet.
- **Share to Pricee**: Pricee appears in Android's share sheet. Sharing a product from the Shopee, Lazada or TikTok app (or any text containing such a link) starts a link comparison, sharing other text starts a name search, and sharing a picture starts a photo search, without copying and pasting (Section 5.7.11).
- **Buy** opens the listing **in the marketplace's own app** when it is installed (Shopee, Lazada, TikTok, Taobao or AliExpress) through an Android intent, and otherwise in a Chrome Custom Tab inside Pricee (Section 5.7.5).
- New versions of screens and logic reach installed phones through EAS Update without reinstalling.

### 4.11.3 STRENGTH AND UNIQUENESS

Opening the product directly in the marketplace app means the shopper buys with their own account, vouchers and saved address, and Pricee never touches payment or login details. Sharing to Pricee works the other way round: the shopper finds a product in a marketplace app, as most respondents already do, and checks it against the other four marketplaces in two taps.

## 4.12 USER INTERFACE 11: BUYING ADVICE, REVIEW INSIGHTS AND THE "TOO CHEAP" WARNING

### 4.12.1 INTERFACE DESCRIPTION

A ranking answers "which is cheapest", but survey respondents also weighed ratings, seller reputation and delivery (Section 3.1.3), and a very low price is a common sign of a fake or a different variant. Version 2.0 therefore adds three things to the results page: a **Buying advice** card under the Best Deal, **Review insights** on the top three results, and a **"too cheap" warning** on strong matches priced far below the others.

![Figure 4.21: Buying advice under the Best Deal, with the source of its wording](screens/advice.png){width=6.2}

### 4.12.2 AVAILABLE FEATURES AND SERVICES

- **Buying advice** (Figure 4.21): a headline recommendation ("Buy from TikTok Shop: RM44.89 is the lowest true total among strong matches") and up to four points: the saving against the shopper's own link, a faster option and what it costs extra, the best-rated strong match, estimated shipping to check, and listings left out as too cheap. Every fact comes from the ranking and the reviews; the card says who wrote the wording: "Summary from Pricee's rules", "AI summary by Qwen, on the Pricee server" or "AI summary by Claude" (Section 5.8).
- **Review insights** (Figure 4.22) on the top three results: the rating and number of reviews, a five-to-one-star distribution bar, the share of recent reviews that are positive, and what buyers praise or complain about (for example quality, battery and charging, delivery, packaging), read from up to 20 recent reviews on the marketplace's own product page.
- **"Too cheap" warning**: when at least three strong matches exist, a listing whose true total is below half of their median is flagged "Too cheap? Check it", explained in the cost breakdown ("Price far below other matches: could be fake, used or a different variant") and never made the Best Deal or added to the basket.
- The rule-based advice appears about six seconds after the ranking; reworded advice replaces it when the language model finishes, and a skeleton shows while reviews are read.

![Figure 4.22: Review insights on a result card: rating, star distribution and what buyers mention](screens/review_insights.png){width=6.2}

### 4.12.3 STRENGTH AND UNIQUENESS

Google Shopping, iPrice and ShopBack list ratings but leave the shopper to read the reviews and weigh them against the price. Pricee summarises the reviews of the three best options and states the trade-off in one sentence, in the shopper's language. Because the facts are decided by rules and a language model may only reword them (any number not in the facts is rejected), the advice cannot invent a price, a rating or a review. The "too cheap" rule extends the match tiers' principle that a doubtful listing is shown but never recommended.

## 4.13 USER INTERFACE 12: BASKET

### 4.13.1 INTERFACE DESCRIPTION

Shoppers often buy several products at once, and the cheapest marketplace for each product is not always the cheapest way to buy them all once shipping is paid per order. The Basket page collects products from comparisons and works out the cheapest way to buy the whole basket.

![Figure 4.23: Basket of two products: the cheapest plan across marketplaces and the plans that use one marketplace](screens/basket.png){width=6.2}

### 4.13.2 AVAILABLE FEATURES AND SERVICES

- **Add to basket** on a comparison stores the product with its strong matches (never a listing flagged as too cheap).
- **Plans** (Figure 4.23): "Cheapest overall" takes the cheapest strong match for every product, possibly from several marketplaces; "Everything from …" plans buy every product on one marketplace, shown only for marketplaces with a strong match for each product. When two products come from the same seller, shipping is paid once and the saving is shown ("RM4.90 shipping saved (same seller)").
- Each plan shows its total, how much less it costs than the dearest plan, and a Buy button for every line. "Refresh all prices" re-runs the comparisons one at a time with a pause between them. Products with no strong match are listed and left out of the totals.
- The basket (up to 20 products) is saved on the device only.

### 4.13.3 STRENGTH AND UNIQUENESS

None of the reviewed systems compares a set of products across marketplaces; they compare one product at a time. The basket applies the same landed-cost totals to the shopper's whole order and shows whether splitting it across marketplaces is worth it.

## 4.14 USER INTERFACE 13: BAHASA MELAYU AND CHINESE

### 4.14.1 INTERFACE DESCRIPTION

Malaysian shoppers read Malay, English and Chinese, and Taobao already brings Chinese listings into the results. Version 2.0 offers the whole interface in English, Bahasa Melayu and Simplified Chinese.

![Figure 4.24: The home page in Bahasa Melayu](screens/home_ms.png){width=6.2}

![Figure 4.25: A comparison in Chinese, with the buying advice written in Chinese](screens/results_zh.png){width=6.2}

### 4.14.2 AVAILABLE FEATURES AND SERVICES

- The language follows the phone or browser on first use and can be changed under Settings; the change applies at once to the page on screen, without reloading or losing the place (Figure 4.24).
- Every screen, message, filter, table column and FAQ answer is translated. The language is sent with each request, so the buying advice and review insights are also written in it (Figure 4.25); listing titles stay as the seller wrote them.
- A missing translation falls back to English rather than to a blank.

### 4.14.3 STRENGTH AND UNIQUENESS

Offering the interface in the three languages most Malaysian shoppers read widens who can use Pricee comfortably, and because the advice writer works in the chosen language, each recommendation is explained in it too, not only the menus. The Malay and Chinese texts were drafted by the developer and are to be reviewed by native speakers before a public release.

## 4.15 SUMMARY

This chapter presented the final design of Pricee as thirteen interfaces and traced each functional requirement to the interface that realises it (Table 4.2). The design keeps the Chapter 3 structure of input, parallel retrieval, AI matching, landed cost and ranking across all five planned marketplaces, and adds what implementation and testing showed to be necessary: name search, a job-based flow with partial results, match tiers and a "too cheap" rule that protect the Best Deal, an explanation of every match, review insights and grounded buying advice, a basket, three interface languages and convenience features that need no account. Chapter 5 describes how these interfaces and their underlying services were developed.
