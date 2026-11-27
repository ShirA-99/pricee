# CHAPTER 7: CONCLUSION

## 7.1 OVERVIEW

This project set out to give Malaysian online shoppers a way to find the same product across domestic and cross-border marketplaces and to compare what it would really cost them, which no existing tool provided (Chapters 1 and 2). This chapter draws the work together: Section 7.2 points to the user manual, Section 7.3 sets out the significance of the system, Section 7.4 the constraints met during the project, Section 7.5 the enhancements that would take Pricee further, and Section 7.6 summarises the outcome against each objective.

## 7.2 USER MANUAL

A complete user manual is provided in Appendix D. Part 1 is the installation and setup guide for the person running Pricee: installing the backend and its AI models, starting the Pricee Chrome and logging in to the marketplaces, building and opening the web application, installing the Android application, and connecting a phone through the tunnel. Part 2 is the shopper's guide, with screenshots: searching by name, link or photo, reading the results and the cost breakdown, using "Why this match?", comparing side by side, adding one's own vouchers, watching a price, and buying. The How it works page inside the application (Section 4.9) gives shoppers the same explanation without leaving the app.

## 7.3 SIGNIFICANCE

- **For shoppers.** Pricee answers the question the survey showed shoppers ask most often (95.7% compare prices at least sometimes, and 48.9% open every platform by hand) in under ten seconds, and it answers it with the true total in ringgit rather than the displayed price. In the live session, the Shopee link's own listing cost RM209.31 in total, while the same Anker A1638 power bank was RM165.10 on AliExpress, a saving of RM44.21 that the shopper would not have seen on Shopee; and a Lazada listing became the cheapest once a shopper's own RM60 voucher was applied (Appendix E). Because a cheap but doubtful listing is never recommended, the speed does not come at the cost of buying the wrong product.
- **For cross-border buyers and small resellers.** Taobao prices are converted at a timestamped exchange rate, and forwarder shipping is estimated and labelled, so the landed cost of a Chinese listing can be compared directly with a local one. This addresses the secondary audience of Section 1.5.2, who need landed costs to set their own prices.
- **Technically.** The project shows that pre-trained, zero-shot vision and language models, combined with a few explainable rules, can match products across marketplaces and two languages with a cross-validated F1 of 0.74, without any training data. The ablation (Section 6.2.1.3) is itself a finding: the weighted multi-modal score only outperformed the title alone once model-code and size rules were added.
- **Academically.** The project contributes a labelled set of 173 cross-platform product pairs from Malaysian and Chinese marketplaces with stored features, an evaluation tool that re-scores them under any setting, and a documented architecture for responsible public-data retrieval (pacing, cool-downs, no automated check solving).
- **Practically.** One code base delivers both a web application and an Android application, no account is needed, and history stays on the device, which keeps personal data out of the system altogether.

## 7.4 CONSTRAINTS

- **Marketplace access.** The official marketplace APIs serve sellers and affiliates, not a buyer's view of the whole marketplace (Section 3.1.9). Pricee therefore reads public data in a real browser, which needs spare Shopee and Taobao accounts logged in to the Pricee Chrome, and depends on the marketplaces' page data, which can change without notice. Marketplace terms restrict automated access, so the system is suitable as a research prototype but would need API agreements before any public release.
- **Verification checks.** Shopee in particular asked for verification checks during development when searches were sent too quickly, even from a logged-in browser. The governor, the cool-downs and the switch to patchright solved this in practice (no check in the evaluation session), but a check can still pause a marketplace until a person solves it.
- **TikTok Shop.** TikTok Shop, planned in Chapter 1 and used by 40.4% of respondents, could not be supported because it has no product search on the Malaysian web and its shop pages are protected by a CAPTCHA.
- **Estimated inputs.** The shipping rates are prototype values from published rate tables, and the 8% SST is a configurable prototype assumption; the actual tax treatment of imported low-value goods differs and must be confirmed (Royal Malaysian Customs Department, 2023). Only public vouchers are visible to Pricee.
- **Single-PC deployment.** The backend, the Pricee Chrome and the tunnel run on the developer's PC, which must stay on, and the tunnel address changes when it restarts. Each marketplace is searched one request at a time, so many simultaneous shoppers would queue.
- **Evaluation scope.** The matching evaluation has 173 pairs labelled by one person (the plan was 200), and none with a Shopee candidate. Fashion and household products, which rarely carry model codes, match less accurately.
- **Time.** The development phase ran from September to November 2026 alongside other courses, so iOS, accounts and server-side price alerts were left out of the scope deliberately. [TO FILL: UAT is pending / was completed on …]

## 7.5 FUTURE ENHANCEMENTS

- **Official API integration.** Apply for TikTok Shop Partner and AliExpress affiliate access and add them as alternative routes behind the existing adapter contract. This would restore the fifth marketplace and reduce the dependence on page data.
- **Hosted deployment.** Move the backend to a cloud server with a permanent HTTPS address and a pool of browser workers, so that the system no longer depends on one PC and can serve many shoppers at once.
- **Better matching for products without model codes.** Learn product-line names (for example "MX Master" versus "MX Anywhere") from the labelled pairs, and fine-tune the embedding models on the evaluation set as it grows, to raise precision in fashion and household and on AliExpress look-alikes.
- **A larger, shared evaluation set.** Extend the pairs to include Shopee candidates and at least the planned 200 pairs, labelled by two people with agreement measured, and re-run the evaluation after every change of weights or rules.
- **Live shipping and tax data.** Read shipping options from each listing for the shopper's postcode and replace the rule table with current courier and forwarder rates, with the correct tax for imported goods.
- **Accounts and alerts as an option.** Offer optional accounts that sync the watchlist across devices and send price-drop notifications, keeping the no-account mode as the default.
- **iOS and a share target.** Build the iOS application from the same code, and let shoppers share a listing from a marketplace app directly to Pricee.

## 7.6 SUMMARY

Pricee meets the five objectives of Section 1.2, with the qualifications shown in Table 7.1. The final system searches Shopee, Lazada, Taobao and AliExpress in parallel from a name, a link or a photo, recognises the same product with a multi-modal AI score refined by explainable rules, ranks every match by its true landed cost in ringgit, and does so in under ten seconds on the web and on Android. Its central claims are backed by measurement: a cross-validated F1 of 0.74 on hand-labelled pairs, cent-exact landed costs on 132 live results, and a median comparison time of 8.85 seconds.

| Objective (Section 1.2) | Outcome | Remark / future enhancement |
|---|---|---|
| 1. Cross-platform product retrieval from a Shopee or Lazada link | Achieved. Links (including short links), product names, photos and image links are accepted; Shopee, Lazada, Taobao and AliExpress are searched in parallel | TikTok Shop not supported (no web search, CAPTCHA); add through the Partner API (Section 7.5) |
| 2. Multi-modal AI product matching with combined text, image and specification scores | Achieved. CLIP 40%, MiniLM 30%, specifications 20%, brand/model 10%, plus model-code and size rules and three match tiers | Weaker for products without model codes; learn product-line names |
| 3. Landed-cost computation in MYR | Achieved. Price, public discounts and vouchers, own vouchers, timestamped FX, SST and shipping; exact to the cent | Shipping rates and SST are configurable prototype values to be confirmed |
| 4. Search by product image with CLIP embeddings | Achieved and extended. Google Cloud Vision Web Detection first, then FAISS and CLIP zero-shot; candidates scored against the photo | Needs an API key for best results; monthly cap of 900 photos |
| 5. Test matching accuracy and landed-cost correctness with precision, recall and F1 | Achieved. 173 labelled pairs, F1 0.736 (0.739 cross-validated); 132 of 132 landed costs agree with recalculation; UAT [TO FILL] | Enlarge the evaluation set to 200+ pairs including Shopee |
{widths=1.9,2.6,1.8}
Table: Table 7.1: Summary of Pricee: objectives and outcomes

In conclusion, the project demonstrates that a student-built system using open, pre-trained AI models can close a real gap in the Malaysian e-commerce landscape: telling shoppers, transparently and in seconds, where the product they want is truly cheapest.
