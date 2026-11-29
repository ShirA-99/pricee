# Pricee

AI cross-platform product matching and price comparison for Malaysian e-commerce.

Paste a Shopee or Lazada product link, or upload a product photo. Pricee finds the same product on
**Shopee MY, Lazada MY, TikTok Shop MY, Taobao and AliExpress** and ranks the results by
**true landed cost in MYR**:

```
true total = item price − public discount/voucher + SST (8%, configurable) + shipping
```

Foreign prices (CNY/USD) are converted with a timestamped live exchange rate.

## Repository layout

| Path | What |
|---|---|
| `backend/` | FastAPI service: platform adapters (Playwright), AI matcher (MiniLM + CLIP), FAISS visual search, landed-cost engine |
| `app/` | Expo (React Native + expo-router) client for **Android and web** |
| `docs/diagrams/` | Use case, activity, class, sequence and rich-picture diagrams (Mermaid) |

## Getting started

### Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m playwright install chromium   # once: browser used by the marketplace connectors
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Check http://localhost:8000/api/health and the API docs at http://localhost:8000/docs.

**AI matching and image search** need the ML extra (CPU-only PyTorch keeps it to ~1 GB):

```powershell
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -e ".[ml,dev]"
python scripts/seed_index.py        # optional: pre-fill the visual index (stop the backend first)
```

Models download on first start (~700 MB): all-MiniLM-L6-v2 (titles), CLIP ViT-B/32 (images) and
opus-mt-zh-en (Taobao titles → English). Without the extra, the backend falls back to lexical matching and image
search is disabled.

Matching combines image 40 %, title 30 %, specifications 20 % and brand/model 10 % (Doc I §2.2.1). When both
products carry model codes that disagree (e.g. A1688 vs A1685), the match is capped below the threshold: on live
data, CLIP rated sibling models as more alike than two photos of the same listing, so model codes do the fine work.
Photo search names the photo from the closest product in the FAISS index, or by CLIP zero-shot labels
(`app/visual/labels.yaml`), then searches with that name and scores every result against the photo. Uploaded
photos stay in memory for that comparison only.

**Demo mode.** Run `$env:PRICEE_DEMO_MODE="true"` before `uvicorn` to serve sample listings (AirPods, based on the
UI mock-up) from all five platforms. Use it for UI work or as a fallback in presentations. Demo listings are
prefixed `[DEMO]` and the app shows a banner. Never use demo mode for evaluation.

Run the tests with `pytest`. Connector smoke tests against the real websites are opt-in: `pytest -m live`.

### Marketplace connectors

| Platform | Status | Route |
|---|---|---|
| Shopee MY | ✅ source links + search (logged-in Chrome) | reads Shopee's own `search_items` / `pdp/get_pc` JSON |
| Lazada MY | ✅ source links + search | reads the catalogue's own `ajax=true` JSON and the product page data |
| Taobao | ✅ search (logged-in Chrome) | reads the search page's mtop JSONP; CNY prices, forwarder shipping estimated |
| AliExpress | ✅ search | reads the search page's embedded data with Malaysia region and MYR prices |
| TikTok Shop MY | ✅ source links + search (logged-in Chrome) | reads the shop.tiktok.com/my storefront's own page data (`__MODERN_ROUTER_DATA__`); search needs a TikTok login, product pages don't; reviews come with the product page |

**Shopee, Taobao and TikTok Shop need a logged-in session.** Plain or automated browsers are refused (login wall, bot check),
so Pricee attaches to a normal Google Chrome that you start and log into yourself:

```powershell
python scripts/start_chrome.py                     # opens Chrome on Pricee's own profile (.data/chrome-profile)
# log in to spare Shopee, Taobao and TikTok accounts in that window and leave it open (minimised is fine)
$env:PRICEE_BROWSER_CDP_URL="http://127.0.0.1:9222"
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Use spare accounts: marketplace terms prohibit automated access and an account could be restricted. Pricee never
sees your password, and CAPTCHAs are never solved automatically. If a platform asks for a check, its results show
as unavailable with a message, and you can complete the check by hand in that Chrome window.

Without `PRICEE_BROWSER_CDP_URL`, the backend launches its own browser and only Lazada and AliExpress are searched.

Results are cached for 1 hour (`PRICEE_LISTING_CACHE_TTL_SECONDS`). "Refresh prices" in the app bypasses the cache.
AliExpress new-user "welcome deal" prices are skipped because they only apply to new accounts. Shopee's displayed
"final price" already has a shop voucher deducted; Pricee rebuilds the pre-voucher price so the voucher is applied once.

### Photo identification (Google Lens-style)

Photo search names the product with Google Cloud Vision **Web Detection** when a key is set, and otherwise falls
back to the local visual index and CLIP. To enable it:
1. In a Google Cloud project, enable billing and the **Cloud Vision API**.
2. Create an API key restricted to the Cloud Vision API.
3. Add it to `backend/.env`:

```
PRICEE_GOOGLE_VISION_API_KEY=...
PRICEE_GOOGLE_VISION_MONTHLY_LIMIT=900   # optional; the free tier is 1,000 images a month
```

Pricee prefers the title of a product page that other matching pages agree with, then Google's own best guess
when it names a brand. Listing and search pages and videos are used only as a last resort. Up to three other names
are offered as "Not right? Try:"; trying one doesn't call Google again. Once the monthly limit is reached, photo
search quietly uses the local identification until the next month. Photos are sent to Google only to identify
them, and Pricee doesn't store them.

### App (web + Android)

```powershell
cd app
npm install
copy .env.example .env      # EXPO_PUBLIC_API_URL=http://localhost:8000 for the web app
npx expo start --web        # edits appear in the browser straight away; no build needed
```

### Marketplace verification checks

Pricee behaves like one considerate shopper per marketplace (`backend/app/adapters/governor.py`):
- one request at a time per marketplace, a few seconds apart, within an hourly budget;
- each marketplace reuses one tab in the Pricee Chrome;
- results are fresh for an hour and kept for a day, so a busy or paused marketplace still contributes its
  saved results, labelled with their age.

If a marketplace still asks for a verification check or a login, Pricee:
1. pauses that marketplace (10 minutes, longer if it happens again);
2. brings its tab to the front of the Pricee Chrome;
3. shows a banner in the app and on the website.

Solve the check in that tab, and Pricee notices within seconds and resumes by itself. If you're away from the
PC, solve it remotely with Chrome Remote Desktop, or press **I've done it, check now** in the app.
Pricee never solves checks automatically.

If a marketplace keeps asking for checks or its login seems stuck, stop the backend and reset just that
marketplace in the Pricee Chrome. This clears its cookies and site data, closes Pricee's old tabs and opens its
login page for you to sign in again; other logins stay:

```powershell
cd backend
.venv\Scripts\python.exe scripts\reset_site.py shopee
```

Before a demo, run the connector canary. It makes one paced search per marketplace and reports the results,
the fields read and any check that is waiting:

```powershell
cd backend
.venv\Scripts\python.exe scripts\check_connectors.py --attach
```

### Using Pricee from other devices (any network)

The backend also serves the exported web app, so one address gives both the app and its API:
`http://127.0.0.1:8000` on this PC, or the tunnel address from any other PC, tablet or phone browser.
After changing the app, rebuild the export and restart the backend:

```powershell
cd app
npm run export:web          # writes app/dist-web, served by the backend at /
```

The phone and other devices reach the backend on this PC through a free Cloudflare quick tunnel, so it works on
any network (Wi-Fi or mobile data). This PC must stay on with the backend, the Pricee Chrome and the tunnel running.

```powershell
cd backend
.venv\Scripts\python.exe scripts\start_tunnel.py   # prints an https://….trycloudflare.com address and the access key
```

In a browser elsewhere, open the tunnel address and enter the access key when asked (it is kept in that browser).
In the Android app, open **Settings → Pricee server**, enter the address and the access key, and tap
**Test connection**.
The address changes each time the tunnel restarts; the key (`PRICEE_ACCESS_KEY` in `backend/.env`) does not.
Requests made directly on this PC never need the key; everything through the tunnel does.

The APK is built in the cloud with EAS (`npx eas-cli build -p android --profile preview`). After that, changes to
screens and logic reach installed phones without a rebuild: publish them with EAS Update and the app picks them up
the next time it is opened:

```powershell
cd app
npx eas-cli update --channel preview --message "what changed"
```

A new build is only needed for native changes: new native libraries, permissions, the icon or splash screen.

### Review insights and buying advice (version 2.0)

After the ranking, Pricee reads the reviews of the top three results and writes buying advice. **Rules decide every
fact**; a language model may only reword them, and any reworded text containing a number that is not in the facts is
discarded. Writers, in order:

| Writer | When | Setup |
|---|---|---|
| Claude | `PRICEE_ANTHROPIC_API_KEY` is set (billed per use; a Claude Pro subscription does not include the API) | `pip install -e ".[ai]"`; model `PRICEE_AI_MODEL` (default `claude-opus-5-5`) |
| Qwen2.5-1.5B-Instruct, locally on the CPU | the ML extra is installed (about 3 GB downloaded on first use) | `PRICEE_LOCAL_LLM_MODEL` (empty to turn it off) |
| Rules only | always available | none |

The card in the app says which writer produced the wording. The advice and review summaries follow the app's
language (`Accept-Language`: English, Malay or Chinese).

## Scope

Version 1.0 (the MVP) covers link and image search, multi-platform matching, landed-cost ranking, cost breakdown and
partial results. Version 2.0 adds TikTok Shop (five marketplaces), review insights and buying advice, a "too cheap"
warning, a basket of several products, Share to Pricee on Android, the interface in Bahasa Melayu and Chinese, and a
new logo. There are no user accounts; recent searches, the watchlist, the basket and settings stay on the device, and
there are no server-side price alerts.

Only publicly visible discounts and shop vouchers are applied automatically. Users can optionally enter their own
voucher amounts on the device.
