"""Paper trading simulation service (virtual ₹1,00,000 INR only, never real money)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from app.config import settings
from app.database.base import DatabaseRepository
from app.services.market_data import get_stock_info, normalize_indian_symbol


class PaperTradingError(Exception):
    """Raised on invalid paper trading order (e.g. insufficient virtual cash or holdings)."""


def execute_paper_order(
    repo: DatabaseRepository,
    user_id: int,
    symbol: str,
    side: str,
    quantity: int,
    quote_lookup: Callable[[str], dict[str, Any]] = get_stock_info,
) -> dict[str, Any]:
    """Execute a simulated BUY or SELL order at the latest available market price.

    Maintains weighted-average purchase price, realised P&L, and transaction history.
    """
    if quantity <= 0:
        raise PaperTradingError("Order quantity must be a positive integer.")

    norm_symbol = normalize_indian_symbol(symbol)
    user = repo.get_user_by_id(user_id)
    if not user:
        raise PaperTradingError("User account not found.")

    quote = quote_lookup(norm_symbol)
    exec_price = round(float(quote["latest_price"]), 2)
    if exec_price <= 0:
        raise PaperTradingError(f"Invalid latest price for {norm_symbol}.")

    total_value = round(exec_price * quantity, 2)
    virtual_balance = float(user["virtual_balance"])
    cumulative_realised_pnl = float(user["realised_pnl"])
    existing = repo.get_holding(user_id, norm_symbol)

    if side == "BUY":
        if total_value > virtual_balance + 1e-6:
            raise PaperTradingError(
                f"Insufficient virtual balance. Order costs ₹{total_value:,.2f}, "
                f"available balance is ₹{virtual_balance:,.2f}."
            )
        old_qty = int(existing["quantity"]) if existing else 0
        old_avg = float(existing["average_price"]) if existing else 0.0
        new_qty = old_qty + quantity
        new_avg = round(((old_qty * old_avg) + (quantity * exec_price)) / new_qty, 4)

        new_balance = round(virtual_balance - total_value, 2)
        realised_pnl_trade = 0.0

        repo.upsert_holding(user_id, norm_symbol, new_qty, new_avg)
        repo.update_user_balances(user_id, new_balance, cumulative_realised_pnl)
        tx = repo.add_transaction(
            user_id=user_id,
            symbol=norm_symbol,
            side="BUY",
            quantity=quantity,
            price=exec_price,
            total_value=total_value,
            realised_pnl=realised_pnl_trade,
            data_source=quote["data_source"],
        )
        msg = f"Simulated BUY executed: {quantity} shares of {norm_symbol} at ₹{exec_price:,.2f}."
        return {"transaction": tx, "message": msg}

    if side == "SELL":
        if not existing or int(existing["quantity"]) < quantity:
            held = int(existing["quantity"]) if existing else 0
            raise PaperTradingError(
                f"Insufficient holdings to sell {quantity} shares of {norm_symbol} (currently held: {held})."
            )
        old_qty = int(existing["quantity"])
        avg_cost = float(existing["average_price"])
        new_qty = old_qty - quantity

        realised_pnl_trade = round((exec_price - avg_cost) * quantity, 2)
        new_cumulative_realised = round(cumulative_realised_pnl + realised_pnl_trade, 2)
        new_balance = round(virtual_balance + total_value, 2)

        repo.upsert_holding(user_id, norm_symbol, new_qty, avg_cost)
        repo.update_user_balances(user_id, new_balance, new_cumulative_realised)
        tx = repo.add_transaction(
            user_id=user_id,
            symbol=norm_symbol,
            side="SELL",
            quantity=quantity,
            price=exec_price,
            total_value=total_value,
            realised_pnl=realised_pnl_trade,
            data_source=quote["data_source"],
        )
        msg = (
            f"Simulated SELL executed: {quantity} shares of {norm_symbol} at ₹{exec_price:,.2f} "
            f"(Realised P&L: ₹{realised_pnl_trade:+,.2f})."
        )
        return {"transaction": tx, "message": msg}

    raise PaperTradingError(f"Unsupported order side '{side}'. Must be BUY or SELL.")


def build_portfolio_summary(
    repo: DatabaseRepository,
    user_id: int,
    quote_lookup: Callable[[str], dict[str, Any]] = get_stock_info,
) -> dict[str, Any]:
    user = repo.get_user_by_id(user_id)
    if not user:
        raise PaperTradingError("User account not found.")

    virtual_balance = round(float(user["virtual_balance"]), 2)
    realised_pnl = round(float(user["realised_pnl"]), 2)
    raw_holdings = repo.get_holdings(user_id)
    raw_transactions = repo.get_transactions(user_id, limit=100)

    holdings_out: list[dict[str, Any]] = []
    invested_value = 0.0
    holdings_market_value = 0.0
    unrealised_pnl = 0.0
    holdings_daily_pnl = 0.0

    for h in raw_holdings:
        sym = h["symbol"]
        qty = int(h["quantity"])
        avg_price = float(h["average_price"])
        quote = quote_lookup(sym)
        latest_price = float(quote["latest_price"])
        prev_close = float(quote["previous_close"])

        inv = round(qty * avg_price, 2)
        mkt = round(qty * latest_price, 2)
        unr = round((latest_price - avg_price) * qty, 2)
        unr_pct = round(((latest_price - avg_price) / avg_price) * 100.0, 2) if avg_price > 0 else 0.0
        day_pnl = round((latest_price - prev_close) * qty, 2)

        invested_value += inv
        holdings_market_value += mkt
        unrealised_pnl += unr
        holdings_daily_pnl += day_pnl

        holdings_out.append(
            {
                "symbol": sym,
                "name": quote["name"],
                "exchange": quote["exchange"],
                "quantity": qty,
                "average_price": round(avg_price, 2),
                "latest_price": round(latest_price, 2),
                "previous_close": round(prev_close, 2),
                "market_value": mkt,
                "invested_value": inv,
                "unrealised_pnl": unr,
                "unrealised_pnl_pct": unr_pct,
                "daily_pnl": day_pnl,
                "data_source": quote["data_source"],
                "last_bar_date": quote["last_bar_date"],
            }
        )

    today_utc = datetime.now(timezone.utc).date().isoformat()
    today_realised_pnl = sum(
        float(tx["realised_pnl"])
        for tx in raw_transactions
        if tx["side"] == "SELL" and str(tx["executed_at"]).startswith(today_utc)
    )

    total_portfolio_value = round(virtual_balance + holdings_market_value, 2)
    daily_simulated_pnl = round(holdings_daily_pnl + today_realised_pnl, 2)
    initial = settings.INITIAL_VIRTUAL_BALANCE
    total_return_pct = round(((total_portfolio_value - initial) / initial) * 100.0, 2)

    return {
        "virtual_balance": virtual_balance,
        "invested_value": round(invested_value, 2),
        "holdings_market_value": round(holdings_market_value, 2),
        "total_portfolio_value": total_portfolio_value,
        "unrealised_pnl": round(unrealised_pnl, 2),
        "realised_pnl": realised_pnl,
        "daily_simulated_pnl": daily_simulated_pnl,
        "total_return_pct": total_return_pct,
        "holdings": holdings_out,
        "transactions": raw_transactions,
    }
