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
    APP_VERSION: str = "1.0.0"

    # Database configuration (SQLite default; architecture ready for Supabase)
    DATABASE_BACKEND: str = os.getenv("DATABASE_BACKEND", "sqlite")
    SQLITE_DB_PATH: Path = Path(os.getenv("SQLITE_DB_PATH", str(DATA_DIR / "trademind.db")))

    # Future Supabase configuration placeholders (not required in free/local mode)
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
    SUPABASE_KEY: str = os.getenv("SUPABASE_KEY", "")

    # Auth configuration (local HMAC-SHA256 JWT - no paid auth service needed)
    JWT_SECRET: str = os.getenv("TRADEMIND_JWT_SECRET", "trademind-local-dev-secret-change-in-prod")
    JWT_EXPIRY_HOURS: int = 72

    # Paper trading defaults
    INITIAL_VIRTUAL_BALANCE: float = 100_000.0  # ₹1,00,000.00 INR
    DEFAULT_BACKTEST_TX_COST_BPS: float = 10.0  # 0.10% per side (simulated STT/brokerage)

    # Market data cache TTLs (seconds)
    PRICE_CACHE_TTL_SECONDS: int = 300  # 5 minutes for delayed quotes/bars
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
