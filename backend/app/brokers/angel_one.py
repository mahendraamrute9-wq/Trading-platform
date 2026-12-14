"""Future Angel One SmartAPI adapter skeleton (disabled in paper trading mode)."""

from __future__ import annotations

from typing import Any

from app.brokers.base import BrokerAdapter, BrokerCapabilities, BrokerDisabledError
from app.config import settings


class AngelOneAdapter(BrokerAdapter):
    def capabilities(self) -> BrokerCapabilities:
        return BrokerCapabilities(
            broker_id="angel_one",
            display_name="Angel One SmartAPI",
            status="COMING_SOON",
            live_trading_enabled=False,
            supports_nse=True,
            supports_bse=True,
            configured=bool(settings.ANGELONE_API_KEY),
            description="Modular adapter ready for future Angel One SmartAPI integration (live orders disabled).",
        )

    def _guard(self) -> None:
        raise BrokerDisabledError(
            "Angel One SmartAPI live trading is disabled. Paper trading is the only active mode."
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
