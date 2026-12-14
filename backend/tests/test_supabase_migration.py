"""End-to-end tests for Username-only Auth on Supabase Auth + PostgREST Profiles/Trading."""

from __future__ import annotations

import json
import uuid
from typing import Any
from urllib.parse import parse_qs

import httpx
import pytest
from fastapi.testclient import TestClient

import app.database as db_pkg
import app.routers.admin as admin_router
import app.routers.ai as ai_router
import app.routers.auth as auth_router
import app.routers.trading as trading_router
import app.routers.watchlist as watchlist_router
import app.services.ai_engine as ai_engine
import app.services.auth_service as auth_service
import app.services.market_data as market_data
from app.config import settings
from app.database.supabase_repo import SupabaseRepository
from app.main import app


class FakeSupabaseBackend:
    """Simulated Supabase Auth + PostgREST server validating headers, profiles, and persistence."""

    def __init__(self) -> None:
        self.auth_users: dict[str, dict[str, Any]] = {}
        self.tokens: dict[str, str] = {}
        self.tables: dict[str, list[dict[str, Any]]] = {
            "users": [],
            "profiles": [],
            "holdings": [],
            "orders": [],
            "transactions": [],
            "watchlist": [],
            "market_cache": [],
            "ai_predictions": [],
            "revoked_tokens": [],
        }
        self._seq: dict[str, int] = {
            "holdings": 0,
            "orders": 0,
            "transactions": 0,
            "watchlist": 0,
            "tokens": 0,
        }

    def handler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        headers = {k.lower(): v for k, v in request.headers.items()}
        apikey = headers.get("apikey", "")
        auth_header = headers.get("authorization", "")

        # Opaque sb_publishable_ and sb_secret_ keys must NEVER be passed as Bearer tokens
        if auth_header.startswith("Bearer sb_"):
            return httpx.Response(401, json={"message": "Opaque Supabase key cannot be used as Bearer token"})

        if path.startswith("/auth/v1/admin/"):
            if apikey != "sb_secret_test_key":
                return httpx.Response(401, json={"msg": "Invalid secret key for admin auth"})
            return self._handle_admin_auth(request, path)

        if path.startswith("/auth/v1/"):
            if apikey != "sb_publishable_test_key":
                return httpx.Response(401, json={"msg": "Invalid publishable key"})
            return self._handle_auth(request, path, auth_header)

        if path.startswith("/rest/v1/"):
            if apikey != "sb_secret_test_key":
                return httpx.Response(401, json={"message": "Invalid secret key"})
            table = path.split("/rest/v1/", 1)[1]
            return self._handle_rest(request, table)

        return httpx.Response(404, json={"message": "Not found"})

    def _handle_admin_auth(self, request: httpx.Request, path: str) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8")) if request.content else {}
        if path == "/auth/v1/admin/users" and request.method == "POST":
            uid = str(uuid.uuid4())
            user_obj = {
                "id": uid,
                "email": body["email"].lower(),
                "password": body["password"],
                "email_confirmed_at": "2026-12-14T10:00:00+00:00",
                "user_metadata": body.get("user_metadata") or {},
            }
            self.auth_users[uid] = user_obj
            return httpx.Response(200, json=user_obj)

        if path.startswith("/auth/v1/admin/users/") and request.method == "PUT":
            uid = path.rsplit("/", 1)[-1]
            if uid not in self.auth_users:
                return httpx.Response(404, json={"msg": "User not found"})
            if "password" in body:
                self.auth_users[uid]["password"] = body["password"]
            return httpx.Response(200, json=self.auth_users[uid])

        return httpx.Response(404)

    def _handle_auth(self, request: httpx.Request, path: str, auth_header: str) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8")) if request.content else {}

        if path == "/auth/v1/token":
            email = body["email"].lower()
            pw = body["password"]
            user_obj = next((u for u in self.auth_users.values() if u["email"] == email), None)
            if not user_obj or user_obj["password"] != pw:
                return httpx.Response(400, json={"error_description": "Invalid login credentials"})
            self._seq["tokens"] += 1
            token = f"supa-jwt-{user_obj['id']}-{self._seq['tokens']}"
            self.tokens[token] = user_obj["id"]
            return httpx.Response(200, json={"access_token": token, "user": user_obj})

        if path == "/auth/v1/user":
            token = auth_header.replace("Bearer ", "")
            uid = self.tokens.get(token)
            if not uid:
                return httpx.Response(401, json={"msg": "Invalid token"})
            return httpx.Response(200, json=self.auth_users[uid])

        if path == "/auth/v1/logout":
            token = auth_header.replace("Bearer ", "")
            self.tokens.pop(token, None)
            return httpx.Response(204)

        return httpx.Response(404)

    def _filter_rows(self, table: str, query_str: str) -> list[dict[str, Any]]:
        qs = parse_qs(query_str)
        rows = list(self.tables[table])
        for key, vals in qs.items():
            if key in {"select", "order", "limit", "on_conflict"}:
                continue
            val = vals[0]
            if val.startswith("eq."):
                target = val[3:]
                rows = [r for r in rows if str(r.get(key)) == target]
            elif val.startswith("gt."):
                target = float(val[3:])
                rows = [r for r in rows if float(r.get(key) or 0) > target]
        if "order" in qs:
            col, direction = qs["order"][0].split(".")
            rows.sort(key=lambda r: r.get(col) or 0, reverse=(direction == "desc"))
        if "limit" in qs:
            rows = rows[: int(qs["limit"][0])]
        return rows

    def _handle_rest(self, request: httpx.Request, table: str) -> httpx.Response:
        rows = self.tables[table]
        qs_str = request.url.query.decode("utf-8") if isinstance(request.url.query, bytes) else str(request.url.query)
        qs = parse_qs(qs_str)
        body = json.loads(request.content.decode("utf-8")) if request.content else None

        if request.method == "GET":
            return httpx.Response(200, json=self._filter_rows(table, qs_str))

        if request.method == "POST":
            if "on_conflict" in qs:
                conflict_cols = qs["on_conflict"][0].split(",")
                prefer = request.headers.get("prefer", "")
                match = next(
                    (r for r in rows if all(str(r.get(c)) == str(body.get(c)) for c in conflict_cols)),
                    None,
                )
                if match:
                    if "ignore-duplicates" in prefer:
                        return httpx.Response(201, json=[match])
                    match.update(body)
                    return httpx.Response(200, json=[match])
            new_row = dict(body)
            if table in self._seq and "id" not in new_row:
                self._seq[table] += 1
                new_row["id"] = self._seq[table]
            if table in {"users", "profiles"} and "created_at" not in new_row:
                new_row["created_at"] = "2026-12-14T10:00:00+00:00"
            rows.append(new_row)
            return httpx.Response(201, json=[new_row])

        if request.method == "PATCH":
            matched = self._filter_rows(table, qs_str)
            for r in matched:
                r.update(body)
            return httpx.Response(200, json=matched)

        if request.method == "DELETE":
            matched = set(id(r) for r in self._filter_rows(table, qs_str))
            self.tables[table] = [r for r in rows if id(r) not in matched]
            return httpx.Response(200, json=[])

        return httpx.Response(405)


def test_supabase_username_auth_and_paper_trading_lifecycle(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_supa = FakeSupabaseBackend()
    transport = httpx.MockTransport(fake_supa.handler)

    orig_client = httpx.Client

    def patched_client(*args, **kwargs):
        kwargs["transport"] = transport
        return orig_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "Client", patched_client)
    monkeypatch.setattr(settings, "SUPABASE_URL", "https://demo-project.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test_key")
    monkeypatch.setattr(settings, "SUPABASE_ANON_KEY", "sb_publishable_test_key")
    monkeypatch.setattr(settings, "SUPABASE_SECRET_KEY", "sb_secret_test_key")
    monkeypatch.setattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "sb_secret_test_key")
    monkeypatch.setattr(settings, "DATABASE_BACKEND", "supabase")
    monkeypatch.setattr(settings, "AUTH_PROVIDER", "supabase")

    supa_repo = SupabaseRepository()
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
            monkeypatch.setattr(mod, "repo", supa_repo)

    current_price = {"val": 1250.0}

    def fake_quote(symbol: str, force_refresh: bool = False):
        return {
            "symbol": symbol,
            "name": "Reliance Industries Ltd",
            "exchange": "NSE",
            "sector": "Energy & Telecom",
            "currency": "INR",
            "latest_price": current_price["val"],
            "previous_close": 1240.0,
            "change": current_price["val"] - 1240.0,
            "change_percent": 0.8,
            "day_high": current_price["val"] + 5,
            "day_low": current_price["val"] - 10,
            "volume": 2_000_000.0,
            "high_52w": 1600.0,
            "low_52w": 1100.0,
            "last_bar_date": "2026-12-14",
            "fetched_at": "2026-12-14T10:00:00+00:00",
            "data_source": "yfinance_delayed",
            "freshness_status": "DELAYED",
            "provider_name": "Yahoo Finance",
            "data_notice": "Delayed Yahoo Finance market data",
        }

    monkeypatch.setattr("app.services.paper_trading.get_stock_info", fake_quote)
    monkeypatch.setattr("app.routers.watchlist.get_stock_info", fake_quote)

    client = TestClient(app)

    # 1. Register with Full Name + Username + Password + Confirm Password (no email!)
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Siddharth Rao",
            "username": "Sid_Trades",
            "password": "SupaPassword123",
            "confirm_password": "SupaPassword123",
        },
    )
    assert reg.status_code == 201
    token1 = reg.json()["access_token"]
    recovery_code = reg.json()["recovery_code"]
    assert reg.json()["user"]["username"] == "sid_trades"
    assert reg.json()["user"]["virtual_balance"] == pytest.approx(100_000.0)
    assert len(fake_supa.tables["users"]) == 1
    assert len(fake_supa.tables["profiles"]) == 1
    assert fake_supa.tables["profiles"][0]["username"] == "sid_trades"
    assert fake_supa.tables["profiles"][0]["full_name"] == "Siddharth Rao"
    headers1 = {"Authorization": f"Bearer {token1}"}

    # 2. Paper BUY 10 shares @ ₹1,250 = ₹12,500 -> balance ₹87,500
    buy = client.post(
        "/api/trading/order",
        headers=headers1,
        json={"symbol": "RELIANCE.NS", "side": "BUY", "order_type": "MARKET", "quantity": 10},
    )
    assert buy.status_code == 200
    assert buy.json()["portfolio"]["virtual_balance"] == pytest.approx(87_500.0)

    # 3. Price moves to ₹1,300 -> Paper SELL 4 shares -> balance ₹92,700, realised +₹200
    current_price["val"] = 1300.0
    sell = client.post(
        "/api/trading/order",
        headers=headers1,
        json={"symbol": "RELIANCE.NS", "side": "SELL", "order_type": "MARKET", "quantity": 4},
    )
    assert sell.status_code == 200
    assert sell.json()["portfolio"]["virtual_balance"] == pytest.approx(92_700.0)
    assert sell.json()["portfolio"]["realised_pnl"] == pytest.approx(200.0)

    # 4. Change password while logged in
    cp = client.post(
        "/api/auth/change-password",
        headers=headers1,
        json={
            "current_password": "SupaPassword123",
            "new_password": "NewSupaPassword456",
            "confirm_new_password": "NewSupaPassword456",
        },
    )
    assert cp.status_code == 200

    # 5. Logout -> revokes token
    assert client.post("/api/auth/logout", headers=headers1).status_code == 200
    assert client.get("/api/auth/me", headers=headers1).status_code == 401

    # 6. Recover account without email using recovery code
    rec = client.post(
        "/api/auth/recover-account",
        json={
            "username": "SID_TRADES",
            "recovery_code": recovery_code,
            "new_password": "RecoveredSupa789",
            "confirm_new_password": "RecoveredSupa789",
        },
    )
    assert rec.status_code == 200

    # 7. Log back in with case-insensitive username & recovered password -> portfolio restored
    login = client.post(
        "/api/auth/login",
        json={"username": "Sid_Trades", "password": "RecoveredSupa789"},
    )
    assert login.status_code == 200
    headers2 = {"Authorization": f"Bearer {login.json()['access_token']}"}

    restored_res = client.get("/api/trading/portfolio", headers=headers2)
    assert restored_res.status_code == 200
    restored_pf = restored_res.json()
    assert restored_pf["virtual_balance"] == pytest.approx(92_700.0)
    assert restored_pf["realised_pnl"] == pytest.approx(200.0)
    assert len(restored_pf["holdings"]) == 1
    assert restored_pf["holdings"][0]["quantity"] == 6
    assert restored_pf["holdings"][0]["average_price"] == pytest.approx(1250.0)
    assert restored_pf["holdings"][0]["unrealised_pnl"] == pytest.approx(300.0)
    assert len(restored_pf["orders"]) == 2
    assert len(restored_pf["transactions"]) == 2
