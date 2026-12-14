"""Application configuration for TradeMind AI."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SAMPLE_DATA_DIR = BASE_DIR / "sample_data"

DATA_DIR.mkdir(parents=True, exist_ok=True)
SAMPLE_DATA_DIR.mkdir(parents=True, exist_ok=True)


class Settings:
    APP_NAME: str = "TradeMind AI"
    APP_VERSION: str = "2.0.0"

    # Trading mode enforcement: PAPER TRADING is the only active mode
    TRADING_MODE: str = "PAPER"
    LIVE_TRADING_ENABLED: bool = False

    # Database configuration (SQLite default; architecture ready for Supabase)
    DATABASE_BACKEND: str = os.getenv("DATABASE_BACKEND", "sqlite")
    SQLITE_DB_PATH: Path = Path(os.getenv("SQLITE_DB_PATH", str(DATA_DIR / "trademind.db")))

    # Future Supabase configuration placeholders (never exposed to frontend)
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
    SUPABASE_KEY: str = os.getenv("SUPABASE_KEY", "")

    # Future Broker API placeholders (disabled in paper trading mode; never exposed to frontend)
    ZERODHA_API_KEY: str = os.getenv("ZERODHA_API_KEY", "")
    UPSTOX_CLIENT_ID: str = os.getenv("UPSTOX_CLIENT_ID", "")
    ANGELONE_API_KEY: str = os.getenv("ANGELONE_API_KEY", "")

    # Auth configuration (local HMAC-SHA256 JWT - no paid auth service needed)
    JWT_SECRET: str = os.getenv("TRADEMIND_JWT_SECRET", "trademind-local-dev-secret-change-in-prod")
    JWT_EXPIRY_HOURS: int = 72

    # Paper trading & risk management defaults
    INITIAL_VIRTUAL_BALANCE: float = 100_000.0  # ₹1,00,000.00 INR
    MAX_ORDER_VALUE_INR: float = float(os.getenv("MAX_ORDER_VALUE_INR", "50000.0"))
    MAX_ORDER_QUANTITY: int = int(os.getenv("MAX_ORDER_QUANTITY", "10000"))
    MAX_POSITION_EXPOSURE_PCT: float = float(os.getenv("MAX_POSITION_EXPOSURE_PCT", "50.0"))
    MAX_OPEN_POSITIONS: int = int(os.getenv("MAX_OPEN_POSITIONS", "15"))
    DEFAULT_BACKTEST_TX_COST_BPS: float = 10.0  # 0.10% per side (simulated STT/brokerage)

    # Market data cache TTLs & 60-second automatic refresh scheduler
    PRICE_CACHE_TTL_SECONDS: int = int(os.getenv("PRICE_CACHE_TTL_SECONDS", "60"))
    STALE_CACHE_THRESHOLD_SECONDS: int = int(os.getenv("STALE_CACHE_THRESHOLD_SECONDS", "300"))
    MARKET_REFRESH_INTERVAL_SECONDS: int = int(os.getenv("MARKET_REFRESH_INTERVAL_SECONDS", "60"))
    ENABLE_BACKGROUND_SCHEDULER: bool = os.getenv("ENABLE_BACKGROUND_SCHEDULER", "true").lower() == "true"
    DEFAULT_PREDICTION_HORIZON_DAYS: int = 5

    # CORS origins for Vite dev server + optional comma-separated deployed frontend URLs
    CORS_ORIGINS: list[str] = [
        origin.strip().rstrip("/")
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000",
        ).split(",")
        if origin.strip()
    ]
    FRONTEND_URL: str = os.getenv("FRONTEND_URL", "").strip().rstrip("/")
    if FRONTEND_URL and FRONTEND_URL not in CORS_ORIGINS:
        CORS_ORIGINS.append(FRONTEND_URL)

    # Allow Vercel production and preview deployment origins by default
    CORS_ORIGIN_REGEX: str = os.getenv(
        "CORS_ORIGIN_REGEX",
        r"^https://([a-zA-Z0-9-]+\.)*vercel\.app$",
    )


settings = Settings()
