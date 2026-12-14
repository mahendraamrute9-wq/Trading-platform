# TradeMind AI — Indian Stock Market Analysis & Paper Trading Platform

**TradeMind AI** is a free, full-stack financial technology web application for analysing Indian stock market equities (**NSE** `.NS` and **BSE** `.BO`) using technical indicators and Scikit-learn Random Forest directional models, combined with a **₹1,00,000 virtual paper trading simulator**.

> **Important Disclaimer:** All AI predictions, probabilities, and BUY/SELL/HOLD signals are **experimental statistical estimates** generated from historical price data. They are **not financial advice** and **not guaranteed outcomes**. Paper trading uses **virtual ₹ INR only** with zero real-money execution.

---

## Features & Modules

1. **Landing Page**: Dark-themed TradingView/Groww/Kite-inspired fintech introduction with login, registration, and market exploration.
2. **User Dashboard**: Virtual cash balance, total portfolio value, daily simulated P&L, unrealised/realised P&L, Indian market overview (`^NSEI`, `^BSESN`, major NSE/BSE equities), and watchlist snapshot.
3. **Indian Stock Search & Explorer**: Search curated NSE (`.NS`) and BSE (`.BO`) equities or look up any valid Yahoo Finance Indian ticker. Interactive **TradingView Lightweight Charts** candlestick + volume charts with SMA(20), EMA(20), SMA(50), RSI(14), and MACD(12,26,9).
4. **AI Prediction Engine**:
   - Computes strictly backward-looking technical indicators (`RSI_14`, `MACD`, `SMA_20`, `SMA_50`, `EMA_12/20/26`, rolling returns, volatility, volume ratio, Bollinger position).
   - Trains a `RandomForestClassifier` strictly on historical bars where the future horizon outcome is already realized (`t + horizon <= latest_bar`)—**zero look-ahead bias**.
   - Outputs `BUY`, `SELL`, or `HOLD` signals, directional probabilities, model confidence, prediction horizon, and plain-English feature explanations.
5. **Paper Trading Simulator**:
   - Every new account starts with **₹1,00,000.00** virtual INR.
   - Supports simulated `BUY` and `SELL` orders at the latest available price.
   - Calculates weighted-average purchase price, holdings, realised P&L, unrealised P&L, daily simulated P&L, and full transaction history.
6. **AI Performance & Walk-Forward Backtesting**:
   - Out-of-sample expanding-window walk-forward evaluation (`i + horizon <= t_eval` at every step).
   - Reports directional accuracy, precision, recall, F1, ROC-AUC, confusion matrix, recent correct/incorrect predictions, and a backtest equity curve vs Buy & Hold **including configurable transaction costs (bps per side)**.
7. **Watchlist**: Add/remove NSE & BSE stocks, inspect latest available prices, data freshness badges, and quick AI signals.

---

## Tech Stack (100% Free & Local-First)

- **Frontend**: React 18, Vite, Tailwind CSS, TradingView Lightweight Charts (`lightweight-charts`)
- **Backend**: Python 3.12, FastAPI, Uvicorn, Pandas, NumPy, Scikit-learn, `yfinance`
- **Database**: SQLite (with an abstract `DatabaseRepository` layer in `backend/app/database/base.py` ready for future Supabase/Postgres integration)

---

## Market Data Transparency

Every quote, chart, and prediction carries explicit `data_source` metadata:
- `yfinance_delayed`: Delayed Yahoo Finance market data (~15 min exchange delay for NSE/BSE).
- `sqlite_cache`: Cached Yahoo Finance snapshot stored in SQLite (used within TTL or if Yahoo Finance is temporarily unreachable).
- `sample_historical_csv`: Offline historical CSV dataset from `backend/sample_data/` for testing or offline environments.

---

## Installation & Running Locally

### 1. Backend Setup (FastAPI + Python)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

API documentation will be available at `http://127.0.0.1:8000/docs`.

### 2. Frontend Setup (React + Vite)

In a separate terminal:

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests to `http://127.0.0.1:8000`.

### 3. Refresh Sample Historical Datasets (Optional)

```powershell
cd backend
.venv\Scripts\python.exe scripts/fetch_sample_data.py
```

### 4. Running Tests

```powershell
cd backend
.venv\Scripts\pytest.exe -v
```

### 5. Deploying the Backend on Render

The backend pins **Python 3.12.8** via `backend/.python-version` so all scientific dependencies (`pandas`, `numpy`, `scikit-learn`, `pydantic-core`, `yfinance`) install from prebuilt Linux `cp312` wheels without compiling from source.

Recommended Render Web Service settings:
- **Root Directory**: `backend`
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Environment Variables**:
  - `PYTHON_VERSION=3.12.8` (optional if `Root Directory` is `backend`, recommended if deploying from repo root)
  - `CORS_ORIGINS=https://your-custom-domain.com` (optional; `https://*.vercel.app` origins are already allowed by `CORS_ORIGIN_REGEX`)
  - `TRADEMIND_JWT_SECRET=<your-random-secret>`
  - `MARKET_REFRESH_INTERVAL_SECONDS=60` (automatic 60s background refresh interval)
  - `PRICE_CACHE_TTL_SECONDS=60` & `STALE_CACHE_THRESHOLD_SECONDS=300`
  - `MAX_ORDER_VALUE_INR=50000` & `MAX_POSITION_EXPOSURE_PCT=50` & `MAX_OPEN_POSITIONS=15`
  - `ENABLE_BACKGROUND_SCHEDULER=true`
  - **Supabase Authentication & PostgreSQL RLS**:
    - `DATABASE_BACKEND=supabase` & `AUTH_PROVIDER=supabase` (auto-enabled when `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, and `SUPABASE_SECRET_KEY` are set)
    - `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` (`sb_publishable_...` or legacy `SUPABASE_ANON_KEY`), `SUPABASE_SECRET_KEY` (`sb_secret_...` or legacy `SUPABASE_SERVICE_ROLE_KEY`) — kept strictly server-side; apply `backend/app/database/supabase_schema.sql` in Supabase SQL Editor for tables, triggers, and RLS policies.
  - **Admin & Password Reset**:
    - `ADMIN_EMAILS=admin@yourdomain.com` (comma-separated emails granted `admin` role on signup for `/admin` user access management)
    - `PASSWORD_RESET_REDIRECT_URL=https://your-vercel-app.vercel.app/auth?mode=reset`
    - Optional SMTP for local auth mode: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`
  - Future Broker Placeholders (kept server-side, live trading disabled): `ZERODHA_API_KEY`, `UPSTOX_CLIENT_ID`, `ANGELONE_API_KEY`

### 6. Deploying the Frontend on Vercel

- **Root Directory**: `frontend`
- **Framework Preset**: `Vite`
- **Build Command**: `npm run build`
- **Output Directory**: `dist`
- **Environment Variables**:
  - `VITE_API_URL=https://<your-render-service>.onrender.com` (required so `/api/auth/register`, `/api/auth/login`, and all API calls target Render instead of the Vercel origin)

`frontend/vercel.json` includes an SPA fallback rewrite so refreshing client routes (`/auth`, `/dashboard`, `/stocks/:symbol`, etc.) loads `index.html` cleanly.

---

## Future Supabase Integration

`backend/app/database/base.py` defines `DatabaseRepository`. To migrate from SQLite to Supabase:
1. Implement `SupabaseRepository(DatabaseRepository)` using `supabase-py` or PostgreSQL.
2. Set `DATABASE_BACKEND=supabase`, `SUPABASE_URL`, and `SUPABASE_KEY` in your environment.
3. Return `SupabaseRepository()` in `backend/app/database/__init__.py`.
