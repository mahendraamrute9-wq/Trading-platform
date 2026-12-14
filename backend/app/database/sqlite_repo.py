"""SQLite implementation of DatabaseRepository (preserving existing accounts + profiles table)."""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from app.config import DEFAULT_TRADING_PREFERENCES, settings
from app.database.base import DatabaseRepository, UserId


class SQLiteRepository(DatabaseRepository):
    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = Path(db_path or settings.SQLITE_DB_PATH)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def _ensure_column(
        conn: sqlite3.Connection, table: str, column: str, definition: str
    ) -> None:
        cols = {row["name"] for row in conn.execute(f"PRAGMA table_info({table});").fetchall()}
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition};")

    @staticmethod
    def _derive_unique_username(conn: sqlite3.Connection, raw: str, uid: int) -> str:
        base = re.sub(r"[^a-z0-9_.-]", "", raw.split("@")[0].lower())
        if len(base) < 3 or not base[0].isalnum():
            base = f"trader_{uid}"
        base = base[:26]
        candidate = base
        suffix = 1
        while conn.execute(
            "SELECT 1 FROM profiles WHERE LOWER(username) = LOWER(?)", (candidate,)
        ).fetchone():
            candidate = f"{base}_{suffix}"
            suffix += 1
        return candidate

    def init_schema(self) -> None:
        default_prefs = json.dumps(DEFAULT_TRADING_PREFERENCES)
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    username TEXT,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user',
                    status TEXT NOT NULL DEFAULT 'active',
                    virtual_balance REAL NOT NULL,
                    realised_pnl REAL NOT NULL DEFAULT 0.0,
                    preferences_json TEXT NOT NULL DEFAULT '{}',
                    last_login_at TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS profiles (
                    id INTEGER PRIMARY KEY,
                    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    full_name TEXT NOT NULL,
                    auth_email TEXT NOT NULL UNIQUE,
                    recovery_code_hash TEXT,
                    updated_at TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS holdings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    symbol TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    average_price REAL NOT NULL,
                    stop_loss_price REAL,
                    take_profit_price REAL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(user_id, symbol),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    symbol TEXT NOT NULL,
                    side TEXT NOT NULL CHECK(side IN ('BUY', 'SELL')),
                    order_type TEXT NOT NULL CHECK(order_type IN ('MARKET', 'LIMIT', 'STOP_LOSS', 'TAKE_PROFIT')),
                    quantity INTEGER NOT NULL,
                    limit_price REAL,
                    stop_loss_price REAL,
                    take_profit_price REAL,
                    executed_price REAL,
                    status TEXT NOT NULL CHECK(status IN ('PENDING', 'FILLED', 'CANCELLED', 'REJECTED')),
                    rejection_reason TEXT,
                    data_source TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    filled_at TEXT,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    order_id INTEGER,
                    symbol TEXT NOT NULL,
                    side TEXT NOT NULL CHECK(side IN ('BUY', 'SELL')),
                    quantity INTEGER NOT NULL,
                    price REAL NOT NULL,
                    total_value REAL NOT NULL,
                    realised_pnl REAL NOT NULL DEFAULT 0.0,
                    data_source TEXT NOT NULL,
                    executed_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS watchlist (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    symbol TEXT NOT NULL,
                    added_at TEXT NOT NULL,
                    UNIQUE(user_id, symbol),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS market_cache (
                    symbol TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    meta_json TEXT NOT NULL,
                    fetched_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS ai_predictions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    symbol TEXT NOT NULL,
                    signal TEXT NOT NULL CHECK(signal IN ('BUY', 'SELL', 'HOLD')),
                    predicted_direction TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    prob_up REAL NOT NULL,
                    prob_down REAL NOT NULL,
                    horizon_days INTEGER NOT NULL,
                    latest_close REAL NOT NULL,
                    as_of_date TEXT NOT NULL,
                    reasons_json TEXT NOT NULL,
                    indicators_json TEXT NOT NULL,
                    data_source TEXT NOT NULL,
                    freshness_status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS password_reset_tokens (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    token_hash TEXT NOT NULL UNIQUE,
                    expires_at TEXT NOT NULL,
                    used_at TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS revoked_tokens (
                    token_hash TEXT PRIMARY KEY,
                    expires_at TEXT NOT NULL,
                    revoked_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_orders_user_status ON orders(user_id, status);
                CREATE INDEX IF NOT EXISTS idx_ai_predictions_symbol_id ON ai_predictions(symbol, id DESC);
                CREATE UNIQUE INDEX IF NOT EXISTS idx_profiles_username_lower ON profiles(LOWER(username));
                """
            )
            self._ensure_column(conn, "users", "username", "TEXT")
            self._ensure_column(conn, "users", "role", "TEXT NOT NULL DEFAULT 'user'")
            self._ensure_column(conn, "users", "status", "TEXT NOT NULL DEFAULT 'active'")
            self._ensure_column(
                conn, "users", "preferences_json", f"TEXT NOT NULL DEFAULT '{default_prefs}'"
            )
            self._ensure_column(conn, "users", "last_login_at", "TEXT")
            self._ensure_column(conn, "holdings", "stop_loss_price", "REAL")
            self._ensure_column(conn, "holdings", "take_profit_price", "REAL")
            self._ensure_column(conn, "transactions", "order_id", "INTEGER")
            self._ensure_column(conn, "ai_predictions", "user_id", "INTEGER")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_ai_predictions_user_id ON ai_predictions(user_id, id DESC);"
            )

            # Non-destructive backfill of profiles for any existing user rows
            existing_users = conn.execute(
                """
                SELECT u.* FROM users u
                LEFT JOIN profiles p ON p.id = u.id
                WHERE p.id IS NULL
                """
            ).fetchall()
            for u in existing_users:
                uname = u["username"] or self._derive_unique_username(conn, u["email"], u["id"])
                conn.execute(
                    """
                    INSERT OR IGNORE INTO profiles (id, username, full_name, auth_email, updated_at, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (u["id"], uname.lower(), u["full_name"], u["email"], u["created_at"], u["created_at"]),
                )
                conn.execute("UPDATE users SET username = ? WHERE id = ?", (uname.lower(), u["id"]))

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _hydrate_user(row: Optional[sqlite3.Row]) -> Optional[dict[str, Any]]:
        if not row:
            return None
        d = dict(row)
        raw_prefs = d.get("preferences_json")
        prefs = dict(DEFAULT_TRADING_PREFERENCES)
        if raw_prefs:
            try:
                parsed = json.loads(raw_prefs) if isinstance(raw_prefs, str) else raw_prefs
                if isinstance(parsed, dict):
                    prefs.update(parsed)
            except Exception:
                pass
        d["preferences"] = prefs
        if not d.get("username") and d.get("email"):
            d["username"] = str(d["email"]).split("@")[0].lower()
        return d

    def _select_user_joined(self, conn: sqlite3.Connection, where: str, param: Any) -> Optional[dict[str, Any]]:
        row = conn.execute(
            f"""
            SELECT u.*,
                   COALESCE(p.username, u.username) AS username,
                   COALESCE(p.full_name, u.full_name) AS full_name,
                   COALESCE(p.auth_email, u.email) AS auth_email,
                   p.recovery_code_hash AS recovery_code_hash
            FROM users u
            LEFT JOIN profiles p ON p.id = u.id
            WHERE {where}
            LIMIT 1
            """,
            (param,),
        ).fetchone()
        return self._hydrate_user(row)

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
        prefs_json = json.dumps(DEFAULT_TRADING_PREFERENCES)
        clean_username = (username or email.split("@")[0]).strip().lower()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO users (
                    full_name, email, username, password_hash, role, status,
                    virtual_balance, realised_pnl, preferences_json, last_login_at, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 0.0, ?, ?, ?)
                """,
                (
                    full_name,
                    email,
                    clean_username,
                    password_hash,
                    role,
                    status,
                    initial_balance,
                    prefs_json,
                    now,
                    now,
                ),
            )
            user_id = cur.lastrowid
            conn.execute(
                """
                INSERT INTO profiles (id, username, full_name, auth_email, recovery_code_hash, updated_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, clean_username, full_name, email, recovery_code_hash, now, now),
            )
            for sym in ("RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS"):
                conn.execute(
                    "INSERT OR IGNORE INTO watchlist (user_id, symbol, added_at) VALUES (?, ?, ?)",
                    (user_id, sym, now),
                )
            return self._select_user_joined(conn, "u.id = ?", user_id)  # type: ignore[return-value]

    def get_user_by_username(self, username: str) -> Optional[dict[str, Any]]:
        clean = username.strip().lower()
        with self._connect() as conn:
            return self._select_user_joined(conn, "LOWER(COALESCE(p.username, u.username)) = ?", clean)

    def get_user_by_email(self, email: str) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            return self._select_user_joined(conn, "LOWER(COALESCE(p.auth_email, u.email)) = ?", email.lower())

    def get_user_by_id(self, user_id: UserId) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            return self._select_user_joined(conn, "u.id = ?", int(user_id))

    def update_user_balances(
        self, user_id: UserId, virtual_balance: float, realised_pnl: float
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE users SET virtual_balance = ?, realised_pnl = ? WHERE id = ?",
                (virtual_balance, realised_pnl, int(user_id)),
            )

    def update_user_last_login(self, user_id: UserId) -> None:
        now = self._now_iso()
        with self._connect() as conn:
            conn.execute(
                "UPDATE users SET last_login_at = ? WHERE id = ?",
                (now, int(user_id)),
            )

    def update_user_password(self, user_id: UserId, password_hash: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (password_hash, int(user_id)),
            )

    def update_user_recovery_hash(self, user_id: UserId, recovery_code_hash: str) -> None:
        now = self._now_iso()
        with self._connect() as conn:
            conn.execute(
                "UPDATE profiles SET recovery_code_hash = ?, updated_at = ? WHERE id = ?",
                (recovery_code_hash, now, int(user_id)),
            )

    def update_user_preferences(
        self, user_id: UserId, preferences: dict[str, Any]
    ) -> dict[str, Any]:
        merged = dict(DEFAULT_TRADING_PREFERENCES)
        merged.update(preferences)
        with self._connect() as conn:
            conn.execute(
                "UPDATE users SET preferences_json = ? WHERE id = ?",
                (json.dumps(merged), int(user_id)),
            )
            return self._select_user_joined(conn, "u.id = ?", int(user_id))  # type: ignore[return-value]

    def list_users(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT u.id,
                       COALESCE(p.full_name, u.full_name) AS full_name,
                       COALESCE(p.username, u.username) AS username,
                       u.role, u.status, u.virtual_balance, u.realised_pnl, u.last_login_at, u.created_at
                FROM users u
                LEFT JOIN profiles p ON p.id = u.id
                ORDER BY u.id DESC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def update_user_status(self, user_id: UserId, status: str) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            conn.execute(
                "UPDATE users SET status = ? WHERE id = ?",
                (status, int(user_id)),
            )
            row = conn.execute(
                """
                SELECT u.id, COALESCE(p.full_name, u.full_name) AS full_name,
                       COALESCE(p.username, u.username) AS username,
                       u.role, u.status, u.virtual_balance, u.realised_pnl, u.last_login_at, u.created_at
                FROM users u LEFT JOIN profiles p ON p.id = u.id
                WHERE u.id = ?
                """,
                (int(user_id),),
            ).fetchone()
            return dict(row) if row else None

    def update_user_role(self, user_id: UserId, role: str) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            conn.execute(
                "UPDATE users SET role = ? WHERE id = ?",
                (role, int(user_id)),
            )
            row = conn.execute(
                """
                SELECT u.id, COALESCE(p.full_name, u.full_name) AS full_name,
                       COALESCE(p.username, u.username) AS username,
                       u.role, u.status, u.virtual_balance, u.realised_pnl, u.last_login_at, u.created_at
                FROM users u LEFT JOIN profiles p ON p.id = u.id
                WHERE u.id = ?
                """,
                (int(user_id),),
            ).fetchone()
            return dict(row) if row else None

    def reset_user_paper_account(self, user_id: UserId, initial_balance: float) -> None:
        uid = int(user_id)
        with self._connect() as conn:
            conn.execute("DELETE FROM holdings WHERE user_id = ?", (uid,))
            conn.execute("DELETE FROM orders WHERE user_id = ?", (uid,))
            conn.execute("DELETE FROM transactions WHERE user_id = ?", (uid,))
            conn.execute(
                "UPDATE users SET virtual_balance = ?, realised_pnl = 0.0 WHERE id = ?",
                (initial_balance, uid),
            )

    def create_password_reset_token(
        self, user_id: UserId, token_hash: str, expires_at: str
    ) -> None:
        now = self._now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO password_reset_tokens (user_id, token_hash, expires_at, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (int(user_id), token_hash, expires_at, now),
            )

    def consume_password_reset_token(self, token_hash: str) -> Optional[UserId]:
        now = self._now_iso()
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, user_id, expires_at, used_at
                FROM password_reset_tokens
                WHERE token_hash = ?
                """,
                (token_hash,),
            ).fetchone()
            if not row or row["used_at"] is not None:
                return None
            if row["expires_at"] < now:
                return None
            conn.execute(
                "UPDATE password_reset_tokens SET used_at = ? WHERE id = ?",
                (now, row["id"]),
            )
            return int(row["user_id"])

    def revoke_token(self, token_hash: str, expires_at: str) -> None:
        now = self._now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO revoked_tokens (token_hash, expires_at, revoked_at)
                VALUES (?, ?, ?)
                """,
                (token_hash, expires_at, now),
            )

    def is_token_revoked(self, token_hash: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM revoked_tokens WHERE token_hash = ?",
                (token_hash,),
            ).fetchone()
            return row is not None

    def get_holdings(self, user_id: UserId) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM holdings WHERE user_id = ? AND quantity > 0 ORDER BY symbol ASC",
                (int(user_id),),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_holding(self, user_id: UserId, symbol: str) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM holdings WHERE user_id = ? AND symbol = ?",
                (int(user_id), symbol),
            ).fetchone()
            return dict(row) if row else None

    def upsert_holding(
        self,
        user_id: UserId,
        symbol: str,
        quantity: int,
        average_price: float,
        stop_loss_price: Optional[float] = None,
        take_profit_price: Optional[float] = None,
    ) -> None:
        now = self._now_iso()
        uid = int(user_id)
        with self._connect() as conn:
            if quantity <= 0:
                conn.execute(
                    "DELETE FROM holdings WHERE user_id = ? AND symbol = ?",
                    (uid, symbol),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO holdings (
                        user_id, symbol, quantity, average_price,
                        stop_loss_price, take_profit_price, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(user_id, symbol) DO UPDATE SET
                        quantity = excluded.quantity,
                        average_price = excluded.average_price,
                        stop_loss_price = COALESCE(excluded.stop_loss_price, holdings.stop_loss_price),
                        take_profit_price = COALESCE(excluded.take_profit_price, holdings.take_profit_price),
                        updated_at = excluded.updated_at
                    """,
                    (
                        uid,
                        symbol,
                        quantity,
                        average_price,
                        stop_loss_price,
                        take_profit_price,
                        now,
                    ),
                )

    def get_holdings_with_triggers(self, symbol: Optional[str] = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if symbol:
                rows = conn.execute(
                    """
                    SELECT * FROM holdings
                    WHERE quantity > 0 AND symbol = ?
                      AND (stop_loss_price IS NOT NULL OR take_profit_price IS NOT NULL)
                    """,
                    (symbol,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM holdings
                    WHERE quantity > 0
                      AND (stop_loss_price IS NOT NULL OR take_profit_price IS NOT NULL)
                    """
                ).fetchall()
            return [dict(r) for r in rows]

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
        filled_at = now if status == "FILLED" else None
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO orders (
                    user_id, symbol, side, order_type, quantity,
                    limit_price, stop_loss_price, take_profit_price,
                    executed_price, status, rejection_reason, data_source,
                    created_at, updated_at, filled_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(user_id),
                    symbol,
                    side,
                    order_type,
                    quantity,
                    limit_price,
                    stop_loss_price,
                    take_profit_price,
                    executed_price,
                    status,
                    rejection_reason,
                    data_source,
                    now,
                    now,
                    filled_at,
                ),
            )
            row = conn.execute("SELECT * FROM orders WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def get_orders(
        self, user_id: UserId, status: Optional[str] = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        uid = int(user_id)
        with self._connect() as conn:
            if status:
                rows = conn.execute(
                    """
                    SELECT * FROM orders
                    WHERE user_id = ? AND status = ?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (uid, status, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM orders
                    WHERE user_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (uid, limit),
                ).fetchall()
            return [dict(r) for r in rows]

    def get_order_by_id(self, order_id: int) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
            return dict(row) if row else None

    def get_pending_orders(self, symbol: Optional[str] = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if symbol:
                rows = conn.execute(
                    "SELECT * FROM orders WHERE status = 'PENDING' AND symbol = ? ORDER BY id ASC",
                    (symbol,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM orders WHERE status = 'PENDING' ORDER BY id ASC"
                ).fetchall()
            return [dict(r) for r in rows]

    def update_order_status(
        self,
        order_id: int,
        status: str,
        executed_price: Optional[float] = None,
        rejection_reason: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        now = self._now_iso()
        filled_at = now if status == "FILLED" else None
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE orders
                SET status = ?,
                    executed_price = COALESCE(?, executed_price),
                    rejection_reason = COALESCE(?, rejection_reason),
                    updated_at = ?,
                    filled_at = COALESCE(?, filled_at)
                WHERE id = ?
                """,
                (status, executed_price, rejection_reason, now, filled_at, order_id),
            )
            row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
            return dict(row) if row else None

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
        now = self._now_iso()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO transactions
                    (user_id, order_id, symbol, side, quantity, price, total_value, realised_pnl, data_source, executed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(user_id),
                    order_id,
                    symbol,
                    side,
                    quantity,
                    price,
                    total_value,
                    realised_pnl,
                    data_source,
                    now,
                ),
            )
            row = conn.execute(
                "SELECT * FROM transactions WHERE id = ?", (cur.lastrowid,)
            ).fetchone()
            return dict(row)

    def get_transactions(self, user_id: UserId, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM transactions
                WHERE user_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (int(user_id), limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_watchlist(self, user_id: UserId) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT symbol FROM watchlist WHERE user_id = ? ORDER BY id ASC",
                (int(user_id),),
            ).fetchall()
            return [r["symbol"] for r in rows]

    def add_to_watchlist(self, user_id: UserId, symbol: str) -> None:
        now = self._now_iso()
        with self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO watchlist (user_id, symbol, added_at) VALUES (?, ?, ?)",
                (int(user_id), symbol, now),
            )

    def remove_from_watchlist(self, user_id: UserId, symbol: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM watchlist WHERE user_id = ? AND symbol = ?",
                (int(user_id), symbol),
            )

    def get_tracked_symbols(self) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT symbol FROM watchlist
                UNION
                SELECT symbol FROM holdings WHERE quantity > 0
                UNION
                SELECT symbol FROM orders WHERE status = 'PENDING'
                """
            ).fetchall()
            return sorted({r["symbol"] for r in rows})

    def get_cached_ohlcv(self, symbol: str) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM market_cache WHERE symbol = ?",
                (symbol,),
            ).fetchone()
            return dict(row) if row else None

    def save_cached_ohlcv(
        self, symbol: str, payload_json: str, meta_json: str, fetched_at: str
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO market_cache (symbol, payload_json, meta_json, fetched_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(symbol) DO UPDATE SET
                    payload_json = excluded.payload_json,
                    meta_json = excluded.meta_json,
                    fetched_at = excluded.fetched_at
                """,
                (symbol, payload_json, meta_json, fetched_at),
            )

    def save_ai_prediction(
        self, prediction: dict[str, Any], user_id: Optional[UserId] = None
    ) -> dict[str, Any]:
        now = self._now_iso()
        uid = int(user_id) if user_id is not None else None
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO ai_predictions (
                    user_id, symbol, signal, predicted_direction, confidence, prob_up, prob_down,
                    horizon_days, latest_close, as_of_date, reasons_json, indicators_json,
                    data_source, freshness_status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uid,
                    prediction["symbol"],
                    prediction["signal"],
                    prediction["predicted_direction"],
                    float(prediction["confidence"]),
                    float(prediction["prob_up"]),
                    float(prediction["prob_down"]),
                    int(prediction["horizon_days"]),
                    float(prediction["latest_close"]),
                    prediction["as_of_date"],
                    json.dumps(prediction.get("reasons", [])),
                    json.dumps(prediction.get("indicators", {})),
                    prediction["data_source"],
                    prediction.get("freshness_status", "DELAYED"),
                    now,
                ),
            )
            row = conn.execute(
                "SELECT * FROM ai_predictions WHERE id = ?", (cur.lastrowid,)
            ).fetchone()
            return dict(row)

    def get_latest_ai_prediction(self, symbol: str) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM ai_predictions WHERE symbol = ? ORDER BY id DESC LIMIT 1",
                (symbol,),
            ).fetchone()
            return dict(row) if row else None

    def get_ai_prediction_history(self, symbol: str, limit: int = 20) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM ai_predictions WHERE symbol = ? ORDER BY id DESC LIMIT ?",
                (symbol, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_user_ai_predictions(self, user_id: UserId, limit: int = 30) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM ai_predictions WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                (int(user_id), limit),
            ).fetchall()
            return [dict(r) for r in rows]
