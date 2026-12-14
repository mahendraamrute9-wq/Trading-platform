"""SQLite implementation of DatabaseRepository."""

from __future__ import annotations

import json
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

    @staticmethod
    def _ensure_column(
        conn: sqlite3.Connection, table: str, column: str, definition: str
    ) -> None:
        cols = {row["name"] for row in conn.execute(f"PRAGMA table_info({table});").fetchall()}
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition};")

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
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_orders_user_status ON orders(user_id, status);
                CREATE INDEX IF NOT EXISTS idx_ai_predictions_symbol_id ON ai_predictions(symbol, id DESC);
                """
            )
            # Safe forward migration for pre-existing databases
            self._ensure_column(conn, "holdings", "stop_loss_price", "REAL")
            self._ensure_column(conn, "holdings", "take_profit_price", "REAL")
            self._ensure_column(conn, "transactions", "order_id", "INTEGER")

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
            conn.execute("DELETE FROM orders WHERE user_id = ?", (user_id,))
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
        self,
        user_id: int,
        symbol: str,
        quantity: int,
        average_price: float,
        stop_loss_price: Optional[float] = None,
        take_profit_price: Optional[float] = None,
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
                        user_id,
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
        user_id: int,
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
                    user_id,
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
        self, user_id: int, status: Optional[str] = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if status:
                rows = conn.execute(
                    """
                    SELECT * FROM orders
                    WHERE user_id = ? AND status = ?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (user_id, status, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM orders
                    WHERE user_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (user_id, limit),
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
        user_id: int,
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
                    user_id,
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

    def save_ai_prediction(self, prediction: dict[str, Any]) -> dict[str, Any]:
        now = self._now_iso()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO ai_predictions (
                    symbol, signal, predicted_direction, confidence, prob_up, prob_down,
                    horizon_days, latest_close, as_of_date, reasons_json, indicators_json,
                    data_source, freshness_status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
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
