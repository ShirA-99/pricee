# Pricee

AI cross-platform product matching and price comparison for Malaysian e-commerce.

Paste a Shopee or Lazada product link, or upload a product photo. Pricee finds the same product on
**Shopee MY, Lazada MY, Taobao, AliExpress and TikTok Shop MY** and ranks the results by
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
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Check http://localhost:8000/api/health and the API docs at http://localhost:8000/docs.

**Demo mode.** Run `$env:PRICEE_DEMO_MODE="true"` before `uvicorn` to serve sample listings (AirPods, based on the
UI mock-up) from all five platforms. Use it for UI work or as a fallback in presentations. Demo listings are
prefixed `[DEMO]` and the app shows a banner. Never use demo mode for evaluation.

Run the tests with `pytest`.

### App (web + Android)

```powershell
cd app
npm install
copy .env.example .env      # set EXPO_PUBLIC_API_URL to your PC's LAN IP for Android
npx expo start              # press w for web, or scan the QR code with Expo Go on Android
```

## Scope (MVP)

The MVP covers link and image search, five-platform matching, landed-cost ranking, cost breakdown and partial results.
There are no user accounts, history, saved items or price alerts.

Only publicly visible discounts and shop vouchers are applied automatically. Users can optionally enter their own
voucher amounts on the device.
