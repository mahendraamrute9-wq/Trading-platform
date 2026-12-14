"""Application configuration for TradeMind AI."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SAMPLE_DATA_DIR = BASE_DIR / "sample_data"

DATA_DIR.mkdir(parents=True, exist_ok=True)
SAMPLE_DATA_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_TRADING_PREFERENCES: dict[str, object] = {
    "default_exchange": "NSE",
    "default_horizon_days": 5,
    "default_order_type": "MARKET",
    "default_timeframe": "6mo",
    "show_sma20": True,
    "show_ema20": True,
    "show_sma50": False,
}


class Settings:
    APP_NAME: str = "TradeMind AI"
    APP_VERSION: str = "2.2.0"

    # Trading mode enforcement: PAPER TRADING is the only active mode
    TRADING_MODE: str = "PAPER"
    LIVE_TRADING_ENABLED: bool = False

    # Supabase configuration (supports modern Publishable/Secret keys and legacy anon/service_role keys)
    # Never exposed to frontend.
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    SUPABASE_PUBLISHABLE_KEY: str = (
        os.getenv("SUPABASE_PUBLISHABLE_KEY")
        or os.getenv("SUPABASE_ANON_KEY")
        or os.getenv("SUPABASE_KEY")
        or ""
    ).strip()
    SUPABASE_SECRET_KEY: str = (
        os.getenv("SUPABASE_SECRET_KEY")
        or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        or ""
    ).strip()

    # Backward-compatible aliases
    SUPABASE_ANON_KEY: str = SUPABASE_PUBLISHABLE_KEY
    SUPABASE_SERVICE_ROLE_KEY: str = SUPABASE_SECRET_KEY

    # Database backend: uses Supabase PostgreSQL when SUPABASE_URL + SUPABASE_SECRET_KEY are configured
    DATABASE_BACKEND: str = os.getenv(
        "DATABASE_BACKEND",
        "supabase" if (SUPABASE_URL and SUPABASE_SECRET_KEY) else "sqlite",
    ).lower()
    SQLITE_DB_PATH: Path = Path(os.getenv("SQLITE_DB_PATH", str(DATA_DIR / "trademind.db")))

    # Authentication provider: uses Supabase Auth when SUPABASE_URL + Publishable/Anon key are configured
    AUTH_PROVIDER: str = os.getenv(
        "AUTH_PROVIDER",
        "supabase" if (SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY) else "local",
    ).lower()

    # Future Broker API placeholders (disabled in paper trading mode; never exposed to frontend)
    ZERODHA_API_KEY: str = os.getenv("ZERODHA_API_KEY", "")
    UPSTOX_CLIENT_ID: str = os.getenv("UPSTOX_CLIENT_ID", "")
    ANGELONE_API_KEY: str = os.getenv("ANGELONE_API_KEY", "")

    # Auth configuration (local HMAC-SHA256 JWT - no paid auth service needed)
    JWT_SECRET: str = os.getenv("TRADEMIND_JWT_SECRET", "trademind-local-dev-secret-change-in-prod")
    JWT_EXPIRY_HOURS: int = 72
    PASSWORD_RESET_EXPIRY_MINUTES: int = 15
    PASSWORD_RESET_REDIRECT_URL: str = os.getenv(
        "PASSWORD_RESET_REDIRECT_URL", "http://localhost:5173/auth?mode=reset"
    )
    ADMIN_USERNAMES: set[str] = {
        u.strip().lower()
        for u in os.getenv("ADMIN_USERNAMES", os.getenv("ADMIN_EMAILS", "")).split(",")
        if u.strip()
    }
    ADMIN_EMAILS: set[str] = ADMIN_USERNAMES

    # Optional SMTP email settings for local password reset delivery
    SMTP_HOST: str = os.getenv("SMTP_HOST", "")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER: str = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM: str = os.getenv("SMTP_FROM", "noreply@trademind.local")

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
