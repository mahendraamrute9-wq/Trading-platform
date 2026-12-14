"""Central 60-second market data refresh scheduler and SSE broadcast manager."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Optional

from app.config import settings
from app.database import repo
from app.services import ai_engine, market_data
from app.services.paper_trading import evaluate_pending_orders_and_triggers

logger = logging.getLogger(__name__)

CORE_TRACKED_SYMBOLS: tuple[str, ...] = (
    "^NSEI",
    "^BSESN",
    "RELIANCE.NS",
    "TCS.NS",
    "INFY.NS",
    "HDFCBANK.NS",
    "ICICIBANK.NS",
    "SBIN.NS",
    "RELIANCE.BO",
)


class MarketScheduler:
    def __init__(self) -> None:
        self._task: Optional[asyncio.Task[None]] = None
        self._stop_event = asyncio.Event()
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()
        self.running: bool = False
        self.last_refresh_at: Optional[str] = None
        self.last_refresh_error: Optional[str] = None
        self.tracked_symbols_count: int = len(CORE_TRACKED_SYMBOLS)

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=32)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[dict[str, Any]]) -> None:
        self._subscribers.discard(q)

    async def broadcast(self, event_type: str, payload: dict[str, Any]) -> None:
        if not self._subscribers:
            return
        message = {"event": event_type, "data": payload}
        stale: list[asyncio.Queue[dict[str, Any]]] = []
        for q in list(self._subscribers):
            try:
                if q.full():
                    try:
                        q.get_nowait()
                    except asyncio.QueueEmpty:
                        pass
                q.put_nowait(message)
            except Exception:
                stale.append(q)
        for q in stale:
            self._subscribers.discard(q)

    def _collect_symbols(self) -> list[str]:
        try:
            user_syms = repo.get_tracked_symbols()
        except Exception:
            user_syms = []
        combined = sorted(set(CORE_TRACKED_SYMBOLS) | set(user_syms))
        self.tracked_symbols_count = len(combined)
        return combined

    def _refresh_cycle_sync(self) -> dict[str, Any]:
        symbols = self._collect_symbols()
        quotes_summary: list[dict[str, Any]] = []
        ai_updates: list[dict[str, Any]] = []
        order_events: list[dict[str, Any]] = []
        errors: list[str] = []

        for sym in symbols:
            try:
                quote = market_data.get_stock_info(sym, force_refresh=True)
                quotes_summary.append(
                    {
                        "symbol": quote["symbol"],
                        "latest_price": quote["latest_price"],
                        "change": quote["change"],
                        "change_percent": quote["change_percent"],
                        "data_source": quote["data_source"],
                        "freshness_status": quote["freshness_status"],
                        "fetched_at": quote["fetched_at"],
                        "last_bar_date": quote["last_bar_date"],
                    }
                )

                # Evaluate pending LIMIT / STOP_LOSS / TAKE_PROFIT orders for equity symbols
                if not sym.startswith("^"):
                    triggered = evaluate_pending_orders_and_triggers(repo, sym, quote)
                    order_events.extend(triggered)

                    # Refresh AI prediction for active non-index symbols when valid data arrived
                    if quote["data_source"] in {"yfinance_delayed", "sqlite_cache"}:
                        try:
                            pred = ai_engine.predict_stock(
                                sym, horizon_days=settings.DEFAULT_PREDICTION_HORIZON_DAYS, persist=True
                            )
                            ai_updates.append(
                                {
                                    "symbol": pred["symbol"],
                                    "signal": pred["signal"],
                                    "confidence": pred["confidence"],
                                    "as_of_date": pred["as_of_date"],
                                    "data_source": pred["data_source"],
                                    "freshness_status": pred["freshness_status"],
                                }
                            )
                        except Exception:
                            pass
            except Exception as exc:
                errors.append(f"{sym}: {exc}")

        now_iso = datetime.now(timezone.utc).isoformat()
        self.last_refresh_at = now_iso
        self.last_refresh_error = "; ".join(errors[:3]) if errors else None
        return {
            "refreshed_at": now_iso,
            "interval_seconds": settings.MARKET_REFRESH_INTERVAL_SECONDS,
            "symbols_refreshed": len(quotes_summary),
            "quotes": quotes_summary,
            "ai_updates": ai_updates,
            "order_events": order_events,
            "errors": errors,
        }

    async def run_once(self) -> dict[str, Any]:
        result = await asyncio.to_thread(self._refresh_cycle_sync)
        await self.broadcast("market_update", result)
        return result

    async def _loop(self) -> None:
        self.running = True
        logger.info(
            "MarketScheduler started (refresh every %ss)",
            settings.MARKET_REFRESH_INTERVAL_SECONDS,
        )
        # Small initial delay so app startup completes cleanly first
        try:
            await asyncio.wait_for(self._stop_event.wait(), timeout=2.0)
            return
        except asyncio.TimeoutError:
            pass

        while not self._stop_event.is_set():
            try:
                await self.run_once()
            except Exception as exc:
                self.last_refresh_error = str(exc)
                logger.warning("Scheduler cycle error: %s", exc)

            try:
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    timeout=max(10, settings.MARKET_REFRESH_INTERVAL_SECONDS),
                )
            except asyncio.TimeoutError:
                continue

        self.running = False

    def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._loop(), name="trademind-market-scheduler")

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task:
            try:
                await asyncio.wait_for(self._task, timeout=5.0)
            except asyncio.TimeoutError:
                self._task.cancel()
            self._task = None
        self.running = False


market_scheduler = MarketScheduler()
