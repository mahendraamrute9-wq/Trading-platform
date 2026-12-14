"""Server-Sent Events (SSE) stream for automatic 60-second market & AI updates."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import AsyncIterator

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from app.config import settings
from app.services.scheduler import market_scheduler

router = APIRouter(prefix="/api/stream", tags=["stream"])


def _format_sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.get("/market")
async def stream_market_updates(request: Request) -> StreamingResponse:
    queue = market_scheduler.subscribe()

    async def event_generator() -> AsyncIterator[str]:
        try:
            yield "retry: 5000\n\n"
            yield _format_sse(
                "connected",
                {
                    "trading_mode": settings.TRADING_MODE,
                    "live_trading_enabled": settings.LIVE_TRADING_ENABLED,
                    "refresh_interval_seconds": settings.MARKET_REFRESH_INTERVAL_SECONDS,
                    "last_refresh_at": market_scheduler.last_refresh_at,
                    "server_time": datetime.now(timezone.utc).isoformat(),
                },
            )
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=25.0)
                    yield _format_sse(msg["event"], msg["data"])
                except asyncio.TimeoutError:
                    yield _format_sse(
                        "heartbeat",
                        {
                            "server_time": datetime.now(timezone.utc).isoformat(),
                            "last_refresh_at": market_scheduler.last_refresh_at,
                        },
                    )
        finally:
            market_scheduler.unsubscribe(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
