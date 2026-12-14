"""Paper trading simulation endpoints (virtual ₹1,00,000 INR only)."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.config import settings
from app.database import repo
from app.models.schemas import (
    CancelOrderResponse,
    OrderExecutionResponse,
    OrderItem,
    PaperOrderRequest,
    PortfolioResponse,
    TransactionItem,
)
from app.services.auth_service import get_current_user
from app.services.market_data import MarketDataError
from app.services.paper_trading import (
    PaperTradingError,
    build_portfolio_summary,
    cancel_paper_order,
    execute_paper_order,
)

router = APIRouter(prefix="/api/trading", tags=["trading"])


@router.get("/portfolio", response_model=PortfolioResponse)
def get_portfolio(current_user: dict = Depends(get_current_user)) -> PortfolioResponse:
    try:
        summary = build_portfolio_summary(repo, current_user["id"])
        return PortfolioResponse(**summary)
    except (PaperTradingError, MarketDataError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/order", response_model=OrderExecutionResponse)
def place_paper_order(
    payload: PaperOrderRequest,
    current_user: dict = Depends(get_current_user),
) -> OrderExecutionResponse:
    try:
        res = execute_paper_order(
            repo=repo,
            user_id=current_user["id"],
            symbol=payload.symbol,
            side=payload.side,
            quantity=payload.quantity,
            order_type=payload.order_type,
            limit_price=payload.limit_price,
            stop_loss_price=payload.stop_loss_price,
            take_profit_price=payload.take_profit_price,
        )
        portfolio = build_portfolio_summary(repo, current_user["id"])
        return OrderExecutionResponse(
            order=OrderItem(**res["order"]),
            transaction=TransactionItem(**res["transaction"]) if res.get("transaction") else None,
            portfolio=PortfolioResponse(**portfolio),
            message=res["message"],
        )
    except MarketDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PaperTradingError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/orders", response_model=list[OrderItem])
def list_orders(
    status: Optional[str] = Query(default=None, pattern="^(PENDING|FILLED|CANCELLED|REJECTED)$"),
    limit: int = Query(default=100, ge=1, le=500),
    current_user: dict = Depends(get_current_user),
) -> list[OrderItem]:
    rows = repo.get_orders(current_user["id"], status=status, limit=limit)
    return [OrderItem(**r) for r in rows]


@router.post("/orders/{order_id}/cancel", response_model=CancelOrderResponse)
def cancel_order(
    order_id: int,
    current_user: dict = Depends(get_current_user),
) -> CancelOrderResponse:
    try:
        res = cancel_paper_order(repo, current_user["id"], order_id)
        portfolio = build_portfolio_summary(repo, current_user["id"])
        return CancelOrderResponse(
            order=OrderItem(**res["order"]),
            portfolio=PortfolioResponse(**portfolio),
            message=res["message"],
        )
    except PaperTradingError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/transactions", response_model=list[TransactionItem])
def list_transactions(
    limit: int = Query(default=100, ge=1, le=500),
    current_user: dict = Depends(get_current_user),
) -> list[TransactionItem]:
    rows = repo.get_transactions(current_user["id"], limit=limit)
    return [TransactionItem(**r) for r in rows]


@router.post("/reset", response_model=PortfolioResponse)
def reset_paper_account(current_user: dict = Depends(get_current_user)) -> PortfolioResponse:
    repo.reset_user_paper_account(current_user["id"], settings.INITIAL_VIRTUAL_BALANCE)
    summary = build_portfolio_summary(repo, current_user["id"])
    return PortfolioResponse(**summary)
