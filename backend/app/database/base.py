"""Abstract repository interface supporting SQLite and Supabase/PostgreSQL."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional, Union

UserId = Union[int, str]


class DatabaseRepository(ABC):
    @abstractmethod
    def init_schema(self) -> None:
        """Create tables and indexes if they do not exist."""

    # --- Users, Profiles & Preferences ---
    @abstractmethod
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
        """Insert a new user and corresponding profile row and return hydrated user."""

    @abstractmethod
    def get_user_by_username(self, username: str) -> Optional[dict[str, Any]]:
        """Fetch user row by case-insensitive username from profiles."""

    @abstractmethod
    def get_user_by_email(self, email: str) -> Optional[dict[str, Any]]:
        """Fetch user row by internal auth identifier."""

    @abstractmethod
    def get_user_by_id(self, user_id: UserId) -> Optional[dict[str, Any]]:
        """Fetch user row by id."""

    @abstractmethod
    def update_user_recovery_hash(
        self, user_id: UserId, recovery_code_hash: str
    ) -> None:
        """Persist rotated hashed account recovery code."""

    @abstractmethod
    def update_user_balances(
        self, user_id: UserId, virtual_balance: float, realised_pnl: float
    ) -> None:
        """Persist updated virtual balance and cumulative realised P&L."""

    @abstractmethod
    def update_user_last_login(self, user_id: UserId) -> None:
        """Record latest login timestamp."""

    @abstractmethod
    def update_user_password(self, user_id: UserId, password_hash: str) -> None:
        """Update user password hash securely."""

    @abstractmethod
    def update_user_preferences(
        self, user_id: UserId, preferences: dict[str, Any]
    ) -> dict[str, Any]:
        """Persist trading preferences for a user."""

    @abstractmethod
    def list_users(self) -> list[dict[str, Any]]:
        """Return safe user summaries (never password hashes) for admin dashboard."""

    @abstractmethod
    def update_user_status(self, user_id: UserId, status: str) -> Optional[dict[str, Any]]:
        """Update user account status ('active' or 'suspended')."""

    @abstractmethod
    def update_user_role(self, user_id: UserId, role: str) -> Optional[dict[str, Any]]:
        """Update user role ('user' or 'admin')."""

    @abstractmethod
    def reset_user_paper_account(self, user_id: UserId, initial_balance: float) -> None:
        """Reset virtual balance, holdings, orders, and transactions for a user."""

    # --- Password Reset & Token Revocation ---
    @abstractmethod
    def create_password_reset_token(
        self, user_id: UserId, token_hash: str, expires_at: str
    ) -> None:
        """Store a single-use hashed password reset token."""

    @abstractmethod
    def consume_password_reset_token(self, token_hash: str) -> Optional[UserId]:
        """Validate and mark a hashed reset token as used, returning user_id if valid."""

    @abstractmethod
    def revoke_token(self, token_hash: str, expires_at: str) -> None:
        """Record a logged-out JWT hash so it cannot be reused."""

    @abstractmethod
    def is_token_revoked(self, token_hash: str) -> bool:
        """Check whether a JWT hash has been revoked."""

    # --- Holdings ---
    @abstractmethod
    def get_holdings(self, user_id: UserId) -> list[dict[str, Any]]:
        """Return all open paper holdings for a user."""

    @abstractmethod
    def get_holding(self, user_id: UserId, symbol: str) -> Optional[dict[str, Any]]:
        """Return single holding for user and symbol."""

    @abstractmethod
    def upsert_holding(
        self,
        user_id: UserId,
        symbol: str,
        quantity: int,
        average_price: float,
        stop_loss_price: Optional[float] = None,
        take_profit_price: Optional[float] = None,
    ) -> None:
        """Create, update, or delete (when qty <= 0) a paper holding."""

    @abstractmethod
    def get_holdings_with_triggers(self, symbol: Optional[str] = None) -> list[dict[str, Any]]:
        """Return holdings with stop-loss or take-profit price levels set."""

    # --- Orders ---
    @abstractmethod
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
        """Insert a paper order record."""

    @abstractmethod
    def get_orders(
        self, user_id: UserId, status: Optional[str] = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        """List orders for a user newest first."""

    @abstractmethod
    def get_order_by_id(self, order_id: int) -> Optional[dict[str, Any]]:
        """Fetch single order by ID."""

    @abstractmethod
    def get_pending_orders(self, symbol: Optional[str] = None) -> list[dict[str, Any]]:
        """Return all PENDING orders across users (optionally filtered by symbol)."""

    @abstractmethod
    def update_order_status(
        self,
        order_id: int,
        status: str,
        executed_price: Optional[float] = None,
        rejection_reason: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        """Update order status and fill metadata."""

    # --- Transactions ---
    @abstractmethod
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
        """Record a simulated trade transaction."""

    @abstractmethod
    def get_transactions(self, user_id: UserId, limit: int = 100) -> list[dict[str, Any]]:
        """Return user's paper trading transaction history newest first."""

    # --- Watchlist ---
    @abstractmethod
    def get_watchlist(self, user_id: UserId) -> list[str]:
        """Return ordered list of symbols in the user's watchlist."""

    @abstractmethod
    def add_to_watchlist(self, user_id: UserId, symbol: str) -> None:
        """Add symbol to watchlist (idempotent)."""

    @abstractmethod
    def remove_from_watchlist(self, user_id: UserId, symbol: str) -> None:
        """Remove symbol from watchlist."""

    @abstractmethod
    def get_tracked_symbols(self) -> list[str]:
        """Return distinct symbols from all user watchlists, holdings, and pending orders."""

    # --- Market Data Cache & AI Predictions ---
    @abstractmethod
    def get_cached_ohlcv(self, symbol: str) -> Optional[dict[str, Any]]:
        """Retrieve cached OHLCV JSON payload and timestamp for symbol."""

    @abstractmethod
    def save_cached_ohlcv(
        self, symbol: str, payload_json: str, meta_json: str, fetched_at: str
    ) -> None:
        """Store OHLCV JSON payload in local cache."""

    @abstractmethod
    def save_ai_prediction(
        self, prediction: dict[str, Any], user_id: Optional[UserId] = None
    ) -> dict[str, Any]:
        """Persist an AI prediction snapshot (optionally scoped to a user)."""

    @abstractmethod
    def get_latest_ai_prediction(self, symbol: str) -> Optional[dict[str, Any]]:
        """Retrieve the latest stored AI prediction snapshot for a symbol."""

    @abstractmethod
    def get_ai_prediction_history(self, symbol: str, limit: int = 20) -> list[dict[str, Any]]:
        """Retrieve recent AI prediction snapshots for a symbol."""

    @abstractmethod
    def get_user_ai_predictions(self, user_id: UserId, limit: int = 30) -> list[dict[str, Any]]:
        """Retrieve private AI prediction history generated for a specific user."""
