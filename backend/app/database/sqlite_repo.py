"""SQLite implementation of DatabaseRepository."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from app.config import settings
from app.database.base import DatabaseRepository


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

    def init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    virtual_balance REAL NOT NULL,
                    realised_pnl REAL NOT NULL DEFAULT 0.0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS holdings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    symbol TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    average_price REAL NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(user_id, symbol),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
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
                """
            )

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    def create_user(
        self, full_name: str, email: str, password_hash: str, initial_balance: float
    ) -> dict[str, Any]:
        now = self._now_iso()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO users (full_name, email, password_hash, virtual_balance, realised_pnl, created_at)
                VALUES (?, ?, ?, ?, 0.0, ?)
                """,
                (full_name, email, password_hash, initial_balance, now),
            )
            user_id = cur.lastrowid
            # Seed starter Indian stocks in watchlist
            for sym in ("RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS"):
                conn.execute(
                    "INSERT OR IGNORE INTO watchlist (user_id, symbol, added_at) VALUES (?, ?, ?)",
                    (user_id, sym, now),
                )
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            return dict(row)

    def get_user_by_email(self, email: str) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
            return dict(row) if row else None

    def get_user_by_id(self, user_id: int) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            return dict(row) if row else None

    def update_user_balances(
        self, user_id: int, virtual_balance: float, realised_pnl: float
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE users SET virtual_balance = ?, realised_pnl = ? WHERE id = ?",
                (virtual_balance, realised_pnl, user_id),
            )

    def reset_user_paper_account(self, user_id: int, initial_balance: float) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM holdings WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM transactions WHERE user_id = ?", (user_id,))
            conn.execute(
                "UPDATE users SET virtual_balance = ?, realised_pnl = 0.0 WHERE id = ?",
                (initial_balance, user_id),
            )

    def get_holdings(self, user_id: int) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM holdings WHERE user_id = ? AND quantity > 0 ORDER BY symbol ASC",
                (user_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_holding(self, user_id: int, symbol: str) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM holdings WHERE user_id = ? AND symbol = ?",
                (user_id, symbol),
            ).fetchone()
            return dict(row) if row else None

    def upsert_holding(
        self, user_id: int, symbol: str, quantity: int, average_price: float
    ) -> None:
        now = self._now_iso()
        with self._connect() as conn:
            if quantity <= 0:
                conn.execute(
                    "DELETE FROM holdings WHERE user_id = ? AND symbol = ?",
                    (user_id, symbol),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO holdings (user_id, symbol, quantity, average_price, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(user_id, symbol) DO UPDATE SET
                        quantity = excluded.quantity,
                        average_price = excluded.average_price,
                        updated_at = excluded.updated_at
                    """,
                    (user_id, symbol, quantity, average_price, now),
                )

    def add_transaction(
        self,
        user_id: int,
        symbol: str,
        side: str,
        quantity: int,
        price: float,
        total_value: float,
        realised_pnl: float,
        data_source: str,
    ) -> dict[str, Any]:
        now = self._now_iso()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO transactions
                    (user_id, symbol, side, quantity, price, total_value, realised_pnl, data_source, executed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, symbol, side, quantity, price, total_value, realised_pnl, data_source, now),
            )
            row = conn.execute(
                "SELECT * FROM transactions WHERE id = ?", (cur.lastrowid,)
            ).fetchone()
            return dict(row)

    def get_transactions(self, user_id: int, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM transactions
                WHERE user_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_watchlist(self, user_id: int) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT symbol FROM watchlist WHERE user_id = ? ORDER BY id ASC",
                (user_id,),
            ).fetchall()
            return [r["symbol"] for r in rows]

    def add_to_watchlist(self, user_id: int, symbol: str) -> None:
        now = self._now_iso()
        with self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO watchlist (user_id, symbol, added_at) VALUES (?, ?, ?)",
                (user_id, symbol, now),
            )

    def remove_from_watchlist(self, user_id: int, symbol: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM watchlist WHERE user_id = ? AND symbol = ?",
                (user_id, symbol),
            )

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
