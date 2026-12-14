"""End-to-end FastAPI integration tests using TestClient and isolated SQLite database."""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.database.sqlite_repo import SQLiteRepository
import app.database as db_pkg
import app.routers.auth as auth_router
import app.routers.trading as trading_router
import app.routers.watchlist as watchlist_router
import app.services.auth_service as auth_service
import app.services.market_data as market_data
from app.main import app


def _synthetic_history(symbol: str, n_bars: int = 240) -> pd.DataFrame:
    rng = np.random.default_rng(abs(hash(symbol)) % 10_000)
    dates = pd.bdate_range("2025-06-01", periods=n_bars).strftime("%Y-%m-%d")
    close = 2500.0 * np.exp(np.cumsum(rng.normal(0.0004, 0.012, size=n_bars)))
    open_p = np.roll(close, 1)
    open_p[0] = close[0]
    high = np.maximum(open_p, close) * 1.008
    low = np.minimum(open_p, close) * 0.992
    vol = rng.integers(800_000, 4_000_000, size=n_bars).astype(float)
    return pd.DataFrame(
        {
            "date": dates,
            "open": open_p,
            "high": high,
            "low": low,
            "close": close,
            "volume": vol,
        }
    )


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    test_repo = SQLiteRepository(db_path=tmp_path / "integration.db")
    monkeypatch.setattr(db_pkg, "repo", test_repo)
    monkeypatch.setattr(auth_router, "repo", test_repo)
    monkeypatch.setattr(trading_router, "repo", test_repo)
    monkeypatch.setattr(watchlist_router, "repo", test_repo)
    monkeypatch.setattr(auth_service, "repo", test_repo)
    monkeypatch.setattr(market_data, "repo", test_repo)

    def fake_fetch(symbol: str, force_refresh: bool = False):
        norm = market_data.normalize_indian_symbol(symbol)
        if norm == "INVALID999.NS":
            raise market_data.MarketDataError("Unknown symbol")
        df = _synthetic_history(norm)
        meta = market_data.infer_metadata(norm)
        return (
            df,
            meta,
            "sample_historical_csv",
            "Offline historical sample dataset for integration test.",
            "2026-12-14T00:00:00+00:00",
        )

    monkeypatch.setattr(market_data, "fetch_historical_ohlcv", fake_fetch)
    return TestClient(app)


def test_full_user_journey(client: TestClient) -> None:
    # 1. Health check
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["market_mode"] == "paper_trading_only"

    # 2. Register user -> ₹1,00,000 initial balance
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Rohan Verma",
            "username": "rohan_verma",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    assert reg.json()["user"]["virtual_balance"] == pytest.approx(100_000.0)
    headers = {"Authorization": f"Bearer {token}"}

    # 3. Stock search & detail & AI prediction
    search = client.get("/api/stocks/search?q=RELIANCE")
    assert search.status_code == 200
    assert any(s["symbol"] == "RELIANCE.NS" for s in search.json())

    info = client.get("/api/stocks/RELIANCE.NS")
    assert info.status_code == 200
    price = info.json()["latest_price"]
    assert info.json()["data_source"] == "sample_historical_csv"

    bad = client.get("/api/stocks/INVALID999.NS")
    assert bad.status_code == 404

    pred = client.get("/api/ai/predict/RELIANCE.NS?horizon_days=5")
    assert pred.status_code == 200
    assert pred.json()["signal"] in {"BUY", "SELL", "HOLD"}
    assert pred.json()["lookahead_bias_free"] is True

    perf = client.get("/api/ai/performance/RELIANCE.NS?horizon_days=5&transaction_cost_bps=10")
    assert perf.status_code == 200
    assert perf.json()["backtest"]["transaction_cost_bps"] == 10.0

    # 4. Paper trading BUY & SELL
    buy_res = client.post(
        "/api/trading/order",
        headers=headers,
        json={"symbol": "RELIANCE.NS", "side": "BUY", "quantity": 4},
    )
    assert buy_res.status_code == 200
    pf = buy_res.json()["portfolio"]
    assert pf["virtual_balance"] == pytest.approx(100_000.0 - 4 * price, abs=0.05)
    assert len(pf["holdings"]) == 1
    assert pf["holdings"][0]["quantity"] == 4

    sell_res = client.post(
        "/api/trading/order",
        headers=headers,
        json={"symbol": "RELIANCE.NS", "side": "SELL", "quantity": 2},
    )
    assert sell_res.status_code == 200
    assert sell_res.json()["portfolio"]["holdings"][0]["quantity"] == 2

    # 5. Watchlist add & remove
    wl_add = client.post("/api/watchlist", headers=headers, json={"symbol": "TCS.BO"})
    assert wl_add.status_code == 201
    assert any(item["symbol"] == "TCS.BO" for item in wl_add.json())

    wl_del = client.delete("/api/watchlist/TCS.BO", headers=headers)
    assert wl_del.status_code == 200
    assert all(item["symbol"] != "TCS.BO" for item in wl_del.json())


def test_vercel_cors_preflight(client: TestClient) -> None:
    vercel_origin = "https://trading-platform-demo.vercel.app"
    preflight = client.options(
        "/api/auth/register",
        headers={
            "Origin": vercel_origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == vercel_origin
    assert preflight.headers.get("access-control-allow-credentials") == "true"


def test_system_status_and_order_lifecycle(client: TestClient) -> None:
    sys_res = client.get("/api/system/status")
    assert sys_res.status_code == 200
    body = sys_res.json()
    assert body["trading_mode"] == "PAPER"
    assert body["live_trading_enabled"] is False
    assert body["paper_trading_badge"] == "PAPER TRADING – ACTIVE"
    assert body["live_trading_badge"] == "LIVE TRADING – COMING SOON"
    assert any(b["broker_id"] == "zerodha_kite" and b["status"] == "COMING_SOON" for b in body["brokers"])

    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Ananya Iyer",
            "username": "ananya_iyer",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Place a pending LIMIT BUY order well below market price, list it, then cancel it
    limit_res = client.post(
        "/api/trading/order",
        headers=headers,
        json={
            "symbol": "RELIANCE.NS",
            "side": "BUY",
            "order_type": "LIMIT",
            "quantity": 2,
            "limit_price": 500.0,
        },
    )
    assert limit_res.status_code == 200
    order_id = limit_res.json()["order"]["id"]
    assert limit_res.json()["order"]["status"] == "PENDING"

    orders_list = client.get("/api/trading/orders?status=PENDING", headers=headers)
    assert orders_list.status_code == 200
    assert len(orders_list.json()) == 1

    cancel_res = client.post(f"/api/trading/orders/{order_id}/cancel", headers=headers)
    assert cancel_res.status_code == 200
    assert cancel_res.json()["order"]["status"] == "CANCELLED"
