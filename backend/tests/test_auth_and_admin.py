"""Tests for username-only registration/login, case-insensitive uniqueness, password change, recovery, isolation, and admin access."""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database.sqlite_repo import SQLiteRepository
import app.database as db_pkg
import app.routers.admin as admin_router
import app.routers.ai as ai_router
import app.routers.auth as auth_router
import app.routers.trading as trading_router
import app.routers.watchlist as watchlist_router
import app.services.ai_engine as ai_engine
import app.services.auth_service as auth_service
import app.services.market_data as market_data
from app.main import app


def _sample_df() -> pd.DataFrame:
    rng = np.random.default_rng(99)
    n_bars = 180
    dates = pd.bdate_range("2026-01-01", periods=n_bars).strftime("%Y-%m-%d")
    close = 1500.0 * np.exp(np.cumsum(rng.normal(0.0004, 0.01, size=n_bars)))
    return pd.DataFrame(
        {
            "date": dates,
            "open": close,
            "high": close * 1.01,
            "low": close * 0.99,
            "close": close,
            "volume": np.full(n_bars, 2_000_000.0),
        }
    )


@pytest.fixture()
def isolated_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_repo = SQLiteRepository(db_path=tmp_path / "auth_admin.db")
    for mod in (
        db_pkg,
        admin_router,
        ai_router,
        auth_router,
        trading_router,
        watchlist_router,
        ai_engine,
        auth_service,
        market_data,
    ):
        if hasattr(mod, "repo"):
            monkeypatch.setattr(mod, "repo", test_repo)

    monkeypatch.setattr(settings, "AUTH_PROVIDER", "local")
    monkeypatch.setattr(settings, "ADMIN_USERNAMES", {"trademind_admin"})

    df = _sample_df()

    def fake_fetch(symbol: str, force_refresh: bool = False):
        norm = market_data.normalize_indian_symbol(symbol)
        return (
            df,
            market_data.infer_metadata(norm),
            "yfinance_delayed",
            "Delayed Yahoo Finance test feed",
            "2026-12-14T09:30:00+00:00",
        )

    monkeypatch.setattr(market_data, "fetch_historical_ohlcv", fake_fetch)
    return TestClient(app), test_repo


def test_username_uniqueness_isolation_preferences_and_logout(isolated_client) -> None:
    client, test_repo = isolated_client

    # Password mismatch rejected
    mismatch = client.post(
        "/api/auth/register",
        json={
            "full_name": "Alice Investor",
            "username": "Alice_Trades",
            "password": "Password123",
            "confirm_password": "DifferentPassword",
        },
    )
    assert mismatch.status_code == 422

    # Register User A with mixed case username -> normalized to lowercase
    reg_a = client.post(
        "/api/auth/register",
        json={
            "full_name": "Alice Investor",
            "username": "Alice_Trades",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert reg_a.status_code == 201
    assert reg_a.json()["user"]["username"] == "alice_trades"
    assert reg_a.json()["recovery_code"].startswith("TMND-")
    assert "password123" not in reg_a.text.lower()
    token_a = reg_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # Verify password and recovery code are stored hashed, never plain text
    stored_a = test_repo.get_user_by_username("ALICE_TRADES")
    assert stored_a is not None
    assert stored_a["password_hash"] != "Password123"
    assert "$" in stored_a["password_hash"]
    assert stored_a["recovery_code_hash"] != reg_a.json()["recovery_code"]
    assert "$" in stored_a["recovery_code_hash"]

    # Case-insensitive duplicate username blocked
    dup = client.post(
        "/api/auth/register",
        json={
            "full_name": "Alice Clone",
            "username": "alice_trades",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert dup.status_code == 409

    # User A places trade, updates preferences, adds watchlist item, generates AI prediction
    order_a = client.post(
        "/api/trading/order",
        headers=headers_a,
        json={"symbol": "RELIANCE.NS", "side": "BUY", "order_type": "LIMIT", "quantity": 2, "limit_price": 500.0},
    )
    assert order_a.status_code == 200
    order_a_id = order_a.json()["order"]["id"]

    pref_res = client.put(
        "/api/auth/preferences",
        headers=headers_a,
        json={
            "default_exchange": "BSE",
            "default_horizon_days": 10,
            "default_order_type": "LIMIT",
            "default_timeframe": "1y",
            "show_sma20": False,
            "show_ema20": True,
            "show_sma50": True,
        },
    )
    assert pref_res.status_code == 200
    assert pref_res.json()["default_horizon_days"] == 10

    client.post("/api/watchlist", headers=headers_a, json={"symbol": "TCS.BO"})
    client.get("/api/ai/predict/RELIANCE.NS?horizon_days=5", headers=headers_a)

    # Register User B -> must be completely isolated from User A
    reg_b = client.post(
        "/api/auth/register",
        json={
            "full_name": "Bob Trader",
            "username": "bob_trader",
            "password": "Password456",
            "confirm_password": "Password456",
        },
    )
    assert reg_b.status_code == 201
    token_b = reg_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    pf_b = client.get("/api/trading/portfolio", headers=headers_b).json()
    assert pf_b["virtual_balance"] == pytest.approx(100_000.0)
    assert pf_b["holdings"] == []
    assert pf_b["orders"] == []
    assert pf_b["transactions"] == []

    wl_b = client.get("/api/watchlist", headers=headers_b).json()
    assert all(w["symbol"] != "TCS.BO" for w in wl_b)

    ai_b = client.get("/api/ai/my-history", headers=headers_b).json()
    assert ai_b == []

    prefs_b = client.get("/api/auth/preferences", headers=headers_b).json()
    assert prefs_b["default_horizon_days"] == 5

    # User B cannot cancel User A's pending order
    cross_cancel = client.post(f"/api/trading/orders/{order_a_id}/cancel", headers=headers_b)
    assert cross_cancel.status_code == 400

    # User A logs out -> token revoked
    out = client.post("/api/auth/logout", headers=headers_a)
    assert out.status_code == 200
    assert client.get("/api/auth/me", headers=headers_a).status_code == 401

    # User A logs back in (case-insensitive username) -> saved preferences & AI history restored
    login_a = client.post(
        "/api/auth/login",
        json={"username": "ALICE_TRADES", "password": "Password123"},
    )
    assert login_a.status_code == 200
    assert login_a.json()["user"]["preferences"]["default_horizon_days"] == 10
    new_headers_a = {"Authorization": f"Bearer {login_a.json()['access_token']}"}
    ai_a = client.get("/api/ai/my-history", headers=new_headers_a).json()
    assert len(ai_a) == 1
    assert ai_a[0]["symbol"] == "RELIANCE.NS"


def test_password_change_account_recovery_and_admin_management(isolated_client) -> None:
    client, _ = isolated_client

    # Register regular user & admin user
    reg_user = client.post(
        "/api/auth/register",
        json={
            "full_name": "Neha Patel",
            "username": "neha_patel",
            "password": "OldPassword1",
            "confirm_password": "OldPassword1",
        },
    )
    assert reg_user.status_code == 201
    user_id = reg_user.json()["user"]["id"]
    initial_recovery_code = reg_user.json()["recovery_code"]
    user_headers = {"Authorization": f"Bearer {reg_user.json()['access_token']}"}

    # Change password with wrong current password fails
    bad_cp = client.post(
        "/api/auth/change-password",
        headers=user_headers,
        json={
            "current_password": "WrongPassword",
            "new_password": "ChangedPass2",
            "confirm_new_password": "ChangedPass2",
        },
    )
    assert bad_cp.status_code == 401

    # Change password with valid current password succeeds
    ok_cp = client.post(
        "/api/auth/change-password",
        headers=user_headers,
        json={
            "current_password": "OldPassword1",
            "new_password": "ChangedPass2",
            "confirm_new_password": "ChangedPass2",
        },
    )
    assert ok_cp.status_code == 200
    assert (
        client.post("/api/auth/login", json={"username": "neha_patel", "password": "ChangedPass2"}).status_code
        == 200
    )

    # Regenerate recovery code invalidates old code
    regen = client.post(
        "/api/auth/recovery-code/regenerate",
        headers=user_headers,
        json={"current_password": "ChangedPass2"},
    )
    assert regen.status_code == 200
    rotated_code = regen.json()["new_recovery_code"]
    assert rotated_code != initial_recovery_code

    # Old code fails recovery
    assert (
        client.post(
            "/api/auth/recover-account",
            json={
                "username": "neha_patel",
                "recovery_code": initial_recovery_code,
                "new_password": "RecoveredPass3",
                "confirm_new_password": "RecoveredPass3",
            },
        ).status_code
        == 401
    )

    # Current recovery code resets password without email and rotates again
    rec_ok = client.post(
        "/api/auth/recover-account",
        json={
            "username": "NEHA_PATEL",
            "recovery_code": rotated_code,
            "new_password": "RecoveredPass3",
            "confirm_new_password": "RecoveredPass3",
        },
    )
    assert rec_ok.status_code == 200
    assert rec_ok.json()["new_recovery_code"] != rotated_code

    # Reusing rotated_code fails (single-use)
    assert (
        client.post(
            "/api/auth/recover-account",
            json={
                "username": "neha_patel",
                "recovery_code": rotated_code,
                "new_password": "AnotherPass4",
                "confirm_new_password": "AnotherPass4",
            },
        ).status_code
        == 401
    )

    # Login with recovered password succeeds
    login_rec = client.post(
        "/api/auth/login",
        json={"username": "neha_patel", "password": "RecoveredPass3"},
    )
    assert login_rec.status_code == 200
    user_headers2 = {"Authorization": f"Bearer {login_rec.json()['access_token']}"}

    # Admin registration and access checks
    reg_admin = client.post(
        "/api/auth/register",
        json={
            "full_name": "Platform Admin",
            "username": "trademind_admin",
            "password": "AdminPass123",
            "confirm_password": "AdminPass123",
        },
    )
    assert reg_admin.status_code == 201
    assert reg_admin.json()["user"]["role"] == "admin"
    admin_id = reg_admin.json()["user"]["id"]
    admin_headers = {"Authorization": f"Bearer {reg_admin.json()['access_token']}"}

    # Regular user blocked from admin dashboard
    assert client.get("/api/admin/users", headers=user_headers2).status_code == 403

    # Admin lists users -> passwords & recovery hashes never exposed
    users_res = client.get("/api/admin/users", headers=admin_headers)
    assert users_res.status_code == 200
    for u in users_res.json():
        assert "password" not in u
        assert "password_hash" not in u
        assert "recovery_code_hash" not in u
        assert "username" in u

    # Admin suspends Neha -> Neha cannot log in or use existing token
    susp = client.patch(
        f"/api/admin/users/{user_id}/status",
        headers=admin_headers,
        json={"status": "suspended"},
    )
    assert susp.status_code == 200
    assert client.get("/api/auth/me", headers=user_headers2).status_code == 403
    assert (
        client.post(
            "/api/auth/login",
            json={"username": "neha_patel", "password": "RecoveredPass3"},
        ).status_code
        == 403
    )

    # Admin cannot suspend themselves
    assert (
        client.patch(
            f"/api/admin/users/{admin_id}/status",
            headers=admin_headers,
            json={"status": "suspended"},
        ).status_code
        == 400
    )
