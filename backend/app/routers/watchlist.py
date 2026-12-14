"""User watchlist router with latest available prices and AI analysis summary."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.database import repo
from app.models.schemas import WatchlistAddRequest, WatchlistItemResponse
from app.services.ai_engine import InsufficientDataError, predict_stock
from app.services.auth_service import get_current_user
from app.services.market_data import MarketDataError, get_stock_info, normalize_indian_symbol

router = APIRouter(prefix="/api/watchlist", tags=["watchlist"])


def _build_watchlist_items(user_id: int) -> list[WatchlistItemResponse]:
    symbols = repo.get_watchlist(user_id)
    items: list[WatchlistItemResponse] = []
    for sym in symbols:
        try:
            info = get_stock_info(sym)
        except MarketDataError:
            continue

        ai_signal = None
        ai_confidence = None
        horizon = 5
        try:
            pred = predict_stock(sym, horizon_days=horizon)
            ai_signal = pred["signal"]
            ai_confidence = pred["confidence"]
        except (MarketDataError, InsufficientDataError):
            pass

        items.append(
            WatchlistItemResponse(
                symbol=info["symbol"],
                name=info["name"],
                exchange=info["exchange"],
                sector=info["sector"],
                latest_price=info["latest_price"],
                previous_close=info["previous_close"],
                change=info["change"],
                change_percent=info["change_percent"],
                last_bar_date=info["last_bar_date"],
                fetched_at=info.get("fetched_at"),
                data_source=info["data_source"],
                freshness_status=info.get("freshness_status", "DELAYED"),
                data_notice=info["data_notice"],
                ai_signal=ai_signal,
                ai_confidence=ai_confidence,
                horizon_days=horizon,
            )
        )
    return items


@router.get("", response_model=list[WatchlistItemResponse])
def get_watchlist(current_user: dict = Depends(get_current_user)) -> list[WatchlistItemResponse]:
    return _build_watchlist_items(current_user["id"])


@router.post("", response_model=list[WatchlistItemResponse], status_code=status.HTTP_201_CREATED)
def add_watchlist_symbol(
    payload: WatchlistAddRequest,
    current_user: dict = Depends(get_current_user),
) -> list[WatchlistItemResponse]:
    try:
        norm = normalize_indian_symbol(payload.symbol)
        # Validate symbol exists before adding
        get_stock_info(norm)
    except MarketDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    repo.add_to_watchlist(current_user["id"], norm)
    return _build_watchlist_items(current_user["id"])


@router.delete("/{symbol}", response_model=list[WatchlistItemResponse])
def delete_watchlist_symbol(
    symbol: str,
    current_user: dict = Depends(get_current_user),
) -> list[WatchlistItemResponse]:
    try:
        norm = normalize_indian_symbol(symbol)
    except MarketDataError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    repo.remove_from_watchlist(current_user["id"], norm)
    return _build_watchlist_items(current_user["id"])
