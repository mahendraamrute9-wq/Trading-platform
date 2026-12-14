"""Tests for upgraded TradeMind AI features: Limit/SL/TP orders, Risk Manager, Brokers, and 60s Scheduler."""

from __future__ import annotations

import asyncio
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from app.brokers import future_brokers
from app.brokers.base import BrokerDisabledError
from app.config import settings
from app.database.sqlite_repo import SQLiteRepository
from app.services import market_data
from app.services.auth_service import hash_password
from app.services.paper_trading import (
    PaperTradingError,
    build_portfolio_summary,
    cancel_paper_order,
    evaluate_pending_orders_and_triggers,
    execute_paper_order,
)
from app.services.scheduler import MarketScheduler


def _quote_fn(prices: dict[str, tuple[float, float]]):
    def _lookup(symbol: str):
        latest, prev = prices[symbol]
        return {
            "symbol": symbol,
            "name": f"{symbol} Ltd",
            "exchange": "NSE",
            "sector": "Testing",
            "latest_price": latest,
            "previous_close": prev,
            "data_source": "yfinance_delayed",
            "freshness_status": "DELAYED",
            "fetched_at": "2026-12-14T09:00:00+00:00",
            "last_bar_date": "2026-12-14",
        }

    return _lookup


def test_limit_order_reservation_fill_and_cancellation(tmp_path: Path) -> None:
    repo = SQLiteRepository(db_path=tmp_path / "orders.db")
    user = repo.create_user(
        full_name="Kabir Rao",
        email="kabir@example.com",
        password_hash=hash_password("Secret123!"),
        initial_balance=settings.INITIAL_VIRTUAL_BALANCE,
    )
    uid = user["id"]
    prices = {"RELIANCE.NS": (1300.0, 1290.0)}

    # Place BUY LIMIT @ ₹1,200 for 10 shares -> ₹12,000 reserved while PENDING
    res_pending = execute_paper_order(
        repo=repo,
        user_id=uid,
        symbol="RELIANCE.NS",
        side="BUY",
        quantity=10,
        order_type="LIMIT",
        limit_price=1200.0,
        quote_lookup=_quote_fn(prices),
    )
    assert res_pending["order"]["status"] == "PENDING"
    assert res_pending["transaction"] is None

    pf = build_portfolio_summary(repo, uid, quote_lookup=_quote_fn(prices))
    assert pf["reserved_funds"] == pytest.approx(12_000.0)
    assert pf["available_funds"] == pytest.approx(88_000.0)

    # Cancel the pending order -> reserved funds released
    cancel_res = cancel_paper_order(repo, uid, res_pending["order"]["id"])
    assert cancel_res["order"]["status"] == "CANCELLED"
    pf_after_cancel = build_portfolio_summary(repo, uid, quote_lookup=_quote_fn(prices))
    assert pf_after_cancel["reserved_funds"] == pytest.approx(0.0)
    assert pf_after_cancel["available_funds"] == pytest.approx(100_000.0)

    # Place another BUY LIMIT @ ₹1,250 and simulate market drop to ₹1,240
    res_limit2 = execute_paper_order(
        repo=repo,
        user_id=uid,
        symbol="RELIANCE.NS",
        side="BUY",
        quantity=10,
        order_type="LIMIT",
        limit_price=1250.0,
        quote_lookup=_quote_fn(prices),
    )
    assert res_limit2["order"]["status"] == "PENDING"

    prices["RELIANCE.NS"] = (1240.0, 1290.0)
    events = evaluate_pending_orders_and_triggers(repo, "RELIANCE.NS", _quote_fn(prices)("RELIANCE.NS"))
    assert len(events) == 1
    assert "filled" in events[0]["message"]

    pf_filled = build_portfolio_summary(repo, uid, quote_lookup=_quote_fn(prices))
    assert len(pf_filled["holdings"]) == 1
    assert pf_filled["holdings"][0]["quantity"] == 10
    assert pf_filled["holdings"][0]["average_price"] == pytest.approx(1240.0)


def test_stop_loss_and_take_profit_triggers(tmp_path: Path) -> None:
    repo = SQLiteRepository(db_path=tmp_path / "sltp.db")
    user = repo.create_user(
        full_name="Meera Joshi",
        email="meera@example.com",
        password_hash=hash_password("Secret123!"),
        initial_balance=settings.INITIAL_VIRTUAL_BALANCE,
    )
    uid = user["id"]
    prices = {"TCS.NS": (2600.0, 2580.0)}

    # Buy 10 shares with attached Stop-Loss ₹2,500 and Take-Profit ₹2,800
    res = execute_paper_order(
        repo=repo,
        user_id=uid,
        symbol="TCS.NS",
        side="BUY",
        quantity=10,
        order_type="MARKET",
        stop_loss_price=2500.0,
        take_profit_price=2800.0,
        quote_lookup=_quote_fn(prices),
    )
    assert res["order"]["status"] == "FILLED"

    # Price drops to ₹2,490 -> STOP_LOSS triggers automatic virtual exit
    prices["TCS.NS"] = (2490.0, 2600.0)
    events = evaluate_pending_orders_and_triggers(repo, "TCS.NS", _quote_fn(prices)("TCS.NS"))
    assert len(events) == 1
    assert "STOP_LOSS" in events[0]["message"]

    pf = build_portfolio_summary(repo, uid, quote_lookup=_quote_fn(prices))
    assert pf["holdings"] == []
    assert pf["realised_pnl"] == pytest.approx(-1100.0)  # (2490 - 2600) * 10


def test_risk_management_limits_enforced(tmp_path: Path) -> None:
    repo = SQLiteRepository(db_path=tmp_path / "risk.db")
    user = repo.create_user(
        full_name="Vikram Sen",
        email="vikram@example.com",
        password_hash=hash_password("Secret123!"),
        initial_balance=settings.INITIAL_VIRTUAL_BALANCE,
    )
    uid = user["id"]
    prices = {"INFY.NS": (1500.0, 1490.0)}

    # Single-order value > MAX_ORDER_VALUE_INR (₹50,000): 40 * 1500 = ₹60,000
    with pytest.raises(PaperTradingError, match="risk limit"):
        execute_paper_order(
            repo=repo,
            user_id=uid,
            symbol="INFY.NS",
            side="BUY",
            quantity=40,
            quote_lookup=_quote_fn(prices),
        )

    # First valid order ₹45,000 (45% exposure < 50%), second ₹15,000 pushes exposure to 60% > 50%
    execute_paper_order(
        repo=repo, user_id=uid, symbol="INFY.NS", side="BUY", quantity=30, quote_lookup=_quote_fn(prices)
    )
    with pytest.raises(PaperTradingError, match="Position exposure risk limit"):
        execute_paper_order(
            repo=repo, user_id=uid, symbol="INFY.NS", side="BUY", quantity=10, quote_lookup=_quote_fn(prices)
        )


def test_future_brokers_remain_disabled() -> None:
    assert len(future_brokers) == 3
    for broker in future_brokers:
        caps = broker.capabilities()
        assert caps.status == "COMING_SOON"
        assert caps.live_trading_enabled is False
        with pytest.raises(BrokerDisabledError):
            broker.place_order(symbol="RELIANCE.NS", side="BUY", quantity=1)


def test_scheduler_60s_refresh_cycle_and_sse_broadcast(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_repo = SQLiteRepository(db_path=tmp_path / "sched.db")
    import app.services.scheduler as sched_mod
    import app.services.ai_engine as ai_mod

    monkeypatch.setattr(sched_mod, "repo", test_repo)
    monkeypatch.setattr(ai_mod, "repo", test_repo)

    rng = np.random.default_rng(11)
    n_bars = 160
    dates = pd.bdate_range("2026-01-01", periods=n_bars).strftime("%Y-%m-%d")
    close = 1200.0 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, size=n_bars)))
    df = pd.DataFrame(
        {
            "date": dates,
            "open": close,
            "high": close * 1.01,
            "low": close * 0.99,
            "close": close,
            "volume": np.full(n_bars, 1_500_000.0),
        }
    )

    def fake_fetch(symbol: str, force_refresh: bool = False):
        norm = market_data.normalize_indian_symbol(symbol)
        return (
            df,
            market_data.infer_metadata(norm),
            "yfinance_delayed",
            "Delayed Yahoo Finance test feed",
            "2026-12-14T09:00:00+00:00",
        )

    monkeypatch.setattr(market_data, "fetch_historical_ohlcv", fake_fetch)

    scheduler = MarketScheduler()
    q = scheduler.subscribe()
    try:
        result = asyncio.run(scheduler.run_once())
        assert result["symbols_refreshed"] >= 1
        assert scheduler.last_refresh_at is not None
        assert not q.empty()
        msg = q.get_nowait()
        assert msg["event"] == "market_update"
        assert len(msg["data"]["ai_updates"]) >= 1
        assert test_repo.get_latest_ai_prediction("RELIANCE.NS") is not None
    finally:
        scheduler.unsubscribe(q)
