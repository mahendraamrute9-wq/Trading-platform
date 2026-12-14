"""Paper trading simulation endpoints (virtual ₹1,00,000 INR only)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from app.config import settings
from app.database import repo
from app.models.schemas import (
    OrderExecutionResponse,
    PaperOrderRequest,
    PortfolioResponse,
    TransactionItem,
)
from app.services.auth_service import get_current_user
from app.services.market_data import MarketDataError
from app.services.paper_trading import (
    PaperTradingError,
    build_portfolio_summary,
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
        )
        portfolio = build_portfolio_summary(repo, current_user["id"])
        return OrderExecutionResponse(
            transaction=TransactionItem(**res["transaction"]),
            portfolio=PortfolioResponse(**portfolio),
            message=res["message"],
        )
    except MarketDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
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
