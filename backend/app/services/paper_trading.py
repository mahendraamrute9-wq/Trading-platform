"""Paper trading simulation service (virtual ₹1,00,000 INR only, never real money)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Optional

from app.brokers import paper_broker
from app.config import settings
from app.database.base import DatabaseRepository, UserId
from app.services.market_data import get_stock_info, normalize_indian_symbol
from app.services.risk_manager import (
    RiskCheckError,
    compute_reserved_buy_funds,
    validate_order_risk,
)


class PaperTradingError(Exception):
    """Raised on invalid paper trading order (e.g. insufficient virtual cash or holdings)."""


def _fill_order_record(
    repo: DatabaseRepository,
    user: dict[str, Any],
    order: dict[str, Any],
    exec_price: float,
    data_source: str,
    stop_loss_price: Optional[float] = None,
    take_profit_price: Optional[float] = None,
) -> dict[str, Any]:
    user_id = user["id"]
    symbol = order["symbol"]
    side = order["side"]
    quantity = int(order["quantity"])
    order_id = int(order["id"])

    total_value = round(exec_price * quantity, 2)
    virtual_balance = float(user["virtual_balance"])
    cumulative_realised_pnl = float(user["realised_pnl"])
    existing = repo.get_holding(user_id, symbol)

    if side == "BUY":
        if total_value > virtual_balance + 1e-6:
            repo.update_order_status(
                order_id,
                "REJECTED",
                rejection_reason=f"Insufficient virtual balance (₹{virtual_balance:,.2f}) at fill time.",
            )
            raise PaperTradingError(
                f"Insufficient virtual balance. Order costs ₹{total_value:,.2f}, "
                f"available balance is ₹{virtual_balance:,.2f}."
            )
        old_qty = int(existing["quantity"]) if existing else 0
        old_avg = float(existing["average_price"]) if existing else 0.0
        new_qty = old_qty + quantity
        new_avg = round(((old_qty * old_avg) + (quantity * exec_price)) / new_qty, 4)

        new_balance = round(virtual_balance - total_value, 2)
        repo.upsert_holding(
            user_id,
            symbol,
            new_qty,
            new_avg,
            stop_loss_price=stop_loss_price,
            take_profit_price=take_profit_price,
        )
        repo.update_user_balances(user_id, new_balance, cumulative_realised_pnl)
        updated_order = repo.update_order_status(order_id, "FILLED", executed_price=exec_price)
        tx = repo.add_transaction(
            user_id=user_id,
            order_id=order_id,
            symbol=symbol,
            side="BUY",
            quantity=quantity,
            price=exec_price,
            total_value=total_value,
            realised_pnl=0.0,
            data_source=data_source,
        )
        msg = (
            f"Simulated {order['order_type']} BUY filled: {quantity} shares of {symbol} "
            f"at ₹{exec_price:,.2f}."
        )
        return {"order": updated_order, "transaction": tx, "message": msg}

    # SELL
    if not existing or int(existing["quantity"]) < quantity:
        held = int(existing["quantity"]) if existing else 0
        repo.update_order_status(
            order_id,
            "REJECTED",
            rejection_reason=f"Insufficient holdings ({held} held, {quantity} requested).",
        )
        raise PaperTradingError(
            f"Insufficient holdings to sell {quantity} shares of {symbol} (currently held: {held})."
        )
    old_qty = int(existing["quantity"])
    avg_cost = float(existing["average_price"])
    new_qty = old_qty - quantity

    realised_pnl_trade = round((exec_price - avg_cost) * quantity, 2)
    new_cumulative_realised = round(cumulative_realised_pnl + realised_pnl_trade, 2)
    new_balance = round(virtual_balance + total_value, 2)

    repo.upsert_holding(user_id, symbol, new_qty, avg_cost)
    repo.update_user_balances(user_id, new_balance, new_cumulative_realised)
    updated_order = repo.update_order_status(order_id, "FILLED", executed_price=exec_price)
    tx = repo.add_transaction(
        user_id=user_id,
        order_id=order_id,
        symbol=symbol,
        side="SELL",
        quantity=quantity,
        price=exec_price,
        total_value=total_value,
        realised_pnl=realised_pnl_trade,
        data_source=data_source,
    )
    msg = (
        f"Simulated {order['order_type']} SELL filled: {quantity} shares of {symbol} "
        f"at ₹{exec_price:,.2f} (Realised P&L: ₹{realised_pnl_trade:+,.2f})."
    )
    return {"order": updated_order, "transaction": tx, "message": msg}


def _should_trigger_order(order: dict[str, Any], latest_price: float) -> bool:
    otype = order["order_type"]
    side = order["side"]
    if otype == "MARKET":
        return True
    if otype == "LIMIT":
        lp = float(order["limit_price"])
        return latest_price <= lp if side == "BUY" else latest_price >= lp
    if otype == "STOP_LOSS" and side == "SELL":
        sl = float(order["stop_loss_price"])
        return latest_price <= sl
    if otype == "TAKE_PROFIT" and side == "SELL":
        tp = float(order["take_profit_price"])
        return latest_price >= tp
    return False


def execute_paper_order(
    repo: DatabaseRepository,
    user_id: UserId,
    symbol: str,
    side: str,
    quantity: int,
    order_type: str = "MARKET",
    limit_price: Optional[float] = None,
    stop_loss_price: Optional[float] = None,
    take_profit_price: Optional[float] = None,
    quote_lookup: Optional[Callable[[str], dict[str, Any]]] = None,
) -> dict[str, Any]:
    """Place a simulated paper trading order (MARKET, LIMIT, STOP_LOSS, or TAKE_PROFIT).

    Validates backend risk limits, tracks virtual funds, and never executes real orders.
    """
    lookup = quote_lookup or get_stock_info
    norm_symbol = normalize_indian_symbol(symbol)
    user = repo.get_user_by_id(user_id)
    if not user:
        raise PaperTradingError("User account not found.")

    quote = lookup(norm_symbol)
    latest_price = round(float(quote["latest_price"]), 2)
    if latest_price <= 0:
        raise PaperTradingError(f"Invalid latest price for {norm_symbol}.")

    try:
        validate_order_risk(
            repo=repo,
            user=user,
            symbol=norm_symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            latest_price=latest_price,
            limit_price=limit_price,
            stop_loss_price=stop_loss_price,
            take_profit_price=take_profit_price,
            quote_lookup=lookup,
        )
    except RiskCheckError as exc:
        raise PaperTradingError(str(exc)) from exc

    paper_broker.place_order(
        symbol=norm_symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
    )

    order = repo.create_order(
        user_id=user_id,
        symbol=norm_symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
        limit_price=round(limit_price, 2) if limit_price is not None else None,
        stop_loss_price=round(stop_loss_price, 2) if stop_loss_price is not None else None,
        take_profit_price=round(take_profit_price, 2) if take_profit_price is not None else None,
        executed_price=None,
        status="PENDING",
        data_source=quote["data_source"],
    )

    if _should_trigger_order(order, latest_price):
        return _fill_order_record(
            repo=repo,
            user=user,
            order=order,
            exec_price=latest_price,
            data_source=quote["data_source"],
            stop_loss_price=round(stop_loss_price, 2) if side == "BUY" and stop_loss_price else None,
            take_profit_price=round(take_profit_price, 2) if side == "BUY" and take_profit_price else None,
        )

    trigger_val = limit_price or stop_loss_price or take_profit_price
    return {
        "order": order,
        "transaction": None,
        "message": (
            f"Simulated {order_type} {side} order placed (PENDING): {quantity} shares of {norm_symbol} "
            f"at trigger ₹{trigger_val:,.2f}. Will execute when market data meets trigger."
        ),
    }


def cancel_paper_order(
    repo: DatabaseRepository, user_id: UserId, order_id: int
) -> dict[str, Any]:
    order = repo.get_order_by_id(order_id)
    if not order or str(order["user_id"]) != str(user_id):
        raise PaperTradingError("Order not found for this account.")
    if order["status"] != "PENDING":
        raise PaperTradingError(f"Only PENDING orders can be cancelled (current status: {order['status']}).")

    paper_broker.cancel_order(str(order_id))
    updated = repo.update_order_status(order_id, "CANCELLED")
    return {
        "order": updated,
        "message": f"Cancelled pending {order['order_type']} {order['side']} order #{order_id} for {order['symbol']}.",
    }


def evaluate_pending_orders_and_triggers(
    repo: DatabaseRepository,
    symbol: str,
    quote: dict[str, Any],
) -> list[dict[str, Any]]:
    """Check pending LIMIT/STOP_LOSS/TAKE_PROFIT orders and holding SL/TP against latest price."""
    latest_price = round(float(quote["latest_price"]), 2)
    data_source = quote["data_source"]
    events: list[dict[str, Any]] = []

    # 1. Pending explicit orders
    for order in repo.get_pending_orders(symbol=symbol):
        if not _should_trigger_order(order, latest_price):
            continue
        user = repo.get_user_by_id(order["user_id"])
        if not user:
            continue
        try:
            res = _fill_order_record(
                repo=repo,
                user=user,
                order=order,
                exec_price=latest_price,
                data_source=data_source,
                stop_loss_price=order.get("stop_loss_price") if order["side"] == "BUY" else None,
                take_profit_price=order.get("take_profit_price") if order["side"] == "BUY" else None,
            )
            events.append({"user_id": user["id"], "symbol": symbol, "message": res["message"]})
        except PaperTradingError as exc:
            events.append({"user_id": user["id"], "symbol": symbol, "message": f"Order #{order['id']} rejected: {exc}"})

    # 2. Holding-level attached Stop-Loss / Take-Profit triggers
    for h in repo.get_holdings_with_triggers(symbol=symbol):
        qty = int(h["quantity"])
        if qty <= 0:
            continue
        sl = h.get("stop_loss_price")
        tp = h.get("take_profit_price")
        trigger_type = None
        if sl is not None and latest_price <= float(sl):
            trigger_type = "STOP_LOSS"
        elif tp is not None and latest_price >= float(tp):
            trigger_type = "TAKE_PROFIT"
        if not trigger_type:
            continue

        user = repo.get_user_by_id(h["user_id"])
        if not user:
            continue
        order = repo.create_order(
            user_id=user["id"],
            symbol=symbol,
            side="SELL",
            order_type=trigger_type,
            quantity=qty,
            limit_price=None,
            stop_loss_price=float(sl) if trigger_type == "STOP_LOSS" else None,
            take_profit_price=float(tp) if trigger_type == "TAKE_PROFIT" else None,
            executed_price=None,
            status="PENDING",
            data_source=data_source,
        )
        try:
            res = _fill_order_record(
                repo=repo,
                user=user,
                order=order,
                exec_price=latest_price,
                data_source=data_source,
            )
            events.append({"user_id": user["id"], "symbol": symbol, "message": res["message"]})
        except PaperTradingError:
            pass

    return events


def build_portfolio_summary(
    repo: DatabaseRepository,
    user_id: UserId,
    quote_lookup: Optional[Callable[[str], dict[str, Any]]] = None,
) -> dict[str, Any]:
    lookup = quote_lookup or get_stock_info
    user = repo.get_user_by_id(user_id)
    if not user:
        raise PaperTradingError("User account not found.")

    virtual_balance = round(float(user["virtual_balance"]), 2)
    realised_pnl = round(float(user["realised_pnl"]), 2)
    raw_holdings = repo.get_holdings(user_id)
    raw_orders = repo.get_orders(user_id, limit=100)
    raw_transactions = repo.get_transactions(user_id, limit=100)

    pending_orders = [o for o in raw_orders if o["status"] == "PENDING"]
    reserved_funds = compute_reserved_buy_funds(pending_orders)
    available_funds = round(max(0.0, virtual_balance - reserved_funds), 2)

    holdings_out: list[dict[str, Any]] = []
    invested_value = 0.0
    holdings_market_value = 0.0
    unrealised_pnl = 0.0
    holdings_daily_pnl = 0.0
    latest_update_ts: Optional[str] = None

    for h in raw_holdings:
        sym = h["symbol"]
        qty = int(h["quantity"])
        avg_price = float(h["average_price"])
        quote = lookup(sym)
        latest_price = float(quote["latest_price"])
        prev_close = float(quote["previous_close"])

        fetched_at = quote.get("fetched_at")
        if fetched_at and (latest_update_ts is None or fetched_at > latest_update_ts):
            latest_update_ts = fetched_at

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
                "stop_loss_price": h.get("stop_loss_price"),
                "take_profit_price": h.get("take_profit_price"),
                "data_source": quote["data_source"],
                "freshness_status": quote.get("freshness_status", "DELAYED"),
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
    total_pnl = round(unrealised_pnl + realised_pnl, 2)
    exposure_pct = (
        round((holdings_market_value / total_portfolio_value) * 100.0, 2)
        if total_portfolio_value > 0
        else 0.0
    )

    return {
        "trading_mode": settings.TRADING_MODE,
        "live_trading_enabled": settings.LIVE_TRADING_ENABLED,
        "virtual_balance": virtual_balance,
        "available_funds": available_funds,
        "reserved_funds": reserved_funds,
        "invested_value": round(invested_value, 2),
        "holdings_market_value": round(holdings_market_value, 2),
        "total_portfolio_value": total_portfolio_value,
        "unrealised_pnl": round(unrealised_pnl, 2),
        "realised_pnl": realised_pnl,
        "total_pnl": total_pnl,
        "daily_simulated_pnl": daily_simulated_pnl,
        "total_return_pct": total_return_pct,
        "portfolio_exposure_pct": exposure_pct,
        "last_market_update": latest_update_ts,
        "risk_limits": {
            "max_order_value_inr": settings.MAX_ORDER_VALUE_INR,
            "max_order_quantity": settings.MAX_ORDER_QUANTITY,
            "max_position_exposure_pct": settings.MAX_POSITION_EXPOSURE_PCT,
            "max_open_positions": settings.MAX_OPEN_POSITIONS,
        },
        "holdings": holdings_out,
        "orders": raw_orders,
        "transactions": raw_transactions,
    }
