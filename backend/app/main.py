"""FastAPI entrypoint for TradeMind AI."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import repo
from app.routers import ai, auth, stocks, trading, watchlist

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "AI-powered Indian stock market analysis (NSE/BSE) & virtual paper trading platform. "
        "All predictions are experimental estimates, not financial advice."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

repo.init_schema()

app.include_router(auth.router)
app.include_router(stocks.router)
app.include_router(ai.router)
app.include_router(trading.router)
app.include_router(watchlist.router)


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "database_backend": settings.DATABASE_BACKEND,
        "market_mode": "paper_trading_only",
    }
