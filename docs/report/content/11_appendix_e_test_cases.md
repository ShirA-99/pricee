# APPENDIX E: TEST CASE SPECIFICATIONS

This appendix completes the test design specifications of Section 6.3.2. All tests were run on 28 November 2026 on the web application in Chrome, with the backend attached to the logged-in Pricee Chrome. The negative and interface cases were recorded by `docs/report/system_checks.py` (`assets/live/system_checks.json`).

| Test case ID | TC-02 | Description | Compare from a Shopee link |
|---|---|---|---|
| Created by | D. Voo | Reviewed by | [TO FILL] |
| Version | 1.0 | Tester | D. Voo |
| Date tested | 28/11/2026 | Result | Pass |
| Prerequisites | Backend attached to the logged-in Pricee Chrome | Test data | `https://shopee.com.my/product/578438934/49359687710` (Anker Nano Power Bank 10000mAh 45W, model A1638) |
{widths=1.2,1.9,1.2,1.9}

| Step | Step details | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Paste the link into the search bar and press Compare | Link accepted; product read from Shopee | Source card shows the Anker Nano Power Bank from Shopee | Pass |
| 2 | Wait for the comparison | All marketplaces searched; result within 30 s | Four marketplaces, 10 listings each; first result 2.8 s, completed 13.9 s | Pass |
| 3 | Find the shopper's own listing in the ranking | Ranked with the others as a strong match, with its true total | Rank 5, RM209.31 (RM269.00 − RM50.00 discount − RM30.00 shop voucher + SST RM15.12 + shipping RM5.19) | Pass |
| 4 | Read the Best deal | Cheapest strong match, with reasons | AliExpress RM165.10, "Same model code: A1638" (strong, 70%); a saving of RM44.21 on the shopper's link | Pass |
{widths=0.45,1.75,1.6,1.85,0.55}
Table: Table E.1: Use case testing: TC-02 compare from a Shopee link

| Test case ID | TC-05 | Description | Reject unusable uploads and names |
|---|---|---|---|
| Created by | D. Voo | Reviewed by | [TO FILL] |
| Version | 1.0 | Tester | D. Voo |
| Date tested | 28/11/2026 | Result | Pass |
| Prerequisites | Backend running | Test data | A 5.0 MB + 10 byte JPEG; a text file named `notes.png`; the name "a" |
{widths=1.2,1.9,1.2,1.9}

| Step | Step details | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Upload the oversized JPEG | Refused before processing | 413: "Images must be 5 MB or smaller." | Pass |
| 2 | Upload the text file named `.png` | Refused: the type is checked from the bytes, not the name | 415: "Upload a JPEG, PNG or WebP image." | Pass |
| 3 | Search for the name "a" | Refused: names need 2–150 characters | 422: "String should have at least 2 characters" | Pass |
| 4 | Request an unknown comparison job | Not found | 404: "Comparison not found or expired." | Pass |
{widths=0.45,1.75,1.6,1.85,0.55}
Table: Table E.2: Use case testing: TC-05 reject unusable uploads and names

| Test case ID | TC-07 | Description | Estimated and unavailable values are labelled |
|---|---|---|---|
| Created by | D. Voo | Reviewed by | [TO FILL] |
| Version | 1.0 | Tester | D. Voo |
| Date tested | 28/11/2026 | Result | Pass |
| Prerequisites | A completed comparison with Taobao results | Test data | "anker power bank 10000mah" |
{widths=1.2,1.9,1.2,1.9}

| Step | Step details | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Read the shipping of a listing without a stated fee | Marked as estimated | "Ship RM4.90 (est.)" on the card; "Estimated from rate tables" in the breakdown (Figures 4.8, 4.7) | Pass |
| 2 | Open "Why this match?" on a name-search result | Components that could not be computed shown as unavailable | Photo, Specs and Brand/model "n/a", with "n/a parts weren't available for this listing" (Figure 4.8) | Pass |
| 3 | Read the note under the results | Exchange rate and its time shown for CNY listings | "Exchange rate used: 1 CNY = 0.6152 MYR · updated 27 Nov 2026, 08:02 am" (Figure 4.10) | Pass |
| 4 | Read the breakdown footer | Retrieval time shown | "Price retrieved 21 min ago" (Figure 4.7) | Pass |
{widths=0.45,1.75,1.6,1.85,0.55}
Table: Table E.3: Use case testing: TC-07 estimated and unavailable values are labelled

| Test case ID | TC-10 | Description | Open the listing |
|---|---|---|---|
| Created by | D. Voo | Reviewed by | [TO FILL] |
| Version | 1.0 | Tester | D. Voo |
| Date tested | 28/11/2026 | Result | Pass (web); Android [TO FILL] |
| Prerequisites | Completed comparison; Android phone with the Shopee app installed | Test data | "anker power bank 10000mah" |
{widths=1.2,1.9,1.2,1.9}

| Step | Step details | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Web: click "Buy on Shopee" on the Best deal | A new tab opens on that listing | New tab: `https://shopee.com.my/product/578438934/49359687710`, the Best Deal's own URL | Pass |
| 2 | Android: tap "Buy on Shopee" on the sticky Buy bar | The Shopee app opens on the product | [TO FILL] | [TO FILL] |
| 3 | Android: tap Buy for a marketplace whose app is not installed | The listing opens in an in-app browser tab | [TO FILL] | [TO FILL] |
{widths=0.45,1.75,1.6,1.85,0.55}
Table: Table E.4: Use case testing: TC-10 open the listing

| Test case ID | TC-11 | Description | Own voucher re-ranks the results |
|---|---|---|---|
| Created by | D. Voo | Reviewed by | [TO FILL] |
| Version | 1.0 | Tester | D. Voo |
| Date tested | 28/11/2026 | Result | Pass |
| Prerequisites | Completed comparison, table view | Test data | Lazada voucher of RM60 |
{widths=1.2,1.9,1.2,1.9}

| Step | Step details | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Read the top of the ranking | Strong matches by true total | 1 Shopee RM209.02; 2 Shopee RM217.66; 3 Lazada RM239.39 | Pass |
| 2 | Open My vouchers and enter 60 for Lazada | Voucher subtracted before SST, totals and ranking updated | 1 Lazada RM174.59 (RM217.12 − RM60.00 = RM157.12, + SST RM12.57, + shipping RM4.90); 2 Shopee RM209.02; 3 Shopee RM217.66 | Pass |
| 3 | Clear the voucher | Original ranking restored | As step 1 | Pass |
{widths=0.45,1.75,1.6,1.85,0.55}
Table: Table E.5: Use case testing: TC-11 own voucher re-ranks the results

| Test case ID | TC-13 | Description | Responsive layout |
|---|---|---|---|
| Created by | D. Voo | Reviewed by | [TO FILL] |
| Version | 1.0 | Tester | D. Voo |
| Date tested | 28/11/2026 | Result | Pass |
| Prerequisites | Web application | Test data | Viewports 360 × 780 (mobile, touch) and 1440 × 900 |
{widths=1.2,1.9,1.2,1.9}

| Step | Step details | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Open the home page at 360 px | No horizontal scrolling | Page width 360 px (no overflow) | Pass |
| 2 | Run a comparison at 360 px | Results usable without horizontal scrolling | Page width 360 px; bottom navigation and sticky Buy bar shown | Pass |
| 3 | Repeat at 1440 px | Two-column layout with the breakdown beside the results | As expected (Figures 4.1 and 4.7) | Pass |
| 4 | Version 2.0: repeat step 2 when the Best Deal is on TikTok Shop | Results usable without horizontal scrolling | First run: page width 429 px, because the sticky "Buy on TikTok Shop" button was too wide. After shortening its label to "Buy" (the logo names the marketplace): 360 px | Pass after fix |
| 5 | Version 2.0: open the home, basket, settings and how-it-works pages at 360 px in Bahasa Melayu | No horizontal scrolling with the longer Malay text | 360 px on all four pages | Pass |
{widths=0.45,1.75,1.6,1.85,0.55}
Table: Table E.6: Use case testing: TC-13 responsive layout

| Test case ID | TC-20 | Description | Compare from a TikTok Shop link |
|---|---|---|---|
| Created by | D. Voo | Reviewed by | [TO FILL] |
| Version | 2.0 | Tester | D. Voo |
| Date tested | 28/11/2026 | Result | Pass |
| Prerequisites | Backend attached to the Pricee Chrome, logged in to TikTok | Test data | `https://shop.tiktok.com/my/pdp/1733507775420335966` (Anker Zolo Power Bank 10000 mAh) |
{widths=1.2,1.9,1.2,1.9}

| Step | Step details | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Paste the link and press Enter | The product is read from TikTok Shop | "Comparing your TikTok Shop link", the product's title and brand, View on TikTok Shop; the shopper's own listing ranked with a true total of RM109.63 (Figure 4.5) | Pass |
| 2 | Watch the platform progress | Every marketplace searched for the product; a marketplace that cannot answer does not stop the others | Shopee, Lazada, TikTok Shop and Taobao "10 found"; AliExpress asked for a verification check, was shown as "Needs a check" with a warning, and the comparison completed in 18.6 s | Pass |
| 3 | Read the Best deal card | Cheapest strong match and the saving against the link | Shopee RM106.96, strong 90%: "You save RM2.67 (2.4%) vs your TikTok Shop link" | Pass |
| 4 | Submit `https://shop.tiktok.com/my` | Refused, explaining it is not a product | 400: "This TikTok link isn't a TikTok Shop product. Open the product and share its link." | Pass |
{widths=0.45,1.75,1.6,1.85,0.55}
Table: Table E.7: Use case testing: TC-20 compare from a TikTok Shop link

| Test case ID | TC-23 | Description | Basket plans |
|---|---|---|---|
| Created by | D. Voo | Reviewed by | [TO FILL] |
| Version | 2.0 | Tester | D. Voo |
| Date tested | 28/11/2026 | Result | Pass |
| Prerequisites | Comparisons of the two products below completed | Test data | "anker power bank 10000mah" and "baseus 65w gan charger" |
{widths=1.2,1.9,1.2,1.9}

| Step | Step details | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Tap Add to basket on both comparisons and open Basket | The products are listed with their strong matches | Items (2), each with its strong matches and the time it was checked | Pass |
| 2 | Read the plans | The cheapest plan first, then one plan per marketplace that has both products | Cheapest overall RM170.34 (Shopee RM86.60 + TikTok Shop RM83.74); Everything from Shopee RM295.62; Everything from TikTok Shop RM452.65 (Figure 4.23) | Pass |
| 3 | Check the totals by hand (`docs/report/basket_check.py`, independent of the app's code) | Same totals | RM170.34, RM295.62 and RM452.65 recomputed from the stored options; "RM282.31 less than the dearest plan" = RM452.65 − RM170.34 | Pass |
| 4 | Tap Buy on a line | The listing opens | A new tab opens on that listing | Pass |
{widths=0.45,1.75,1.6,1.85,0.55}
Table: Table E.8: Use case testing: TC-23 basket plans

| Test case ID | TC-24 | Description | Interface languages |
|---|---|---|---|
| Created by | D. Voo | Reviewed by | [TO FILL] |
| Version | 2.0 | Tester | D. Voo |
| Date tested | 28/11/2026 | Result | Pass |
| Prerequisites | Web application in English | Test data | "anker power bank 10000mah" |
{widths=1.2,1.9,1.2,1.9}

| Step | Step details | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Settings → Language → 中文 | The page changes language at once, without reloading | Header, navigation and Settings shown in Chinese ("设置", "购物篮"); the address stayed on /settings | Pass |
| 2 | Open the home page in Bahasa Melayu | Every visible text in Malay | Carousel, categories, live savings panel and navigation in Malay (Figure 4.24) | Pass |
| 3 | Compare the product in Chinese | Results and buying advice in Chinese | "已比较 5 个平台"; advice "建议在 TikTok Shop 购买：RM83.74 是高度匹配中最低的真实总价。" (Figure 4.25) | Pass |
| 4 | Send a comparison with `Accept-Language: ms-MY` | The job records the language | Job language "ms" | Pass |
{widths=0.45,1.75,1.6,1.85,0.55}
Table: Table E.9: Use case testing: TC-24 interface languages

| Test case ID | TC-25 | Description | Share to Pricee (Android) |
|---|---|---|---|
| Created by | D. Voo | Reviewed by | [TO FILL] |
| Version | 2.0 | Tester | D. Voo |
| Date tested | [TO FILL] | Result | [TO FILL] |
| Prerequisites | Pricee 2.0 APK installed and connected; Shopee and TikTok apps installed | Test data | Any product in each app; a product photo in the gallery |
{widths=1.2,1.9,1.2,1.9}

| Step | Step details | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | In the TikTok app, open a TikTok Shop product, tap Share and choose Pricee | Pricee opens and compares that product | [TO FILL] | [TO FILL] |
| 2 | Repeat from the Shopee app | Pricee compares the Shopee product | [TO FILL] | [TO FILL] |
| 3 | In the gallery, share a product photo to Pricee | A photo search starts | [TO FILL] | [TO FILL] |
| 4 | Tap Buy on a TikTok Shop result | The TikTok app opens on the product | [TO FILL] | [TO FILL] |
{widths=0.45,1.75,1.6,1.85,0.55}
Table: Table E.10: Use case testing: TC-25 Share to Pricee
