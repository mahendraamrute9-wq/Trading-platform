"""Future Zerodha Kite Connect adapter skeleton (disabled in paper trading mode)."""

from __future__ import annotations

from typing import Any

from app.brokers.base import BrokerAdapter, BrokerCapabilities, BrokerDisabledError
from app.config import settings


class ZerodhaKiteAdapter(BrokerAdapter):
    def capabilities(self) -> BrokerCapabilities:
        return BrokerCapabilities(
            broker_id="zerodha_kite",
            display_name="Zerodha Kite Connect",
            status="COMING_SOON",
            live_trading_enabled=False,
            supports_nse=True,
            supports_bse=True,
            configured=bool(settings.ZERODHA_API_KEY),
            description="Modular adapter ready for future Kite Connect integration (live orders disabled).",
        )

    def _guard(self) -> None:
        raise BrokerDisabledError(
            "Zerodha Kite Connect live trading is disabled. Paper trading is the only active mode."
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
