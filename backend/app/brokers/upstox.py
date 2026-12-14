"""Future Upstox API adapter skeleton (disabled in paper trading mode)."""

from __future__ import annotations

from typing import Any

from app.brokers.base import BrokerAdapter, BrokerCapabilities, BrokerDisabledError
from app.config import settings


class UpstoxAdapter(BrokerAdapter):
    def capabilities(self) -> BrokerCapabilities:
        return BrokerCapabilities(
            broker_id="upstox",
            display_name="Upstox API v2",
            status="COMING_SOON",
            live_trading_enabled=False,
            supports_nse=True,
            supports_bse=True,
            configured=bool(settings.UPSTOX_CLIENT_ID),
            description="Modular adapter ready for future Upstox integration (live orders disabled).",
        )

    def _guard(self) -> None:
        raise BrokerDisabledError(
            "Upstox live trading is disabled. Paper trading is the only active mode."
        )

    def place_order(self, **kwargs: Any) -> dict[str, Any]:
        self._guard()
        return {}

    def cancel_order(self, order_id: str, **kwargs: Any) -> dict[str, Any]:
        self._guard()
        return {}

    def get_positions(self, **kwargs: Any) -> list[dict[str, Any]]:
        self._guard()
        return []
