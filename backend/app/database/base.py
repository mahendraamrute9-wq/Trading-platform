"""Abstract repository interface so SQLite can be swapped for Supabase/Postgres cleanly."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional


class DatabaseRepository(ABC):
    @abstractmethod
    def init_schema(self) -> None:
        """Create tables and indexes if they do not exist."""

    # --- Users ---
    @abstractmethod
    def create_user(
        self, full_name: str, email: str, password_hash: str, initial_balance: float
    ) -> dict[str, Any]:
        """Insert a new user and return user row."""

    @abstractmethod
    def get_user_by_email(self, email: str) -> Optional[dict[str, Any]]:
        """Fetch user row by email."""

    @abstractmethod
    def get_user_by_id(self, user_id: int) -> Optional[dict[str, Any]]:
        """Fetch user row by id."""

    @abstractmethod
    def update_user_balances(
        self, user_id: int, virtual_balance: float, realised_pnl: float
    ) -> None:
        """Persist updated virtual balance and cumulative realised P&L."""

    @abstractmethod
    def reset_user_paper_account(self, user_id: int, initial_balance: float) -> None:
        """Reset virtual balance, holdings, and transactions for a user."""

    # --- Holdings & Transactions ---
    @abstractmethod
    def get_holdings(self, user_id: int) -> list[dict[str, Any]]:
        """Return all open paper holdings for a user."""

    @abstractmethod
    def get_holding(self, user_id: int, symbol: str) -> Optional[dict[str, Any]]:
        """Return single holding for user and symbol."""

    @abstractmethod
    def upsert_holding(
        self, user_id: int, symbol: str, quantity: int, average_price: float
    ) -> None:
        """Create, update, or delete (when qty <= 0) a paper holding."""

    @abstractmethod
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
        """Record a simulated trade transaction."""

    @abstractmethod
    def get_transactions(self, user_id: int, limit: int = 100) -> list[dict[str, Any]]:
        """Return user's paper trading transaction history newest first."""

    # --- Watchlist ---
    @abstractmethod
    def get_watchlist(self, user_id: int) -> list[str]:
        """Return ordered list of symbols in the user's watchlist."""

    @abstractmethod
    def add_to_watchlist(self, user_id: int, symbol: str) -> None:
        """Add symbol to watchlist (idempotent)."""

    @abstractmethod
    def remove_from_watchlist(self, user_id: int, symbol: str) -> None:
        """Remove symbol from watchlist."""

    # --- Market Data Cache ---
    @abstractmethod
    def get_cached_ohlcv(self, symbol: str) -> Optional[dict[str, Any]]:
        """Retrieve cached OHLCV JSON payload and timestamp for symbol."""

    @abstractmethod
    def save_cached_ohlcv(
        self, symbol: str, payload_json: str, meta_json: str, fetched_at: str
    ) -> None:
        """Store OHLCV JSON payload in local cache."""
