"""Indian stock market search, overview, quote, and historical OHLCV endpoints."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.models.schemas import StockHistoryResponse, StockInfo, StockSearchItem
from app.services.market_data import (
    INDEX_SYMBOLS,
    MarketDataError,
    get_stock_history,
    get_stock_info,
    search_stocks,
)

router = APIRouter(prefix="/api/stocks", tags=["stocks"])


@router.get("/search", response_model=list[StockSearchItem])
def search_indian_stocks(
    q: str = Query(default="", description="Search symbol, company name, or sector"),
    exchange: Optional[str] = Query(default=None, description="Filter by NSE or BSE"),
) -> list[StockSearchItem]:
    items = search_stocks(query=q, exchange=exchange)
    return [StockSearchItem(**item) for item in items]


@router.get("/overview", response_model=list[StockInfo])
def market_overview() -> list[StockInfo]:
    """Return latest available data for Indian benchmark indices and top NSE/BSE stocks."""
    overview_symbols = [
        "^NSEI",
        "^BSESN",
        "RELIANCE.NS",
        "TCS.NS",
        "INFY.NS",
        "HDFCBANK.NS",
        "SBIN.NS",
        "RELIANCE.BO",
    ]
    results: list[StockInfo] = []
    for sym in overview_symbols:
        try:
            info = get_stock_info(sym)
            results.append(StockInfo(**info))
        except MarketDataError:
            continue
    return results


@router.get("/{symbol}", response_model=StockInfo)
def stock_detail(
    symbol: str,
    refresh: bool = Query(default=False, description="Force refresh from Yahoo Finance"),
) -> StockInfo:
    try:
        info = get_stock_info(symbol, force_refresh=refresh)
        return StockInfo(**info)
    except MarketDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{symbol}/history", response_model=StockHistoryResponse)
def stock_history(
    symbol: str,
    period: str = Query(default="6mo", pattern="^(1mo|3mo|6mo|1y|2y|5y)$"),
) -> StockHistoryResponse:
    try:
        history = get_stock_history(symbol, period=period)
        return StockHistoryResponse(**history)
    except MarketDataError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
