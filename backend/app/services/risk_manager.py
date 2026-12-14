"""Backend risk management rules for paper trading orders."""

from __future__ import annotations

from typing import Any, Callable, Optional

from app.config import settings
from app.database.base import DatabaseRepository


class RiskCheckError(Exception):
    """Raised when an order violates backend risk management rules."""


def compute_reserved_buy_funds(pending_orders: list[dict[str, Any]]) -> float:
    reserved = 0.0
    for o in pending_orders:
        if o["side"] == "BUY" and o["status"] == "PENDING":
            ref_price = float(o.get("limit_price") or 0.0)
            reserved += ref_price * int(o["quantity"])
    return round(reserved, 2)


def compute_reserved_sell_qty(pending_orders: list[dict[str, Any]], symbol: str) -> int:
    return sum(
        int(o["quantity"])
        for o in pending_orders
        if o["symbol"] == symbol and o["side"] == "SELL" and o["status"] == "PENDING"
    )


def validate_order_risk(
    repo: DatabaseRepository,
    user: dict[str, Any],
    symbol: str,
    side: str,
    order_type: str,
    quantity: int,
    latest_price: float,
    limit_price: Optional[float],
    stop_loss_price: Optional[float],
    take_profit_price: Optional[float],
    quote_lookup: Callable[[str], dict[str, Any]],
) -> None:
    if settings.TRADING_MODE != "PAPER" or settings.LIVE_TRADING_ENABLED:
        raise RiskCheckError("Live trading is disabled. Only PAPER TRADING mode is active.")

    if quantity <= 0:
        raise RiskCheckError("Order quantity must be a positive integer.")
    if quantity > settings.MAX_ORDER_QUANTITY:
        raise RiskCheckError(
            f"Order quantity ({quantity}) exceeds max single-order limit of {settings.MAX_ORDER_QUANTITY:,} shares."
        )

    exec_ref_price = (
        float(limit_price)
        if order_type == "LIMIT" and limit_price is not None
        else float(stop_loss_price)
        if order_type == "STOP_LOSS" and stop_loss_price is not None
        else float(take_profit_price)
        if order_type == "TAKE_PROFIT" and take_profit_price is not None
        else float(latest_price)
    )
    order_value = round(exec_ref_price * quantity, 2)

    user_id = int(user["id"])
    pending_orders = repo.get_orders(user_id, status="PENDING", limit=200)
    holdings = repo.get_holdings(user_id)
    existing_holding = repo.get_holding(user_id, symbol)

    if side == "BUY":
        reserved_cash = compute_reserved_buy_funds(pending_orders)
        available_funds = round(float(user["virtual_balance"]) - reserved_cash, 2)
        if order_value > available_funds + 1e-6:
            raise RiskCheckError(
                f"Insufficient virtual balance. Order requires ₹{order_value:,.2f}, "
                f"available funds are ₹{available_funds:,.2f} (reserved in pending orders: ₹{reserved_cash:,.2f})."
            )

    if order_value > settings.MAX_ORDER_VALUE_INR:
        raise RiskCheckError(
            f"Order value ₹{order_value:,.2f} exceeds single-order risk limit of ₹{settings.MAX_ORDER_VALUE_INR:,.2f}."
        )

    # Order type parameter validation
    if order_type == "LIMIT" and (limit_price is None or limit_price <= 0):
        raise RiskCheckError("LIMIT orders require a positive limit_price.")
    if order_type == "STOP_LOSS":
        if side != "SELL":
            raise RiskCheckError("STOP_LOSS orders must be SELL orders to protect an open position.")
        if stop_loss_price is None or stop_loss_price <= 0:
            raise RiskCheckError("STOP_LOSS orders require a positive stop_loss_price.")
        if stop_loss_price >= latest_price:
            raise RiskCheckError(
                f"Stop-loss price (₹{stop_loss_price:,.2f}) must be below current market price (₹{latest_price:,.2f})."
            )
    if order_type == "TAKE_PROFIT":
        if side != "SELL":
            raise RiskCheckError("TAKE_PROFIT orders must be SELL orders to lock in gains.")
        if take_profit_price is None or take_profit_price <= 0:
            raise RiskCheckError("TAKE_PROFIT orders require a positive take_profit_price.")
        if take_profit_price <= latest_price:
            raise RiskCheckError(
                f"Take-profit price (₹{take_profit_price:,.2f}) must be above current market price (₹{latest_price:,.2f})."
            )

    if side == "BUY":
        if stop_loss_price is not None and stop_loss_price >= exec_ref_price:
            raise RiskCheckError(
                f"Attached stop-loss (₹{stop_loss_price:,.2f}) must be below entry price (₹{exec_ref_price:,.2f})."
            )
        if take_profit_price is not None and take_profit_price <= exec_ref_price:
            raise RiskCheckError(
                f"Attached take-profit (₹{take_profit_price:,.2f}) must be above entry price (₹{exec_ref_price:,.2f})."
            )

    if side == "BUY":
        # Open position count check
        if not existing_holding and len(holdings) >= settings.MAX_OPEN_POSITIONS:
            raise RiskCheckError(
                f"Maximum open positions limit ({settings.MAX_OPEN_POSITIONS}) reached."
            )

        # Single-stock portfolio exposure check
        holdings_mkt_total = 0.0
        symbol_mkt_val = 0.0
        for h in holdings:
            try:
                q_price = float(quote_lookup(h["symbol"])["latest_price"])
            except Exception:
                q_price = float(h["average_price"])
            val = int(h["quantity"]) * q_price
            holdings_mkt_total += val
            if h["symbol"] == symbol:
                symbol_mkt_val = val

        total_equity = float(user["virtual_balance"]) + holdings_mkt_total
        if total_equity > 0:
            projected_symbol_val = symbol_mkt_val + order_value
            projected_exposure_pct = (projected_symbol_val / total_equity) * 100.0
            if projected_exposure_pct > settings.MAX_POSITION_EXPOSURE_PCT:
                raise RiskCheckError(
                    f"Position exposure risk limit exceeded: {symbol} would reach {projected_exposure_pct:.1f}% "
                    f"of portfolio (max allowed: {settings.MAX_POSITION_EXPOSURE_PCT:.0f}%)."
                )
    elif side == "SELL":
        held_qty = int(existing_holding["quantity"]) if existing_holding else 0
        reserved_sell = compute_reserved_sell_qty(pending_orders, symbol)
        sellable_qty = held_qty - reserved_sell
        if quantity > sellable_qty:
            raise RiskCheckError(
                f"Insufficient holdings for {symbol}. Requested {quantity}, "
                f"held {held_qty}, reserved in pending sell orders {reserved_sell}."
            )
    else:
        raise RiskCheckError(f"Unsupported order side '{side}'.")
