"""Abstract broker interface for paper trading and future Indian broker integrations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


class BrokerDisabledError(Exception):
    """Raised when a live broker adapter is invoked while live trading is disabled."""


@dataclass(frozen=True)
class BrokerCapabilities:
    broker_id: str
    display_name: str
    status: str  # "ACTIVE" | "COMING_SOON"
    live_trading_enabled: bool
    supports_nse: bool
    supports_bse: bool
    configured: bool
    description: str


class BrokerAdapter(ABC):
    """Modular adapter contract so Zerodha, Upstox, and Angel One can plug in safely later."""

    @abstractmethod
    def capabilities(self) -> BrokerCapabilities:
        """Return non-sensitive metadata and enabled status for this broker adapter."""

    @abstractmethod
    def place_order(self, **kwargs: Any) -> dict[str, Any]:
        """Submit an order through the broker adapter."""

    @abstractmethod
    def cancel_order(self, order_id: str, **kwargs: Any) -> dict[str, Any]:
        """Cancel an open order through the broker adapter."""

    @abstractmethod
    def get_positions(self, **kwargs: Any) -> list[dict[str, Any]]:
        """Retrieve current holdings/positions."""
