"""AI Prediction Engine and Walk-Forward Backtesting router."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.config import settings
from app.database import repo
from app.models.schemas import AIPerformanceResponse, PredictionResponse
from app.services.ai_engine import (
    InsufficientDataError,
    evaluate_and_backtest,
    predict_stock,
)
from app.services.auth_service import get_current_user, get_optional_current_user
from app.services.market_data import MarketDataError, normalize_indian_symbol

router = APIRouter(prefix="/api/ai", tags=["ai"])


@router.get("/predict/{symbol}", response_model=PredictionResponse)
def predict(
    symbol: str,
    horizon_days: int = Query(
        default=settings.DEFAULT_PREDICTION_HORIZON_DAYS, ge=1, le=20
    ),
    current_user: Optional[dict] = Depends(get_optional_current_user),
) -> PredictionResponse:
    try:
        result = predict_stock(
            symbol,
            horizon_days=horizon_days,
            user_id=current_user["id"] if current_user else None,
        )
        return PredictionResponse(**result)
    except MarketDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InsufficientDataError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/my-history")
def my_prediction_history(
    limit: int = Query(default=30, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    return repo.get_user_ai_predictions(current_user["id"], limit=limit)


@router.get("/history/{symbol}")
def prediction_history(
    symbol: str,
    limit: int = Query(default=20, ge=1, le=100),
):
    try:
        norm = normalize_indian_symbol(symbol)
    except MarketDataError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return repo.get_ai_prediction_history(norm, limit=limit)


@router.get("/performance/{symbol}", response_model=AIPerformanceResponse)
def performance(
    symbol: str,
    horizon_days: int = Query(
        default=settings.DEFAULT_PREDICTION_HORIZON_DAYS, ge=1, le=20
    ),
    transaction_cost_bps: float = Query(
        default=settings.DEFAULT_BACKTEST_TX_COST_BPS, ge=0.0, le=100.0
    ),
) -> AIPerformanceResponse:
    try:
        result = evaluate_and_backtest(
            symbol=symbol,
            horizon_days=horizon_days,
            transaction_cost_bps=transaction_cost_bps,
        )
        return AIPerformanceResponse(**result)
    except MarketDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InsufficientDataError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/my-history")
def my_prediction_history(
    limit: int = Query(default=30, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    return repo.get_user_ai_predictions(current_user["id"], limit=limit)


@router.get("/history/{symbol}")
def prediction_history(
    symbol: str,
    limit: int = Query(default=20, ge=1, le=100),
):
    try:
        norm = normalize_indian_symbol(symbol)
    except MarketDataError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return repo.get_ai_prediction_history(norm, limit=limit)
