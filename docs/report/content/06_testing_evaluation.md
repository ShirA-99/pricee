# CHAPTER 6: TESTING AND EVALUATION

## 6.1 OVERVIEW

This chapter proves that Pricee works and measures how well. Section 6.2 evaluates the methods at the heart of the system: the accuracy of the AI product matcher on hand-labelled product pairs, the correctness of the landed-cost engine, the speed and scalability of a live comparison across the five marketplaces of version 2.0, and the review insights, buying advice and "too cheap" rule added in that version. Section 6.3 tests the system as a whole: a test plan that covers every functional and non-functional requirement, test design specifications that record the steps and actual results, the automated integration test suite, and the user acceptance test. The evidence files referred to here are kept in the project repository (`backend/eval/` and `docs/report/assets/live/`), so every figure can be reproduced.

## 6.2 TESTING AND EVALUATION OF THE METHODS

### 6.2.1 AI PRODUCT MATCHING

#### 6.2.1.1 Dataset and procedure

Objective 5 requires the matcher to be evaluated with precision, recall and F1 on manually verified product pairs (NFR-14). An evaluation set was built with `eval/build_pairs.py`: for 36 queries spread over the four categories (for example "anker power bank 10000mah", "cosrx snail mucin essence", "philips air fryer"), the top listing on one marketplace became the source and the other marketplaces were searched for it, keeping up to three candidates each. The raw, uncalibrated similarities of every pair were stored with the listings, so the pairs can be re-scored under any setting without the models.

The 174 pairs were then labelled by hand as *same product*, *different product* or *unsure* in a small labelling page (`eval/label.html`) that shows both listings' titles, photos, prices and specifications but **hides the model's scores**, so the labels could not be influenced by the system being evaluated. The result was 77 *same*, 96 *different* and 1 *unsure* pair; the unsure pair was excluded, leaving **173 labelled pairs** (electronics 62, beauty 42, household 39, fashion 30). The plan in Section 1.4.3 called for 200 pairs; the shortfall is discussed in Section 6.2.1.5.

A pair counts as predicted *same* when its confidence reaches the match threshold. With TP, FP, FN and TN the true and false positives and negatives:

**precision = TP / (TP + FP), recall = TP / (TP + FN), F1 = 2 × precision × recall / (precision + recall)**

Precision answers "when Pricee says it is the same product, how often is it right?", recall answers "of the real matches, how many did it find?", and F1 balances the two (Powers, 2011).

#### 6.2.1.2 Results of the final configuration

Table 6.1 shows the matcher as deployed: weights 40/30/20/10, the three rules, and threshold 0.50.

| Configuration | Precision | Recall | F1 | Accuracy | TP | FP | FN | TN |
|---|---|---|---|---|---|---|---|---|
| Weights 40/30/20/10 + rules, threshold 0.50 | 0.698 | 0.779 | 0.736 | 0.751 | 60 | 26 | 17 | 70 |
| Same, threshold 0.70 (the strong tier) | 0.787 | 0.481 | 0.597 | 0.711 | 37 | 10 | 40 | 86 |
{widths=2.4,0.65,0.6,0.5,0.7,0.35,0.35,0.35,0.35}
Table: Table 6.1: Matching results on 173 labelled pairs

Figure 6.1 shows how the threshold trades precision against recall. F1 peaks at 0.50, which is therefore the boundary between *low* and *possible* matches. At 0.70 precision rises to 0.787 but recall halves; this is why 0.70 is used for the **strong** tier only: the Best Deal is drawn from the high-precision side of the curve, while possible matches stay visible for the shopper to check.

![Figure 6.1: Precision, recall and F1 against the match-confidence threshold](charts/threshold_sweep.png){width=6.0}

#### 6.2.1.3 Ablation: which parts help

Each configuration in Table 6.2 was evaluated at its own best threshold, so the comparison is fair to the simpler alternatives.

| Configuration | Precision | Recall | F1 |
|---|---|---|---|
| Image only (CLIP) | 0.626 | 0.740 | 0.679 |
| Title only (MiniLM) | 0.625 | 0.844 | 0.718 |
| Title + image, 50/50 | 0.631 | 0.844 | 0.722 |
| Weighted 40/30/20/10, no rules | 0.606 | 0.818 | 0.696 |
| + model-code conflict rule | 0.641 | 0.766 | 0.698 |
| + model-code agreement rule | 0.607 | 0.844 | 0.707 |
| + size conflict rule | 0.670 | 0.792 | 0.726 |
| **Weighted 40/30/20/10 + all three rules** | **0.698** | **0.779** | **0.736** |
{widths=3.4,0.9,0.9,0.9}
Table: Table 6.2: Ablation of the matching components and rules

![Figure 6.2: F1 of each matching configuration](charts/ablation.png){width=6.0}

Three findings stand out. First, neither modality is enough alone: images miss products photographed differently, and titles over-match products with similar names (recall 0.844 but precision 0.625). Second, the weighted score without rules (0.696) is *lower* than title plus image, because the specification and brand components are often missing or noisy on marketplace listings. Third, the rules are what make the multi-modal score work: the size rule removes most false positives between sizes of the same product line (precision 0.606 → 0.670), and all three together give the best precision and F1 of any configuration. The rules fired often enough to matter: model codes agreed in 13 pairs and conflicted in 15, and stated sizes conflicted in 25.

#### 6.2.1.4 Generalisation: cross-validation

Choosing a threshold and calibration on the same pairs that are scored can flatter the result. A grid search over the image and title calibration bounds and the threshold was therefore run with **five-fold cross-validation** (Kohavi, 1995): settings are tuned on four-fifths of the pairs and scored on the held-out fifth, and the confusion counts are summed over the folds.

| Configuration | Precision | Recall | F1 | Accuracy |
|---|---|---|---|---|
| No rules, 5-fold cross-validated | 0.573 | 0.766 | 0.656 | 0.642 |
| **With rules, 5-fold cross-validated** | **0.725** | **0.753** | **0.739** | **0.763** |
| With rules, tuned on all pairs (optimistic) | 0.732 | 0.779 | 0.755 | 0.775 |
{widths=3.0,0.85,0.85,0.8,0.85}
Table: Table 6.3: Cross-validated matching results

The cross-validated F1 of **0.739** is the figure reported on the poster and in the application (rounded to 0.74), and the rules add **0.083** to it. It is almost the same as the untuned deployed configuration (0.736), which shows that the chosen settings are not over-fitted to these pairs. The tuned values (image bounds 0.6–0.9, title bounds 0.2–0.9, threshold 0.45) gave only a small further gain and were not adopted, because the optimistic figure (0.755) is not a reliable estimate. For comparison, the related studies of Section 2.2.1 reported a precision of 0.84 (Vandic, Van Dam and Frasincar, 2012) and an F1 of 0.87 (Chen et al., 2022) on curated benchmark data, whereas Pricee is evaluated on noisy live listings in two languages with no training at all.

#### 6.2.1.5 Results by category and platform, and error analysis

| Group | Pairs | Precision | Recall | F1 |
|---|---|---|---|---|
| Beauty | 42 | 0.783 | 0.857 | 0.818 |
| Electronics | 62 | 0.750 | 0.771 | 0.761 |
| Fashion | 30 | 0.500 | 0.889 | 0.640 |
| Household | 39 | 0.636 | 0.583 | 0.609 |
| Candidate from Lazada | 42 | 0.889 | 0.828 | 0.857 |
| Candidate from Taobao | 24 | 0.909 | 0.667 | 0.769 |
| Candidate from AliExpress | 107 | 0.542 | 0.788 | 0.642 |
{widths=2.4,0.8,1.0,0.9,0.8}
Table: Table 6.4: Matching results by category and by candidate platform

Table 6.4 locates the remaining errors.

- **Beauty and electronics** match best: their titles carry brand names, model codes and sizes (100 ml, 10,000 mAh), which the rules use.
- **Fashion** has high recall but precision of only 0.50. Clothing and shoes rarely have model codes, and many generic items look alike, which is the limitation anticipated in the proposal for generic products.
- **Household** has the lowest recall (0.583): the same appliance is often photographed in very different settings and named differently (for example by capacity in litres on one platform and by model on another).
- **AliExpress candidates** cause most false positives (precision 0.542). Many AliExpress listings are unbranded look-alikes of branded products, with similar photos and titles that copy the brand's keywords.

A further false positive observed during development shows the limits of the rules. A search for a "Logitech MX Master 3S" mouse once headlined an "MX Anywhere 3S" as a strong match (71%). Neither name contains a code the model-code pattern recognises (letters followed by three to five digits), the titles share most of their words, and the two mice look similar in product photos, so no rule fired. In the live session of Section 6.2.3 the same search correctly headlined an "MX Master 3S" (79%), but the case shows that product-line names without numeric codes remain a weakness; Section 7.5 proposes a remedy.

The evaluation also has limits of its own. It has 173 pairs instead of the planned 200, labelled by one person. No pair has a Shopee candidate, because Shopee required the logged-in browser that was set up after the pairs were built, so the Shopee figures rest on the connector tests and the live session rather than on this evaluation.

### 6.2.2 LANDED-COST ACCURACY

NFR-13 requires the landed cost to agree with a manual calculation to RM0.01. This was tested in two ways.

**Benchmark tests.** The automated tests compute fixed cases by hand and check the engine against them, including the worked example of the UI mock-up (Figure 3.37): item RM368.12, discount RM19.56, after discount RM348.56, SST RM27.88, shipping RM45.00, true total **RM421.44**; the Shopee row of the mock-up (RM810.12); a voucher whose minimum spend is not met; a voucher larger than the price; conversion before rounding; and a Taobao shipping estimate in CNY (RM15.91). All pass.

**Live recalculation.** Every one of the **177 ranked results** returned by the 12 live comparisons of Section 6.2.3 (36 each from Shopee, Lazada, TikTok Shop and Taobao, and 33 from AliExpress) was recalculated independently from its raw listing fields (price, original price, vouchers and their minimum spend, exchange rate, shipping) with the formula of Section 5.4.1, by `docs/report/landed_cost_check.py`, which does not use the backend's code. **All 177 agreed with the system to the cent.** Table 6.5 shows a sample of three listings from each marketplace, chosen to cover vouchers, large discounts, CNY conversion and both observed and estimated shipping.

| Platform | Currency, price (orig.) | Voucher | FX | Discount | After disc. | SST 8% | Shipping | Recalculated | System |
|---|---|---|---|---|---|---|---|---|---|
| Shopee | MYR 473.89 (799.00) | 47.39 | 1 | 325.11 | 426.50 | 34.12 | 4.90 est. | 465.52 | 465.52 |
| Shopee | MYR 219.00 (269.00) | 30.00 | 1 | 50.00 | 189.00 | 15.12 | 5.19 | 209.31 | 209.31 |
| Shopee | MYR 330.90 (661.80) | – | 1 | 330.90 | 330.90 | 26.47 | 4.90 est. | 362.27 | 362.27 |
| Lazada | MYR 215.25 (430.50) | – | 1 | 215.25 | 215.25 | 17.22 | 4.90 est. | 237.37 | 237.37 |
| Lazada | MYR 4,699.00 (4,899.00) | – | 1 | 200.00 | 4,699.00 | 375.92 | 4.90 est. | 5,079.82 | 5,079.82 |
| Lazada | MYR 434.00 (609.00) | – | 1 | 175.00 | 434.00 | 34.72 | 4.90 est. | 473.62 | 473.62 |
| TikTok Shop | MYR 101.51 (161.00) | – | 1 | 59.49 | 101.51 | 8.12 | 0.00 | 109.63 | 109.63 |
| TikTok Shop | MYR 337.05 (775.46) | – | 1 | 438.41 | 337.05 | 26.96 | 4.90 est. | 368.91 | 368.91 |
| TikTok Shop | MYR 639.00 (1,054.00) | – | 1 | 415.00 | 639.00 | 51.12 | 4.90 est. | 695.02 | 695.02 |
| Taobao | CNY 279.00 | – | 0.615195 | 0.00 | 171.64 | 13.73 | 15.69 est. | 201.06 | 201.06 |
| Taobao | CNY 329.00 | – | 0.615195 | 0.00 | 202.40 | 16.19 | 15.69 est. | 234.28 | 234.28 |
| Taobao | CNY 289.00 | – | 0.615195 | 0.00 | 177.79 | 14.22 | 15.69 est. | 207.70 | 207.70 |
| AliExpress | MYR 1,362.53 (3,356.62) | – | 1 | 1,994.09 | 1,362.53 | 109.00 | 0.00 | 1,471.53 | 1,471.53 |
| AliExpress | MYR 462.13 (757.59) | – | 1 | 295.46 | 462.13 | 36.97 | 8.00 est. | 507.10 | 507.10 |
| AliExpress | MYR 954.49 (1,908.98) | – | 1 | 954.49 | 954.49 | 76.36 | 0.00 | 1,030.85 | 1,030.85 |
{widths=0.75,1.15,0.5,0.6,0.6,0.65,0.55,0.65,0.6,0.55}
Table: Table 6.5: Landed-cost recalculation for a sample of live listings (amounts in RM unless stated)

The Taobao shipping of RM15.69 illustrates the estimate: a forwarder's first kilogram (RM12.00) plus CNY 6.00 of delivery inside China at 0.615195 (RM3.69). Agreement to the cent shows that the arithmetic is right; it does not show that the *inputs* are. Prototype shipping rates and the 8% SST rate are assumptions that must be checked against current published rates before real purchases (Section 7.4), which is why estimated values are labelled in the interface.

### 6.2.3 PERFORMANCE AND SCALABILITY

NFR-03 requires full or partial results within 30 seconds and visible progress within two. Performance was measured end to end through the API by `docs/report/live_session.py`, with the backend attached to the logged-in Chrome on the development PC (home broadband) on 28 November 2026, after TikTok Shop and the enrichment step were added. It ran 12 comparisons one after another, 40 seconds apart, **bypassing the cache** so that every marketplace was searched live: nine name searches covering the four categories, one Shopee link, one TikTok Shop link and one photo. For each it recorded when the first ranked result appeared, when the comparison completed, and when the review insights and buying advice were final (Section 5.8).

| Comparison | First result (s) | Completed (s) | Advice final (s) | Marketplaces answering | Best deal |
|---|---|---|---|---|---|
| Name: anker power bank 10000mah | 8.75 | 13.56 | 95.85 | 5 of 5 | TikTok Shop RM83.74 (72%) |
| Name: logitech mx master 3s mouse | 5.63 | 10.49 | 66.68 | 5 of 5 | TikTok Shop RM285.70 (79%) |
| Name: baseus 65w gan charger | 4.04 | 6.99 | 71.16 | 5 of 5 | Shopee RM86.60 (72%) |
| Name: crocs classic clog | 2.84 | 10.28 | 75.46 | 5 of 5 | Lazada RM217.77 (89%) |
| Name: casio f-91w watch | 4.37 | 9.84 | 72.01 | 5 of 5 | TikTok Shop RM44.86 (76%) |
| Name: philips air fryer | 1.86 | 6.62 | 84.85 | 5 of 5 | TikTok Shop RM237.10 (83%) |
| Name: lock&lock water bottle 1l | 2.35 | 6.95 | 89.17 | 5 of 5 | Shopee RM12.28 (96%) |
| Name: cosrx snail 96 mucin essence 100ml | 3.14 | 8.13 | 71.30 | 5 of 5 | TikTok Shop RM13.92 (100%); Shopee RM37.17 after the fix (Section 6.2.4) |
| Name: cetaphil gentle skin cleanser 500ml | 2.50 | 8.23 | 64.39 | 5 of 5 | Shopee RM23.15 (100%) |
| Shopee link (Anker Nano A1638) | 2.53 | 13.09 | 71.25 | 5 of 5 | AliExpress RM165.10 (70%) |
| TikTok Shop link (Anker Zolo 10,000 mAh) | 1.26 | 18.61 | 97.29 | 4 of 5 (AliExpress check) | Shopee RM106.96 (90%) |
| Photo (Anker 25,000 mAh) | 4.56 | 10.26 | 45.35 | 5 of 5 | none: no strong match (Section 4.5) |
| **Median** | **2.99** | **10.05** | **71.66** | **59 of 60** | |
{widths=1.9,0.7,0.75,0.7,1.0,1.65}
Table: Table 6.6: Live end-to-end comparison times

All 12 comparisons completed. The five marketplaces answered 59 of 60 searches; the exception was AliExpress, which asked for a verification check on the long Malay title of the TikTok Shop product. That comparison still completed with the other four marketplaces, labelled the AliExpress bar "Needs a check" and listed a warning (Figure 4.5), which is the partial-results behaviour required by NFR-04, and AliExpress answered normally again for other searches. The median comparison took **10.05 seconds** (range 6.62–18.61 s), well inside the 30-second requirement, and the first ranked results appeared after a median of 2.99 seconds. Adding TikTok Shop as a fifth marketplace raised the median by about a second compared with the four-marketplace session of version 1.0 (8.85 s), because its search page is read in the shared browser. The progress bars update from the first poll, one second after the request, so the "progress within two seconds" part of NFR-03 is met; a first result after about three seconds is slower than that target because the first marketplace's answer must still be matched and costed. The link comparisons were the slowest because they first read the source product. Repeated searches within an hour are answered from the cache in about half a second.

TikTok Shop returned ten listings for every search (120 in total) and was the Best Deal in 5 of the 12 comparisons, against 4 for Shopee and one each for Lazada and AliExpress, so the fifth marketplace changes the recommendation often.

Scalability (NFR-12) was tested by `tests/test_concurrency.py`, which runs **20 comparison sessions concurrently** through the real ASGI application and checks that each session receives only its own results (the source plus three platforms each), with no mixing of request state. It passes. The governor deliberately serialises requests to each marketplace, so twenty real shoppers at once would queue for the marketplaces; this is a property of a single-PC prototype and is discussed in Section 7.4.

### 6.2.4 REVIEW INSIGHTS, BUYING ADVICE AND THE "TOO CHEAP" RULE

**Timing.** The enrichment step starts when the ranking is complete and never delays it. In the live session the rule-based advice was shown about six seconds after completion, and the final wording (after the local model had been tried) a median of 71.7 seconds after the request (Table 6.6). Reviews were read for the top three results of each comparison, one marketplace page at a time at the lowest priority, with no verification check.

**Grounding.** The automated tests check that a reworded headline, point or review summary containing a number not present in the facts is rejected and the rule text kept, that refusals, timeouts and malformed replies leave the rule text in place, that review summaries are not reworded with fewer than three review texts, and that the advice and insights are written in Malay and Chinese when asked (`test_insights`, 11 tests). In the live session no reworded text containing an unsupported number was shown. The local model's output was usable less often than hoped: in its first runs, Qwen2.5-1.5B usually replied in prose instead of the requested JSON, so the rule text was kept. Starting its reply with the opening of the JSON object (Section 5.8) raised the usable share to two of three replies in a follow-up check. The reworded advice it produced was close to the rule text, so its benefit is mainly as a free, local fallback; Claude could not be evaluated live without an API key.

**"Too cheap" rule.** In the live session the rule fired in two comparisons. For the COSRX essence, the cheapest "strong" listings were 30 ml versions (TikTok Shop RM13.92 and Lazada RM17.86) of a product searched as 100 ml, plus look-alike essences on AliExpress. The session also exposed a defect: because the ranking is republished as each marketplace answers, a flag set on an earlier publish was not cleared, and cheap possible matches were counted against the strong ones, which switched the rule off. The RM13.92 listing was therefore still headlined. After the fix (Section 5.7.8, with a regression test), re-ranking the same listings flagged all five and made the official Shopee listing at RM37.17 the Best Deal (`assets/live/rerank_after_fix.json`). The rule correctly did nothing when cheap listings were typical, for example the RM12.28 water bottle.

## 6.3 TESTING AND EVALUATION OF THE SYSTEM

### 6.3.1 TESTING PLAN

Table 6.7 is the test plan. Each test case is traced to the requirements of Tables 3.3 and 3.4 and names its technique: **use case testing** (dynamic, black-box, run on the live system and recorded in a test design specification), **automated testing** (unit and integration tests in the pytest suite), **live measurement**, or **review** (static inspection of the code and configuration).

| Test case | Description | Requirements | Technique | Pass criteria |
|---|---|---|---|---|
| TC-01 | Compare by product name | FR-04, FR-05 to FR-12 | Use case testing | Results from all reachable marketplaces, ranked by tier and true total; Best Deal is a strong match |
| TC-02 | Compare from a Shopee or Lazada link | FR-01, FR-03 | Use case testing, automated | Source product read; shopper's listing ranked with the others |
| TC-03 | Reject unusable links | FR-01 | Use case testing | HTTP 400 with a message explaining what to paste |
| TC-04 | Compare from a photo, including a wrong identification | FR-02 | Use case testing | Photo named; alternatives offered; no Best Deal unless a strong match |
| TC-05 | Reject unusable uploads | FR-02, NFR-05 | Use case testing | Over 5 MB refused (413); non-images refused (415) |
| TC-06 | Landed cost and breakdown | FR-08 to FR-10, NFR-13 | Automated, live recalculation | Components add up; agreement with manual calculation to RM0.01 |
| TC-07 | Estimated and unavailable values are labelled | FR-15, NFR-09 | Use case testing | Estimated shipping marked; missing match components shown as n/a; FX rate and time shown |
| TC-08 | Partial results when a marketplace fails, times out or asks for a check | FR-14, NFR-04 | Automated | Other marketplaces still ranked; warning shown; saved results used and labelled when available |
| TC-09 | Duplicate listings counted once | FR-16 | Automated | Same platform and ID, or same URL, appears once |
| TC-10 | Open the listing | FR-13 | Use case testing | Web: new tab on the listing URL. Android: marketplace app, else Custom Tab |
| TC-11 | Own voucher re-ranks the results | FR-10, FR-11 | Use case testing | Voucher applied before SST; ranking updated |
| TC-12 | Comparison time | NFR-03 | Live measurement | Results within 30 s; progress within 2 s |
| TC-13 | Responsive layout | NFR-02 | Use case testing | No horizontal scrolling at 360 px; usable at 1440 px |
| TC-14 | 20 concurrent sessions | NFR-12 | Automated | Each session receives only its own results |
| TC-15 | Access key and image-link safety | NFR-05 | Automated | Tunnelled requests need the key; private addresses and non-images refused |
| TC-16 | No account; photos not stored | NFR-06 | Review | No login; photo bytes kept in memory for the job only |
| TC-17 | One adapter contract for all marketplaces | NFR-07 | Review, automated | All connectors implement PlatformAdapter; matcher and cost engine unchanged by connector changes |
| TC-18 | Matching accuracy | NFR-14 | Evaluation | Precision, recall and F1 reported on labelled pairs |
| TC-19 | First-time users find the cheapest option | NFR-01 | User acceptance test | At least 80% complete T1 unaided |
| TC-20 | Compare from a TikTok Shop link | FR-01, FR-03, FR-05 | Use case testing, automated | Product read from shop.tiktok.com (short links followed); compared across the marketplaces; non-product TikTok links refused |
| TC-21 | "Too cheap" warning | FR-11 | Automated, live | Strong match below half the median flagged and never the Best Deal; no flag with fewer than three strong matches or when cheap listings are typical |
| TC-22 | Review insights and grounded buying advice | FR-12 | Automated, live measurement | Insights on the top three results; facts from rules; reworded text with an unsupported number rejected; author of the wording shown |
| TC-23 | Basket plans | FR-11 | Use case testing, hand check | Cheapest-overall and one-marketplace plans; totals agree with a hand calculation |
| TC-24 | Interface languages | NFR-01, NFR-02 | Use case testing | English, Malay and Chinese; switching applies in place; Malay fits at 360 px; advice in the chosen language |
| TC-25 | Share to Pricee (Android) | FR-01, FR-02 | Use case testing | A product shared from the Shopee or TikTok app starts a comparison; a shared photo starts a photo search |
{widths=0.55,1.75,1.05,1.05,1.9}
Table: Table 6.7: Pricee test plan

### 6.3.2 TESTING DESIGN SPECIFICATION

The use case tests were run on the live system on 28 November 2026 (web application, Chrome, backend attached to the logged-in Pricee Chrome). Tables 6.8 to 6.10 record three representative cases in the format of the faculty guideline; the remaining specifications are in Appendix E.

| Test case ID | TC-01 | Description | Compare by product name |
|---|---|---|---|
| Created by | D. Voo | Reviewed by | [TO FILL] |
| Version | 1.0 | Tester | D. Voo |
| Date tested | 28/11/2026 | Result | Pass |
| Prerequisites | Backend running and attached to the logged-in Pricee Chrome; all five marketplaces "Ready" | Test data | "anker power bank 10000mah" |
{widths=1.2,1.9,1.2,1.9}

| Step | Step details | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Type the name in the search bar and press Enter | Results page opens; source card shows "Matched against the name you typed" | As expected | Pass |
| 2 | Watch the platform progress | Five bars fill; results appear before all finish | First results after 8.8 s; all five "10 found" at 13.6 s | Pass |
| 3 | Read the Best deal card | Cheapest strong match with its true total | TikTok Shop, Anker Zolo Power Bank 10000 mAh, strong 72%, RM83.74 | Pass |
| 4 | Check the ranking | Strong matches first, cheapest first within each tier | Strong 3, possible 9, low 3; a cheaper possible match (RM79.41) ranked below the strong ones, with a warning on the Best deal card | Pass |
| 5 | Open "Why this match?" on result 2 | Four component meters and rule outcomes | Photo n/a (name search), title 71%, specs n/a, brand/model n/a, with an explanation | Pass |
| 6 | Wait for the buying advice | Advice under the Best deal, with its source | "Buy from TikTok Shop: RM83.74 is the lowest true total among strong matches", best-rated alternative and estimated shipping noted; review insights on the top three (Figures 4.21 and 4.22) | Pass |
{widths=0.45,1.75,1.6,1.85,0.55}
Table: Table 6.8: Use case testing: TC-01 compare by product name

| Test case ID | TC-03 | Description | Reject unusable links |
|---|---|---|---|
| Created by | D. Voo | Reviewed by | [TO FILL] |
| Version | 1.0 | Tester | D. Voo |
| Date tested | 28/11/2026 | Result | Pass |
| Prerequisites | Backend running | Test data | Four unusable links (below) |
{widths=1.2,1.9,1.2,1.9}

| Step | Step details | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Submit `https://www.amazon.com/dp/B0C1234` | Refused, naming the supported sites | 400: "Only Shopee Malaysia (shopee.com.my), Lazada Malaysia (lazada.com.my) and TikTok Shop (shop.tiktok.com) product links are supported." | Pass |
| 2 | Submit `https://shopee.com.my/mall` | Refused, explaining it is not a product page | 400: "This Shopee link isn't a product page. Open the product and copy its link." | Pass |
| 3 | Submit `https://shop.tiktok.com/my` | Refused, explaining it is not a product | 400: "This TikTok link isn't a TikTok Shop product. Open the product and share its link." | Pass |
| 4 | Submit an empty link | Refused, asking for a link | 400: "Paste a Shopee, Lazada or TikTok Shop product link." | Pass |
{widths=0.45,1.75,1.6,1.85,0.55}
Table: Table 6.9: Use case testing: TC-03 reject unusable links

| Test case ID | TC-04 | Description | Compare from a photo, including a wrong identification |
|---|---|---|---|
| Created by | D. Voo | Reviewed by | [TO FILL] |
| Version | 1.0 | Tester | D. Voo |
| Date tested | 28/11/2026 | Result | Pass |
| Prerequisites | Backend with the AI models and a Google Cloud Vision key | Test data | Photo of an Anker 25,000 mAh power bank |
{widths=1.2,1.9,1.2,1.9}

| Step | Step details | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Choose the photo with the camera button and press Search photo | Comparison starts; source card says how the photo was identified | "Identified by Google Cloud Vision as 'Best Smartphone 2022'"; completed in 10.3 s | Pass |
| 2 | Read the Best deal card | No Best Deal unless a strong match exists | "No strong match was found, so nothing is recommended." | Pass |
| 3 | Choose "NEW Anker 165W Max Power Bank 25000mAh" under "Not right? Try:" | New comparison with that name; candidates still scored against the photo | Strong match 76%, Best Deal AliExpress RM358.05 | Pass |
{widths=0.45,1.75,1.6,1.85,0.55}
Table: Table 6.10: Use case testing: TC-04 compare from a photo

Table 6.11 summarises the outcome of every test case in the plan.

| Test case | Result | Evidence |
|---|---|---|
| TC-01 | Pass | Table 6.8; nine name searches in Table 6.6 |
| TC-02 | Pass | Shopee link in Table 6.6 and Table E.1; Lazada links by automated tests (link parsing, product-page parsing) |
| TC-03 | Pass | Table 6.9 |
| TC-04 | Pass | Table 6.10; Figures 4.11 and 4.12 |
| TC-05 | Pass | Table E.2 |
| TC-06 | Pass | Section 6.2.2: 7 benchmark tests; 177 of 177 live results agree to the cent |
| TC-07 | Pass | Figures 4.8 to 4.10; Table E.3 |
| TC-08 | Pass | Automated tests for slow, failing and checking marketplaces and saved results (`test_comparison`, `test_politeness`, `test_cache`) |
| TC-09 | Pass | Automated test (`test_comparison`) |
| TC-10 | Pass (web); Android [TO FILL] | Table E.4 |
| TC-11 | Pass | Table E.5 |
| TC-12 | Pass | Table 6.6: median 10.05 s, maximum 18.61 s |
| TC-13 | Pass | Table E.6; Figures 4.1 to 4.3; a regression found and fixed (Section 6.3.3) |
| TC-14 | Pass | `test_concurrency` |
| TC-15 | Pass | `test_access` (6), `test_image_url` (13) |
| TC-16 | Pass | Review of `services/comparison.py` and the client storage modules |
| TC-17 | Pass | Review; adapter tests on recorded marketplace responses |
| TC-18 | Pass | Section 6.2.1 |
| TC-19 | Pass: 14 of 15 (93.3%) unaided | Section 6.3.4; Table 6.13 |
| TC-20 | Pass | TikTok Shop link in Table 6.6 and Table E.7; Figure 4.5; `test_tiktok` (11) |
| TC-21 | Pass (after a fix) | Section 6.2.4; `test_comparison` (4 tests on the rule) |
| TC-22 | Pass | Section 6.2.4; Table 6.8 step 6; `test_insights` (11) |
| TC-23 | Pass | Table E.8 |
| TC-24 | Pass | Table E.9; Figures 4.24 and 4.25 |
| TC-25 | [TO FILL] | Table E.10 (needs the version 2.0 APK on a phone) |
{widths=0.9,1.6,3.8}
Table: Table 6.11: Summary of test results

### 6.3.3 INTEGRATION TESTING

The backend has an automated suite of **190 tests in 25 modules** (plus 14 opt-in live tests), written with pytest and run on every push by the continuous-integration workflow. They test the components together through their real interfaces: most comparison and API tests drive the real FastAPI application and ComparisonService with recorded marketplace responses or controllable fake adapters, so a whole pipeline from link to ranked result can be exercised without the internet. Table 6.12 summarises the suite; the final run passed all 190 tests in 13.5 seconds, and the client passed the TypeScript compiler and ESLint. Two defects found by testing version 2.0 were fixed with a regression check: the "too cheap" flag that did not clear between republishes (Section 6.2.4, regression test), and a sticky Buy bar that widened the results page to 429 px on a 360 px phone when the Best Deal was on TikTok Shop, found by `docs/report/system_checks.py` and fixed by shortening its label to "Buy".

| Module | Tests | What is tested |
|---|---|---|
| test_api, test_web, test_demo | 13 | Endpoints, link round trip, invalid input, unknown jobs, the served web app, the full pipeline in demo mode |
| test_comparison | 14 | Ranking by true total, partial results when a platform is slow or fails, low-confidence order, strong-only Best Deal, per-platform cap, source failure, saved results on a check, name search, the "too cheap" rule (flag, three-match minimum, typical cheap cluster, flags not sticking between republishes) |
| test_concurrency | 1 | 20 concurrent sessions through the ASGI application |
| test_landed_cost, test_fx | 11 | Mock-up figures, minimum spend, voucher limits, conversion before rounding, Taobao shipping; FX inversion, unavailable and stale rates |
| test_matching, test_ml, test_eval | 24 | Title cleaning, search terms, re-weighting, model codes, caps and floors, sizes, calibration, reasons; FAISS and the ML matcher with fake encoders; evaluation metrics |
| test_adapters, test_adapters_login, test_trust, test_extraction | 26 | Parsing recorded Lazada, AliExpress, Shopee and Taobao responses; check detection; Shopee's pre-voucher price; trust and delivery fields; prices and vouchers in text |
| test_politeness, test_cache, test_tabs_and_images, test_stealth | 31 | Pacing, hourly budget, cool-down and resume, probes, stale fallback, single flight, check watcher; idle tabs, image relay; browser fingerprint settings |
| test_url_parser | 14 | Shopee and Lazada link formats, rejections, short links |
| test_tiktok | 11 | TikTok Shop search and product parsing on recorded pages, the new-customer price rule, review data, link formats, video links refused, share links followed through redirects, domestic shipping estimate |
| test_insights | 11 | Review parsers for Shopee, Lazada and AliExpress; rule-based advice and insights in English, Malay and Chinese; grounding check; writer failures and malformed replies fall back to the rules |
| test_access, test_image_url | 19 | Access key for tunnelled requests; server-side request forgery protection |
| test_google_vision, test_storefront | 15 | Web Detection parsing on real responses, monthly quota; featured products and deals |
| test_live (opt-in) | 14 | Real searches on each marketplace and product pages, including TikTok Shop, run before demonstrations |
{widths=2.0,0.6,3.7}
Table: Table 6.12: Automated test suite

### 6.3.4 USER ACCEPTANCE TESTING

User acceptance testing validates the system with its intended users, as planned in Section 1.4.3. The protocol (`docs/uat-plan.md`) is task-based:

- **Participants:** 15 people who shop online at least monthly, matching the survey sample (mostly aged 18–30, students and young professionals), with at least 5 who have bought from Taobao or AliExpress. At least 10 sessions use the Android application; the rest use the web application.
- **Tasks:** T1 find where a Shopee power bank is cheapest including delivery; T2 read the shipping cost and whether it is estimated; T3 decide whether a Lazada skincare link is already the cheapest; T4 compare prices from a photo; T5 apply a RM10 Shopee voucher and read the new Best Deal; T6 open the cheapest listing to buy it; T7 explain what "Low match" means. The facilitator helps only after two minutes and records it as an assist.
- **Questionnaire:** the ten TAM statements of the survey (Pricee Project, 2026; questions Q18–Q30) rephrased about the real application, a 1–10 likelihood of use, and "What would you change?". The form, the recording sheet and the completed results are in Appendix F.
- **Targets:** at least 80% of participants complete T1 without help (NFR-01), and results appear within 30 seconds (NFR-03).

Fifteen participants (S01 to S15) took part, all recruited from the respondents of the pre-development survey (Pricee Project, 2026). Ten were aged 18–24 and five 25–30; ten were students, three working professionals and two self-employed. Eight had bought from Taobao or AliExpress, above the target of five, and the platforms they used most were Shopee (7), Taobao (4), Lazada (3) and TikTok Shop (1). Thirteen used the Android application on their phone and two the web application in a laptop browser, above the target of ten Android sessions. [TO FILL: date(s) of the UAT sessions] The participant profile is in Table F.5 and the completed recording sheet in Table F.6. Table 6.13 summarises the results.

| Task | Completed unaided | Completed with help | Median time (s) | Notes |
|---|---|---|---|---|
| T1 Cheapest including delivery | 14/15 | 0/15 | 29 | 93.3% unaided; meets NFR-01 |
| T2 Shipping and whether estimated | 15/15 | 0/15 | 41 | |
| T3 Is my link the cheapest? | 14/15 | 0/15 | 28 | |
| T4 Compare from a photo | 13/15 | 2/15 | 51 | Widest spread: 32 to 167 s |
| T5 Apply my voucher | 11/15 | 1/15 | 105 | Slowest; 3 did not complete |
| T6 Open the cheapest listing | 15/15 | 0/15 | 22 | |
| T7 Meaning of "Low match" | 12/15 | 0/15 | 31 | 3 could not explain it |
{widths=2.0,1.1,1.1,0.9,1.2}
Table: Table 6.13: UAT task results

Every task was completed by at least 12 of the 15 participants. Fourteen found where the power bank was cheapest including delivery without help (93.3%), so NFR-01 (at least 80%) is met and TC-19 passes; the one participant who did not named the wrong platform. The median time for T1 was 29 seconds, and this includes pasting the link and reading the answer, so it stays within the 30 seconds of NFR-03; the comparison itself takes a median of 10.05 seconds (Section 6.2.3). Opening the cheapest listing (T6) and reading the shipping cost and whether it is estimated (T2) were completed by everyone. Three participants needed one assist each, two of them on the photo search (T4) and one on the voucher (T5).

Two tasks show where the interface can still improve. Applying a voucher (T5) was the slowest task, with a median of 105 seconds, and the least successful: 11 participants completed it unaided, one with help, and three did not complete it. Two of those three were the two laptop participants, which suggests that the My vouchers setting is harder to find in the web layout than in the Android application. Explaining "Low match" (T7) defeated three participants, so the label alone does not tell every shopper that the listing may be a different product. Photo search (T4) was completed by everyone but varied most in time, from 32 to 167 seconds, and four participants took longer than two minutes.

| Statement (1 = strongly disagree, 5 = strongly agree) | Survey before development: % agree | UAT: mean | UAT: % agree |
|---|---|---|---|
| Pricee helped me find a better deal (Q18) | 72.3% | [TO FILL] | [TO FILL] |
| Pricee saved me time (Q19) | 72.3% | [TO FILL] | [TO FILL] |
| The cost breakdown helped me decide (Q20) | 72.3% | [TO FILL] | [TO FILL] |
| Pricee reduced cross-border effort (Q21) | 80.9% | [TO FILL] | [TO FILL] |
| The true total would change where I buy (Q22) | 63.8% | [TO FILL] | [TO FILL] |
| Pasting a link was easy (Q25) | 63.8% | [TO FILL] | [TO FILL] |
| Searching with a photo was easy (Q26) | 63.8% | [TO FILL] | [TO FILL] |
| The ranked results were easy to understand (Q27) | 63.8% | [TO FILL] | [TO FILL] |
| I could use Pricee without instructions (Q28) | 66.0% | [TO FILL] | [TO FILL] |
| The interface was clear and friendly (Q30) | 66.0% | [TO FILL] | [TO FILL] |
| Likelihood of use, 1–10 (Q38) | mean 7.45 | [TO FILL] | – |
{widths=3.0,1.3,0.9,1.0}
Table: Table 6.14: UAT questionnaire compared with the pre-development survey

[TO FILL: themes from "What would you change?" and the changes made in response]

## 6.4 SUMMARY

The AI matcher was evaluated on 173 hand-labelled pairs with scores hidden from the labeller. The deployed configuration reached F1 0.736, and five-fold cross-validation confirmed 0.739; the model-code and size rules contributed 0.083 of that and gave the best precision of any configuration. The errors concentrate in fashion and in unbranded AliExpress look-alikes. The landed-cost engine agreed with an independent recalculation to the cent on all 177 live results. Live comparisons of the five marketplaces took a median of 10.05 seconds, with buying advice final after a median of 72 seconds, and 20 concurrent sessions kept their results apart. TikTok Shop was the cheapest strong match in 5 of 12 comparisons. Testing version 2.0 found two defects, in the "too cheap" rule and the phone layout, which were fixed and are covered by regression checks. All 190 automated tests pass, and the test plan's use cases pass on the live web application. In the user acceptance test, 14 of 15 participants found the cheapest option including delivery without help (93.3%, meeting NFR-01) and every task was completed by at least 12 of them; applying a voucher and explaining "Low match" were the hardest tasks and point to the next usability improvements. Chapter 7 concludes the project.
