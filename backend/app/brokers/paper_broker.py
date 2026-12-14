"""Active virtual paper trading broker adapter."""

from __future__ import annotations

from typing import Any

from app.brokers.base import BrokerAdapter, BrokerCapabilities


class PaperBrokerAdapter(BrokerAdapter):
    def capabilities(self) -> BrokerCapabilities:
        return BrokerCapabilities(
            broker_id="paper",
            display_name="TradeMind Virtual Paper Engine",
            status="ACTIVE",
            live_trading_enabled=False,
            supports_nse=True,
            supports_bse=True,
            configured=True,
            description="Active simulated execution using ₹1,00,000 virtual capital only.",
        )

    def place_order(self, **kwargs: Any) -> dict[str, Any]:
        return {"mode": "PAPER", "accepted": True, **kwargs}

    def cancel_order(self, order_id: str, **kwargs: Any) -> dict[str, Any]:
        return {"mode": "PAPER", "order_id": order_id, "cancelled": True}

    def get_positions(self, **kwargs: Any) -> list[dict[str, Any]]:
        return []
