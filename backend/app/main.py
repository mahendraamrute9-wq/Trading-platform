"""FastAPI entrypoint for TradeMind AI."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import repo
from app.routers import admin, ai, auth, stocks, stream, system, trading, watchlist
from app.services.scheduler import market_scheduler


@asynccontextmanager
async def lifespan(_app: FastAPI):
    repo.init_schema()
    if settings.ENABLE_BACKGROUND_SCHEDULER:
        market_scheduler.start()
    try:
        yield
    finally:
        await market_scheduler.stop()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "AI-powered Indian stock market analysis (NSE/BSE) & virtual paper trading platform. "
        "Paper trading is the only active mode. All predictions are experimental estimates."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(stocks.router)
app.include_router(ai.router)
app.include_router(trading.router)
app.include_router(watchlist.router)
app.include_router(stream.router)
app.include_router(system.router)


@app.get("/api/health")
def health_check() -> dict[str, object]:
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "trading_mode": settings.TRADING_MODE,
        "live_trading_enabled": settings.LIVE_TRADING_ENABLED,
        "database_backend": settings.DATABASE_BACKEND,
        "market_mode": "paper_trading_only",
        "scheduler_running": market_scheduler.running,
    }
