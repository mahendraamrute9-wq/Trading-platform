"""Supabase PostgREST implementation of DatabaseRepository (zero extra C dependencies)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from app.config import DEFAULT_TRADING_PREFERENCES, settings
from app.database.base import DatabaseRepository, UserId


class SupabaseRepository(DatabaseRepository):
    """Stores and retrieves TradeMind AI records via Supabase PostgREST API."""

    def __init__(
        self,
        supabase_url: Optional[str] = None,
        service_key: Optional[str] = None,
    ) -> None:
        self.base_url = (supabase_url or settings.SUPABASE_URL).rstrip("/")
        self.api_key = (
            service_key
            or settings.SUPABASE_SECRET_KEY
            or settings.SUPABASE_SERVICE_ROLE_KEY
            or settings.SUPABASE_PUBLISHABLE_KEY
        )
        self._revoked_cache: set[str] = set()

    @staticmethod
    def _is_legacy_jwt(key: str) -> bool:
        return key.count(".") == 2 and not key.startswith(("sb_secret_", "sb_publishable_"))

    def _headers(
        self,
        prefer: str = "return=representation",
        user_jwt: Optional[str] = None,
    ) -> dict[str, str]:
        headers = {
            "apikey": self.api_key,
            "Content-Type": "application/json",
            "Prefer": prefer,
        }
        # Only pass Authorization: Bearer for real JWTs (never for sb_secret_/sb_publishable_ keys)
        if user_jwt:
            headers["Authorization"] = f"Bearer {user_jwt}"
        elif self._is_legacy_jwt(self.api_key):
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _request(
        self,
        method: str,
        table: str,
        params: Optional[dict[str, Any]] = None,
        json_body: Any = None,
        prefer: str = "return=representation",
    ) -> Any:
        url = f"{self.base_url}/rest/v1/{table}"
        with httpx.Client(timeout=15.0) as client:
            resp = client.request(
                method=method,
                url=url,
                headers=self._headers(prefer=prefer),
                params=params,
                json=json_body,
            )
            resp.raise_for_status()
            if not resp.text:
                return []
            return resp.json()

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _hydrate_user(row: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
        if not row:
            return None
        d = dict(row)
        prefs = dict(DEFAULT_TRADING_PREFERENCES)
        raw_prefs = d.get("preferences_json")
        if isinstance(raw_prefs, dict):
            prefs.update(raw_prefs)
        elif isinstance(raw_prefs, str):
            try:
                prefs.update(json.loads(raw_prefs))
            except Exception:
                pass
        d["preferences"] = prefs
        return d

    def init_schema(self) -> None:
        # Schema & RLS policies are managed via backend/app/database/supabase_schema.sql
        return None

    def _merge_profile(self, user_row: dict[str, Any], profile_row: Optional[dict[str, Any]]) -> dict[str, Any]:
        merged = dict(user_row)
        if profile_row:
            merged["username"] = profile_row.get("username") or merged.get("username")
            merged["full_name"] = profile_row.get("full_name") or merged.get("full_name")
            merged["auth_email"] = profile_row.get("auth_email") or merged.get("email")
            merged["recovery_code_hash"] = profile_row.get("recovery_code_hash")
        else:
            merged["auth_email"] = merged.get("email")
        return self._hydrate_user(merged)  # type: ignore[return-value]

    def create_user(
        self,
        full_name: str,
        email: str,
        password_hash: str,
        initial_balance: float,
        username: Optional[str] = None,
        recovery_code_hash: Optional[str] = None,
        role: str = "user",
        status: str = "active",
        external_id: Optional[str] = None,
    ) -> dict[str, Any]:
        now = self._now_iso()
        clean_username = (username or email.split("@")[0]).strip().lower()
        payload: dict[str, Any] = {
            "full_name": full_name,
            "email": email,
            "username": clean_username,
            "role": role,
            "status": status,
            "virtual_balance": initial_balance,
            "realised_pnl": 0.0,
            "preferences_json": DEFAULT_TRADING_PREFERENCES,
            "last_login_at": now,
        }
        if external_id:
            payload["id"] = external_id
            rows = self._request(
                "POST",
                "users",
                params={"on_conflict": "id"},
                json_body=payload,
                prefer="resolution=merge-duplicates,return=representation",
            )
        else:
            rows = self._request("POST", "users", json_body=payload)
        user = rows[0] if rows else payload
        uid = user["id"]

        profile_payload = {
            "id": uid,
            "username": clean_username,
            "full_name": full_name,
            "auth_email": email,
            "recovery_code_hash": recovery_code_hash,
            "updated_at": now,
        }
        prof_rows = self._request(
            "POST",
            "profiles",
            params={"on_conflict": "id"},
            json_body=profile_payload,
            prefer="resolution=merge-duplicates,return=representation",
        )
        profile = prof_rows[0] if prof_rows else profile_payload

        for sym in ("RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS"):
            try:
                self.add_to_watchlist(uid, sym)
            except Exception:
                pass
        return self._merge_profile(user, profile)

    def get_user_by_username(self, username: str) -> Optional[dict[str, Any]]:
        clean = username.strip().lower()
        prof_rows = self._request(
            "GET", "profiles", params={"username": f"eq.{clean}", "limit": 1}
        )
        if prof_rows:
            prof = prof_rows[0]
            u_rows = self._request("GET", "users", params={"id": f"eq.{prof['id']}", "limit": 1})
            if u_rows:
                return self._merge_profile(u_rows[0], prof)
        u_rows = self._request("GET", "users", params={"username": f"eq.{clean}", "limit": 1})
        return self._hydrate_user(u_rows[0]) if u_rows else None

    def get_user_by_email(self, email: str) -> Optional[dict[str, Any]]:
        clean = email.strip().lower()
        rows = self._request("GET", "users", params={"email": f"eq.{clean}", "limit": 1})
        if not rows:
            return None
        user = rows[0]
        prof_rows = self._request("GET", "profiles", params={"id": f"eq.{user['id']}", "limit": 1})
        return self._merge_profile(user, prof_rows[0] if prof_rows else None)

    def get_user_by_id(self, user_id: UserId) -> Optional[dict[str, Any]]:
        rows = self._request("GET", "users", params={"id": f"eq.{user_id}", "limit": 1})
        if not rows:
            return None
        user = rows[0]
        prof_rows = self._request("GET", "profiles", params={"id": f"eq.{user_id}", "limit": 1})
        return self._merge_profile(user, prof_rows[0] if prof_rows else None)

    def update_user_recovery_hash(self, user_id: UserId, recovery_code_hash: str) -> None:
        self._request(
            "PATCH",
            "profiles",
            params={"id": f"eq.{user_id}"},
            json_body={"recovery_code_hash": recovery_code_hash, "updated_at": self._now_iso()},
        )

    def update_user_balances(
        self, user_id: UserId, virtual_balance: float, realised_pnl: float
    ) -> None:
        self._request(
            "PATCH",
            "users",
            params={"id": f"eq.{user_id}"},
            json_body={"virtual_balance": virtual_balance, "realised_pnl": realised_pnl},
        )

    def update_user_last_login(self, user_id: UserId) -> None:
        self._request(
            "PATCH",
            "users",
            params={"id": f"eq.{user_id}"},
            json_body={"last_login_at": self._now_iso()},
        )

    def update_user_password(self, user_id: UserId, password_hash: str) -> None:
        # Passwords in Supabase mode are managed via Supabase Auth (/auth/v1/user)
        return None

    def update_user_preferences(
        self, user_id: UserId, preferences: dict[str, Any]
    ) -> dict[str, Any]:
        merged = dict(DEFAULT_TRADING_PREFERENCES)
        merged.update(preferences)
        rows = self._request(
            "PATCH",
            "users",
            params={"id": f"eq.{user_id}"},
            json_body={"preferences_json": merged},
        )
        return self._hydrate_user(rows[0])  # type: ignore[return-value]

    def list_users(self) -> list[dict[str, Any]]:
        return self._request(
            "GET",
            "users",
            params={
                "select": "id,full_name,username,role,status,virtual_balance,realised_pnl,last_login_at,created_at",
                "order": "created_at.desc",
            },
        )

    def update_user_status(self, user_id: UserId, status: str) -> Optional[dict[str, Any]]:
        rows = self._request(
            "PATCH",
            "users",
            params={"id": f"eq.{user_id}"},
            json_body={"status": status},
        )
        return rows[0] if rows else None

    def update_user_role(self, user_id: UserId, role: str) -> Optional[dict[str, Any]]:
        rows = self._request(
            "PATCH",
            "users",
            params={"id": f"eq.{user_id}"},
            json_body={"role": role},
        )
        return rows[0] if rows else None

    def reset_user_paper_account(self, user_id: UserId, initial_balance: float) -> None:
        self._request("DELETE", "holdings", params={"user_id": f"eq.{user_id}"})
        self._request("DELETE", "orders", params={"user_id": f"eq.{user_id}"})
        self._request("DELETE", "transactions", params={"user_id": f"eq.{user_id}"})
        self.update_user_balances(user_id, initial_balance, 0.0)

    def create_password_reset_token(
        self, user_id: UserId, token_hash: str, expires_at: str
    ) -> None:
        return None

    def consume_password_reset_token(self, token_hash: str) -> Optional[UserId]:
        return None

    def revoke_token(self, token_hash: str, expires_at: str) -> None:
        self._revoked_cache.add(token_hash)
        try:
            self._request(
                "POST",
                "revoked_tokens",
                params={"on_conflict": "token_hash"},
                json_body={
                    "token_hash": token_hash,
                    "expires_at": expires_at,
                    "revoked_at": self._now_iso(),
                },
                prefer="resolution=ignore-duplicates,return=representation",
            )
        except Exception:
            pass

    def is_token_revoked(self, token_hash: str) -> bool:
        if token_hash in self._revoked_cache:
            return True
        try:
            rows = self._request(
                "GET",
                "revoked_tokens",
                params={"token_hash": f"eq.{token_hash}", "select": "token_hash", "limit": 1},
            )
            if rows:
                self._revoked_cache.add(token_hash)
                return True
        except Exception:
            pass
        return False

    def get_holdings(self, user_id: UserId) -> list[dict[str, Any]]:
        return self._request(
            "GET",
            "holdings",
            params={"user_id": f"eq.{user_id}", "quantity": "gt.0", "order": "symbol.asc"},
        )

    def get_holding(self, user_id: UserId, symbol: str) -> Optional[dict[str, Any]]:
        rows = self._request(
            "GET",
            "holdings",
            params={"user_id": f"eq.{user_id}", "symbol": f"eq.{symbol}", "limit": 1},
        )
        return rows[0] if rows else None

    def upsert_holding(
        self,
        user_id: UserId,
        symbol: str,
        quantity: int,
        average_price: float,
        stop_loss_price: Optional[float] = None,
        take_profit_price: Optional[float] = None,
    ) -> None:
        if quantity <= 0:
            self._request(
                "DELETE",
                "holdings",
                params={"user_id": f"eq.{user_id}", "symbol": f"eq.{symbol}"},
            )
            return
        existing = self.get_holding(user_id, symbol)
        payload: dict[str, Any] = {
            "user_id": user_id,
            "symbol": symbol,
            "quantity": quantity,
            "average_price": average_price,
            "stop_loss_price": stop_loss_price if stop_loss_price is not None else (existing or {}).get("stop_loss_price"),
            "take_profit_price": take_profit_price if take_profit_price is not None else (existing or {}).get("take_profit_price"),
            "updated_at": self._now_iso(),
        }
        self._request(
            "POST",
            "holdings",
            params={"on_conflict": "user_id,symbol"},
            json_body=payload,
            prefer="resolution=merge-duplicates,return=representation",
        )

    def get_holdings_with_triggers(self, symbol: Optional[str] = None) -> list[dict[str, Any]]:
        params: dict[str, Any] = {
            "quantity": "gt.0",
            "or": "(stop_loss_price.not.is.null,take_profit_price.not.is.null)",
        }
        if symbol:
            params["symbol"] = f"eq.{symbol}"
        return self._request("GET", "holdings", params=params)

    def create_order(
        self,
        user_id: UserId,
        symbol: str,
        side: str,
        order_type: str,
        quantity: int,
        limit_price: Optional[float],
        stop_loss_price: Optional[float],
        take_profit_price: Optional[float],
        executed_price: Optional[float],
        status: str,
        data_source: str,
        rejection_reason: Optional[str] = None,
    ) -> dict[str, Any]:
        now = self._now_iso()
        rows = self._request(
            "POST",
            "orders",
            json_body={
                "user_id": user_id,
                "symbol": symbol,
                "side": side,
                "order_type": order_type,
                "quantity": quantity,
                "limit_price": limit_price,
                "stop_loss_price": stop_loss_price,
                "take_profit_price": take_profit_price,
                "executed_price": executed_price,
                "status": status,
                "rejection_reason": rejection_reason,
                "data_source": data_source,
                "created_at": now,
                "updated_at": now,
                "filled_at": now if status == "FILLED" else None,
            },
        )
        return rows[0]

    def get_orders(
        self, user_id: UserId, status: Optional[str] = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"user_id": f"eq.{user_id}", "order": "id.desc", "limit": limit}
        if status:
            params["status"] = f"eq.{status}"
        return self._request("GET", "orders", params=params)

    def get_order_by_id(self, order_id: int) -> Optional[dict[str, Any]]:
        rows = self._request("GET", "orders", params={"id": f"eq.{order_id}", "limit": 1})
        return rows[0] if rows else None

    def get_pending_orders(self, symbol: Optional[str] = None) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"status": "eq.PENDING", "order": "id.asc"}
        if symbol:
            params["symbol"] = f"eq.{symbol}"
        return self._request("GET", "orders", params=params)

    def update_order_status(
        self,
        order_id: int,
        status: str,
        executed_price: Optional[float] = None,
        rejection_reason: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        now = self._now_iso()
        payload: dict[str, Any] = {"status": status, "updated_at": now}
        if executed_price is not None:
            payload["executed_price"] = executed_price
        if rejection_reason is not None:
            payload["rejection_reason"] = rejection_reason
        if status == "FILLED":
            payload["filled_at"] = now
        rows = self._request("PATCH", "orders", params={"id": f"eq.{order_id}"}, json_body=payload)
        return rows[0] if rows else None

    def add_transaction(
        self,
        user_id: UserId,
        symbol: str,
        side: str,
        quantity: int,
        price: float,
        total_value: float,
        realised_pnl: float,
        data_source: str,
        order_id: Optional[int] = None,
    ) -> dict[str, Any]:
        rows = self._request(
            "POST",
            "transactions",
            json_body={
                "user_id": user_id,
                "order_id": order_id,
                "symbol": symbol,
                "side": side,
                "quantity": quantity,
                "price": price,
                "total_value": total_value,
                "realised_pnl": realised_pnl,
                "data_source": data_source,
                "executed_at": self._now_iso(),
            },
        )
        return rows[0]

    def get_transactions(self, user_id: UserId, limit: int = 100) -> list[dict[str, Any]]:
        return self._request(
            "GET",
            "transactions",
            params={"user_id": f"eq.{user_id}", "order": "id.desc", "limit": limit},
        )

    def get_watchlist(self, user_id: UserId) -> list[str]:
        rows = self._request(
            "GET",
            "watchlist",
            params={"user_id": f"eq.{user_id}", "select": "symbol", "order": "id.asc"},
        )
        return [r["symbol"] for r in rows]

    def add_to_watchlist(self, user_id: UserId, symbol: str) -> None:
        self._request(
            "POST",
            "watchlist",
            params={"on_conflict": "user_id,symbol"},
            json_body={"user_id": user_id, "symbol": symbol, "added_at": self._now_iso()},
            prefer="resolution=ignore-duplicates,return=representation",
        )

    def remove_from_watchlist(self, user_id: UserId, symbol: str) -> None:
        self._request(
            "DELETE",
            "watchlist",
            params={"user_id": f"eq.{user_id}", "symbol": f"eq.{symbol}"},
        )

    def get_tracked_symbols(self) -> list[str]:
        syms: set[str] = set()
        for table, params in (
            ("watchlist", {"select": "symbol"}),
            ("holdings", {"select": "symbol", "quantity": "gt.0"}),
            ("orders", {"select": "symbol", "status": "eq.PENDING"}),
        ):
            try:
                rows = self._request("GET", table, params=params)
                syms.update(r["symbol"] for r in rows if r.get("symbol"))
            except Exception:
                pass
        return sorted(syms)

    def get_cached_ohlcv(self, symbol: str) -> Optional[dict[str, Any]]:
        rows = self._request("GET", "market_cache", params={"symbol": f"eq.{symbol}", "limit": 1})
        if not rows:
            return None
        row = rows[0]
        if not isinstance(row.get("payload_json"), str):
            row["payload_json"] = json.dumps(row["payload_json"])
        if not isinstance(row.get("meta_json"), str):
            row["meta_json"] = json.dumps(row["meta_json"])
        return row

    def save_cached_ohlcv(
        self, symbol: str, payload_json: str, meta_json: str, fetched_at: str
    ) -> None:
        self._request(
            "POST",
            "market_cache",
            params={"on_conflict": "symbol"},
            json_body={
                "symbol": symbol,
                "payload_json": json.loads(payload_json),
                "meta_json": json.loads(meta_json),
                "fetched_at": fetched_at,
            },
            prefer="resolution=merge-duplicates,return=representation",
        )

    def save_ai_prediction(
        self, prediction: dict[str, Any], user_id: Optional[UserId] = None
    ) -> dict[str, Any]:
        rows = self._request(
            "POST",
            "ai_predictions",
            json_body={
                "user_id": user_id,
                "symbol": prediction["symbol"],
                "signal": prediction["signal"],
                "predicted_direction": prediction["predicted_direction"],
                "confidence": float(prediction["confidence"]),
                "prob_up": float(prediction["prob_up"]),
                "prob_down": float(prediction["prob_down"]),
                "horizon_days": int(prediction["horizon_days"]),
                "latest_close": float(prediction["latest_close"]),
                "as_of_date": prediction["as_of_date"],
                "reasons_json": prediction.get("reasons", []),
                "indicators_json": prediction.get("indicators", {}),
                "data_source": prediction["data_source"],
                "freshness_status": prediction.get("freshness_status", "DELAYED"),
                "created_at": self._now_iso(),
            },
        )
        return rows[0]

    def get_latest_ai_prediction(self, symbol: str) -> Optional[dict[str, Any]]:
        rows = self._request(
            "GET",
            "ai_predictions",
            params={"symbol": f"eq.{symbol}", "order": "id.desc", "limit": 1},
        )
        return rows[0] if rows else None

    def get_ai_prediction_history(self, symbol: str, limit: int = 20) -> list[dict[str, Any]]:
        return self._request(
            "GET",
            "ai_predictions",
            params={"symbol": f"eq.{symbol}", "order": "id.desc", "limit": limit},
        )

    def get_user_ai_predictions(self, user_id: UserId, limit: int = 30) -> list[dict[str, Any]]:
        return self._request(
            "GET",
            "ai_predictions",
            params={"user_id": f"eq.{user_id}", "order": "id.desc", "limit": limit},
        )
