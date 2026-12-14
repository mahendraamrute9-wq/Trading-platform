"""Broker adapter registry (paper trading active; live brokers disabled)."""

from __future__ import annotations

from app.brokers.angel_one import AngelOneAdapter
from app.brokers.base import BrokerCapabilities
from app.brokers.paper_broker import PaperBrokerAdapter
from app.brokers.upstox import UpstoxAdapter
from app.brokers.zerodha_kite import ZerodhaKiteAdapter

paper_broker = PaperBrokerAdapter()
future_brokers = [
    ZerodhaKiteAdapter(),
    UpstoxAdapter(),
    AngelOneAdapter(),
]


def get_broker_registry() -> list[BrokerCapabilities]:
    return [paper_broker.capabilities(), *(b.capabilities() for b in future_brokers)]
