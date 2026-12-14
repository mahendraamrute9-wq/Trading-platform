"""System status, trading mode, and future broker adapter readiness endpoints."""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter

from app.brokers import get_broker_registry
from app.config import settings
from app.models.schemas import BrokerStatusItem, SystemStatusResponse
from app.services.scheduler import market_scheduler

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("/status", response_model=SystemStatusResponse)
def get_system_status() -> SystemStatusResponse:
    brokers = [BrokerStatusItem(**asdict(b)) for b in get_broker_registry()]
    return SystemStatusResponse(
        app=settings.APP_NAME,
        version=settings.APP_VERSION,
        trading_mode=settings.TRADING_MODE,
        live_trading_enabled=settings.LIVE_TRADING_ENABLED,
        paper_trading_badge="PAPER TRADING – ACTIVE",
        live_trading_badge="LIVE TRADING – COMING SOON",
        database_backend=settings.DATABASE_BACKEND,
        refresh_interval_seconds=settings.MARKET_REFRESH_INTERVAL_SECONDS,
        scheduler_running=market_scheduler.running,
        last_refresh_at=market_scheduler.last_refresh_at,
        last_refresh_error=market_scheduler.last_refresh_error,
        tracked_symbols_count=market_scheduler.tracked_symbols_count,
        brokers=brokers,
    )
