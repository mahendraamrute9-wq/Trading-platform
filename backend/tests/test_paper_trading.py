"""Comprehensive tests for paper trading calculations and API workflows."""

from __future__ import annotations

from pathlib import Path
import pytest

from app.config import settings
from app.database.sqlite_repo import SQLiteRepository
from app.services.auth_service import hash_password
from app.services.paper_trading import (
    PaperTradingError,
    build_portfolio_summary,
    execute_paper_order,
)


def make_quote_fn(prices: dict[str, tuple[float, float]]):
    def _lookup(symbol: str):
        latest, prev = prices[symbol]
        return {
            "symbol": symbol,
            "name": f"{symbol} Corp",
            "exchange": "BSE" if symbol.endswith(".BO") else "NSE",
            "sector": "Testing",
            "latest_price": latest,
            "previous_close": prev,
            "data_source": "sample_historical_csv",
            "last_bar_date": "2026-12-11",
        }

    return _lookup


def test_paper_trading_average_price_realised_and_unrealised_pnl(tmp_path: Path) -> None:
    repo = SQLiteRepository(db_path=tmp_path / "test_trading.db")
    user = repo.create_user(
        full_name="Aarav Mehta",
        email="aarav@example.com",
        password_hash=hash_password("Secret123!"),
        initial_balance=settings.INITIAL_VIRTUAL_BALANCE,
    )
    user_id = user["id"]
    assert user["virtual_balance"] == pytest.approx(100_000.0)

    # 1. Buy 10 shares of RELIANCE.NS @ ₹1,000 (prev close ₹980)
    prices = {"RELIANCE.NS": (1000.0, 980.0)}
    execute_paper_order(repo, user_id, "RELIANCE.NS", "BUY", 10, quote_lookup=make_quote_fn(prices))

    summary = build_portfolio_summary(repo, user_id, quote_lookup=make_quote_fn(prices))
    assert summary["virtual_balance"] == pytest.approx(90_000.0)
    assert summary["invested_value"] == pytest.approx(10_000.0)
    assert summary["holdings_market_value"] == pytest.approx(10_000.0)
    assert summary["unrealised_pnl"] == pytest.approx(0.0)
    assert summary["daily_simulated_pnl"] == pytest.approx(200.0)  # (1000 - 980) * 10

    # 2. Buy 10 more shares @ ₹1,200 -> weighted average should be ₹1,100
    prices["RELIANCE.NS"] = (1200.0, 1150.0)
    execute_paper_order(repo, user_id, "RELIANCE.NS", "BUY", 10, quote_lookup=make_quote_fn(prices))

    summary = build_portfolio_summary(repo, user_id, quote_lookup=make_quote_fn(prices))
    assert summary["virtual_balance"] == pytest.approx(78_000.0)  # 90,000 - 12,000
    assert len(summary["holdings"]) == 1
    holding = summary["holdings"][0]
    assert holding["quantity"] == 20
    assert holding["average_price"] == pytest.approx(1100.0)
    assert holding["unrealised_pnl"] == pytest.approx(2000.0)  # (1200 - 1100) * 20

    # 3. Partial SELL: sell 5 shares @ ₹1,300 -> realised P&L = (1300 - 1100) * 5 = +₹1,000
    # Remaining 15 shares keep avg_price ₹1,100; unrealised P&L = (1300 - 1100) * 15 = +₹3,000
    prices["RELIANCE.NS"] = (1300.0, 1250.0)
    execute_paper_order(repo, user_id, "RELIANCE.NS", "SELL", 5, quote_lookup=make_quote_fn(prices))

    summary = build_portfolio_summary(repo, user_id, quote_lookup=make_quote_fn(prices))
    assert summary["virtual_balance"] == pytest.approx(84_500.0)  # 78,000 + 6,500
    assert summary["realised_pnl"] == pytest.approx(1000.0)
    assert summary["unrealised_pnl"] == pytest.approx(3000.0)
    assert summary["total_portfolio_value"] == pytest.approx(84_500.0 + 15 * 1300.0)
    assert summary["holdings"][0]["quantity"] == 15
    assert summary["holdings"][0]["average_price"] == pytest.approx(1100.0)
    # Daily simulated P&L = holdings day P&L (15 * (1300-1250)=750) + today realised (1000) = 1750
    assert summary["daily_simulated_pnl"] == pytest.approx(1750.0)

    # 4. Full SELL remaining 15 shares @ ₹1,000 -> realised loss = (1000 - 1100) * 15 = -₹1,500
    # Cumulative realised = +1000 - 1500 = -₹500
    prices["RELIANCE.NS"] = (1000.0, 1300.0)
    execute_paper_order(repo, user_id, "RELIANCE.NS", "SELL", 15, quote_lookup=make_quote_fn(prices))

    summary = build_portfolio_summary(repo, user_id, quote_lookup=make_quote_fn(prices))
    assert summary["virtual_balance"] == pytest.approx(99_500.0)
    assert summary["realised_pnl"] == pytest.approx(-500.0)
    assert summary["unrealised_pnl"] == pytest.approx(0.0)
    assert summary["holdings"] == []
    assert len(summary["transactions"]) == 4


def test_paper_trading_validation_guards(tmp_path: Path) -> None:
    repo = SQLiteRepository(db_path=tmp_path / "test_guards.db")
    user = repo.create_user(
        full_name="Priya Nair",
        email="priya@example.com",
        password_hash=hash_password("Secret123!"),
        initial_balance=settings.INITIAL_VIRTUAL_BALANCE,
    )
    prices = {"TCS.NS": (4000.0, 3950.0)}

    # Cannot buy more than ₹1,00,000 balance (26 * 4000 = 104,000)
    with pytest.raises(PaperTradingError, match="Insufficient virtual balance"):
        execute_paper_order(repo, user["id"], "TCS.NS", "BUY", 26, quote_lookup=make_quote_fn(prices))

    # Cannot sell shares not owned
    with pytest.raises(PaperTradingError, match="Insufficient holdings"):
        execute_paper_order(repo, user["id"], "TCS.NS", "SELL", 1, quote_lookup=make_quote_fn(prices))

    # Non-positive quantity fails
    with pytest.raises(PaperTradingError, match="positive integer"):
        execute_paper_order(repo, user["id"], "TCS.NS", "BUY", 0, quote_lookup=make_quote_fn(prices))
