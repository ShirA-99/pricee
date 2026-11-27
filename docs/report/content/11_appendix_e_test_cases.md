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
| 1 | Read the shipping of a listing without a stated fee | Marked as estimated | "Ship RM4.90 (est.)" on the card; "Estimated from rate tables" in the breakdown (Figures 4.7, 4.6) | Pass |
| 2 | Open "Why this match?" on a name-search result | Components that could not be computed shown as unavailable | Photo, Specs and Brand/model "n/a", with "n/a parts weren't available for this listing" (Figure 4.7) | Pass |
| 3 | Read the note under the results | Exchange rate and its time shown for CNY listings | "Exchange rate used: 1 CNY = 0.6152 MYR · updated 27 Nov 2026, 08:02 am" (Figure 4.9) | Pass |
| 4 | Read the breakdown footer | Retrieval time shown | "Price retrieved 21 min ago" (Figure 4.6) | Pass |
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
| 3 | Repeat at 1440 px | Two-column layout with the breakdown beside the results | As expected (Figures 4.1 and 4.6) | Pass |
{widths=0.45,1.75,1.6,1.85,0.55}
Table: Table E.6: Use case testing: TC-13 responsive layout
