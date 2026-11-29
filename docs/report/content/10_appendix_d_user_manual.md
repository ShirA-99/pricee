# APPENDIX D: USER MANUAL

This manual has two parts. Part 1 is for the person who runs Pricee (installation and setup on a Windows PC). Part 2 is for shoppers. The figures referred to are in Chapter 4.

## D.1 PART 1: INSTALLATION AND SETUP GUIDE

### D.1.1 REQUIREMENTS

- Windows 10 or 11 PC with at least 8 GB of RAM (16 GB to use the local advice writer) and 3 GB of free disk space (7 GB with the local advice writer), connected to the internet.
- Python 3.12 or later, Node.js 22, Git and Google Chrome.
- Spare Shopee Malaysia, Taobao and TikTok accounts (marketplace terms restrict automated access, so personal accounts should not be used).
- Optional: a Google Cloud project with the Cloud Vision API enabled and an API key restricted to it (for Lens-style photo identification); an Anthropic API key (for buying advice worded by Claude, billed per use); an Expo account (to build the Android APK).

### D.1.2 INSTALL THE BACKEND

Open PowerShell in the `pricee\backend` folder and run:

```powershell caption="Code D.1: Installing the backend and the AI models"
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -e ".[ml,dev]"
python -m playwright install chromium
```

The AI models (about 700 MB) are downloaded automatically the first time the backend starts, and the local advice writer (Qwen2.5-1.5B-Instruct, about 3 GB) the first time advice is written; set `PRICEE_LOCAL_LLM_MODEL=` (empty) to use the rule-based advice only. To enable Google Cloud Vision, create `backend\.env` containing `PRICEE_GOOGLE_VISION_API_KEY=<your key>` (and optionally `PRICEE_GOOGLE_VISION_MONTHLY_LIMIT=900`). To have Claude word the advice, run `pip install -e ".[ai]"` and add `PRICEE_ANTHROPIC_API_KEY=<your key>` to the same file.

### D.1.3 START THE PRICEE CHROME AND LOG IN

```powershell caption="Code D.2: Starting the Pricee Chrome"
python scripts\start_chrome.py
```

A normal Chrome window opens on Pricee's own profile with the Shopee, Taobao and TikTok login pages. Log in to the spare accounts and leave the window open (it may be minimised). If a marketplace later shows a verification check, Pricee brings its tab to the front: solve it there and Pricee resumes by itself.

### D.1.4 START THE BACKEND

```powershell caption="Code D.3: Starting the backend attached to the Pricee Chrome"
$env:PRICEE_BROWSER_CDP_URL="http://127.0.0.1:9222"
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Check http://localhost:8000/api/health: all five platforms should show `"connected": true`. Before a demonstration, `python scripts\check_connectors.py --attach` makes one paced search per marketplace and reports the result. If a marketplace keeps asking for checks, stop the backend and run `python scripts\reset_site.py shopee` (or `taobao`, `tiktok`, `lazada`, `aliexpress`) to log in to that marketplace again.

### D.1.5 BUILD AND OPEN THE WEB APPLICATION

```powershell caption="Code D.4: Building the web application served by the backend"
cd ..\app
npm install
npm run export:web
```

Restart the backend, then open http://127.0.0.1:8000 in a browser on the PC. The backend serves both the app and its API at this address.

### D.1.6 USE PRICEE FROM A PHONE OR ANOTHER COMPUTER

```powershell caption="Code D.5: Starting the tunnel for remote access"
cd ..\backend
python scripts\start_tunnel.py
```

The script prints an `https://….trycloudflare.com` address and the access key. In a browser on another device, open that address and enter the key when asked. The PC must stay on, with the backend, the Pricee Chrome and the tunnel running; the address changes each time the tunnel restarts, but the key does not.

### D.1.7 INSTALL THE ANDROID APPLICATION

Install the APK built with `npx eas-cli build -p android --profile preview` (allow installation from this source when Android asks). Open Pricee, go to **Settings → Pricee server**, enter the tunnel address and the access key, and tap **Test connection** (Figure 4.19). Updates to screens are delivered automatically with `npx eas-cli update --channel preview`; a new APK is only needed when native features change (version 2.0 needs a new APK for the share target, the new logo and the languages).

## D.2 PART 2: SHOPPER'S GUIDE

### D.2.1 START A COMPARISON

Use the search bar at the top of every page (Figure 4.4):

- **By name:** type the product, for example "Anker power bank 10000mAh", and press Enter or tap Compare.
- **By link:** in the Shopee, Lazada or TikTok app, tap Share → Copy link on a product, then paste it into the search bar.
- **Share to Pricee (Android):** in the Shopee, Lazada or TikTok app, tap Share on a product and choose **Pricee**. The comparison starts at once. Sharing a photo to Pricee starts a photo search.
- **By photo:** tap the camera button and take a photo or choose one from the gallery (on a computer, choose a file, drag a photo onto the page or paste it with Ctrl+V), then tap **Search photo** (Figure 4.6).

### D.2.2 READ THE RESULTS

- The bars under the source card show each marketplace being searched; results appear as they arrive (Figure 4.7).
- The **Best deal** card shows the cheapest product that Pricee is confident is the same as yours, and its true total in ringgit. If a cheaper listing exists but might be a different model, the card tells you to check it.
- **Buying advice** under the Best deal explains the choice in a few sentences: the saving, a faster or better-rated option and its extra cost, and anything to check (Figure 4.21). The line at the bottom says whether the wording came from Pricee's rules or an AI writer.
- **Review insights** on the top three results show the rating, how the stars are spread, and what buyers praise or complain about (Figure 4.22).
- **Too cheap? Check it** marks a listing that costs far less than the other matches. It may be fake, used or a different variant, so Pricee never recommends it.
- Tap a result to see its **cost breakdown**: item price, discount, vouchers, SST, shipping and the true total. "Estimated" next to shipping means the seller did not state it and Pricee used typical rates.
- **Strong**, **Possible** and **Low** show how sure Pricee is that a listing is your product. Tap **Why this match?** to see the photo, title, specification and brand/model scores and reasons such as "Same model code" or "Different capacity" (Figure 4.8). Treat Low matches as probably different products.
- Use the chips to show only official stores, 4 stars and up, ships from Malaysia or free shipping, and the sort menu to order by lowest total, fastest delivery or top rating. Switch to the table view to see every cost in columns (Figure 4.9).

### D.2.3 PHOTO NOT RECOGNISED?

If the name under your photo is wrong, choose one of the names under **Not right? Try:** (Figures 4.11 and 4.12). Pricee searches again with that name and still compares every result with your photo.

### D.2.4 COMPARE, ADD VOUCHERS AND BUY

- Tick **Compare** on up to three results, then tap **Compare** in the tray to see them side by side (Figure 4.13).
- If you have a voucher in your own marketplace account, open **My vouchers** and enter its amount for that marketplace. The ranking updates immediately (Figure 4.14).
- Tap **Buy on …** to open the listing. On Android it opens in the marketplace's app if it is installed, so you check out with your own account.

### D.2.5 BASKET

To buy several products, tap **Add to basket** on each comparison, then open **Basket** (Figure 4.23). Pricee shows the cheapest way to buy them all, across marketplaces or from one marketplace, including shipping saved when two products come from the same seller. Tap **Buy** on each line to order it, or **Refresh all prices** to check the prices again.

### D.2.6 RECENT SEARCHES AND PRICE WATCH

Your last 20 comparisons are under **Recent** (Figure 4.15). To follow a price, tap **Watch price** on a result page; on the **Watching** tab, tap **Check again** whenever you like to add a new price to its history (Figure 4.16). Both are stored only on your device.

### D.2.7 SETTINGS AND PROBLEMS

- **Settings → Appearance** switches between light, dark or the system setting.
- **Settings → Language** switches the whole app between English, Bahasa Melayu and 中文 (Figure 4.24). The buying advice and review insights follow the language too.
- "Cannot reach the Pricee server": check the server address and access key under Settings and tap Test connection.
- A marketplace shows "Needs a check": the person running Pricee must solve a verification check in the Pricee Chrome. The other marketplaces are still compared, and saved results (with their age) may be used meanwhile.
- Prices, discounts and delivery fees change often. Always check the seller's page before you buy.
