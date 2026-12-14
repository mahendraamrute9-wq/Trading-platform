"""Indian stock market data service (NSE/BSE via Yahoo Finance providers + SQLite cache + sample CSV fallback)."""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote

import pandas as pd
import requests
import yfinance as yf

from app.config import SAMPLE_DATA_DIR, settings
from app.database import repo
from app.services.indicators import compute_indicators

logger = logging.getLogger(__name__)


INDIAN_STOCK_CATALOG: list[dict[str, str]] = [
    {"symbol": "RELIANCE.NS", "name": "Reliance Industries Ltd", "exchange": "NSE", "sector": "Energy & Telecom"},
    {"symbol": "TCS.NS", "name": "Tata Consultancy Services Ltd", "exchange": "NSE", "sector": "IT Services"},
    {"symbol": "INFY.NS", "name": "Infosys Ltd", "exchange": "NSE", "sector": "IT Services"},
    {"symbol": "HDFCBANK.NS", "name": "HDFC Bank Ltd", "exchange": "NSE", "sector": "Banking & Finance"},
    {"symbol": "ICICIBANK.NS", "name": "ICICI Bank Ltd", "exchange": "NSE", "sector": "Banking & Finance"},
    {"symbol": "SBIN.NS", "name": "State Bank of India", "exchange": "NSE", "sector": "Banking & Finance"},
    {"symbol": "BHARTIARTL.NS", "name": "Bharti Airtel Ltd", "exchange": "NSE", "sector": "Telecom"},
    {"symbol": "ITC.NS", "name": "ITC Ltd", "exchange": "NSE", "sector": "Consumer Goods"},
    {"symbol": "LT.NS", "name": "Larsen & Toubro Ltd", "exchange": "NSE", "sector": "Infrastructure"},
    {"symbol": "WIPRO.NS", "name": "Wipro Ltd", "exchange": "NSE", "sector": "IT Services"},
    {"symbol": "HINDUNILVR.NS", "name": "Hindustan Unilever Ltd", "exchange": "NSE", "sector": "Consumer Goods"},
    {"symbol": "AXISBANK.NS", "name": "Axis Bank Ltd", "exchange": "NSE", "sector": "Banking & Finance"},
    {"symbol": "BAJFINANCE.NS", "name": "Bajaj Finance Ltd", "exchange": "NSE", "sector": "Financial Services"},
    {"symbol": "MARUTI.NS", "name": "Maruti Suzuki India Ltd", "exchange": "NSE", "sector": "Automobile"},
    {"symbol": "SUNPHARMA.NS", "name": "Sun Pharmaceutical Industries", "exchange": "NSE", "sector": "Healthcare"},
    {"symbol": "TITAN.NS", "name": "Titan Company Ltd", "exchange": "NSE", "sector": "Consumer Discretionary"},
    {"symbol": "ADANIENT.NS", "name": "Adani Enterprises Ltd", "exchange": "NSE", "sector": "Conglomerate"},
    {"symbol": "KOTAKBANK.NS", "name": "Kotak Mahindra Bank Ltd", "exchange": "NSE", "sector": "Banking & Finance"},
    {"symbol": "ASIANPAINT.NS", "name": "Asian Paints Ltd", "exchange": "NSE", "sector": "Materials"},
    {"symbol": "HCLTECH.NS", "name": "HCL Technologies Ltd", "exchange": "NSE", "sector": "IT Services"},
    # BSE tickers
    {"symbol": "RELIANCE.BO", "name": "Reliance Industries Ltd (BSE)", "exchange": "BSE", "sector": "Energy & Telecom"},
    {"symbol": "TCS.BO", "name": "Tata Consultancy Services Ltd (BSE)", "exchange": "BSE", "sector": "IT Services"},
    {"symbol": "INFY.BO", "name": "Infosys Ltd (BSE)", "exchange": "BSE", "sector": "IT Services"},
    {"symbol": "HDFCBANK.BO", "name": "HDFC Bank Ltd (BSE)", "exchange": "BSE", "sector": "Banking & Finance"},
    {"symbol": "SBIN.BO", "name": "State Bank of India (BSE)", "exchange": "BSE", "sector": "Banking & Finance"},
]

CATALOG_BY_SYMBOL: dict[str, dict[str, str]] = {
    item["symbol"]: item for item in INDIAN_STOCK_CATALOG
}

INDEX_SYMBOLS: list[dict[str, str]] = [
    {"symbol": "^NSEI", "name": "NIFTY 50", "exchange": "NSE", "sector": "Index"},
    {"symbol": "^BSESN", "name": "S&P BSE SENSEX", "exchange": "BSE", "sector": "Index"},
]

PERIOD_TO_DAYS: dict[str, int] = {
    "1mo": 23,
    "3mo": 65,
    "6mo": 130,
    "1y": 252,
    "2y": 504,
    "5y": 1260,
}


class MarketDataError(Exception):
    """Raised when market data for a symbol cannot be resolved."""


def normalize_indian_symbol(symbol: str) -> str:
    clean = symbol.strip().upper()
    if not clean:
        raise MarketDataError("Stock symbol cannot be empty.")
    if clean.startswith("^") or clean.endswith(".NS") or clean.endswith(".BO"):
        return clean
    return f"{clean}.NS"


def infer_metadata(symbol: str, info_dict: Optional[dict[str, Any]] = None) -> dict[str, str]:
    if symbol in CATALOG_BY_SYMBOL:
        return CATALOG_BY_SYMBOL[symbol]
    for idx in INDEX_SYMBOLS:
        if idx["symbol"] == symbol:
            return idx

    exchange = "BSE" if symbol.endswith(".BO") else "NSE"
    name = symbol
    sector = "Indian Equities"
    if info_dict:
        name = info_dict.get("shortName") or info_dict.get("longName") or symbol
        sector = info_dict.get("sector") or sector
    return {"symbol": symbol, "name": str(name), "exchange": exchange, "sector": str(sector)}


def search_stocks(query: str = "", exchange: Optional[str] = None) -> list[dict[str, str]]:
    q = query.strip().lower()
    results: list[dict[str, str]] = []
    for item in INDIAN_STOCK_CATALOG:
        if exchange and item["exchange"].upper() != exchange.upper():
            continue
        if (
            not q
            or q in item["symbol"].lower()
            or q in item["name"].lower()
            or q in item["sector"].lower()
        ):
            results.append(item)
    return results


def _clean_yf_dataframe(raw: pd.DataFrame) -> pd.DataFrame:
    if raw is None or raw.empty:
        return pd.DataFrame()
    df = raw.copy()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [col[0] for col in df.columns]
    df = df.reset_index()
    date_col = "Date" if "Date" in df.columns else df.columns[0]
    df = df.rename(
        columns={
            date_col: "date",
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Volume": "volume",
        }
    )
    required = ["date", "open", "high", "low", "close", "volume"]
    for col in required:
        if col not in df.columns:
            return pd.DataFrame()
    df = df[required].copy()
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["open", "high", "low", "close"])
    df["volume"] = df["volume"].fillna(0.0)
    df = df[df["close"] > 0]
    df = df.drop_duplicates(subset=["date"]).sort_values("date").reset_index(drop=True)
    return df


def _load_sample_csv(symbol: str) -> Optional[pd.DataFrame]:
    safe_name = symbol.replace("^", "INDEX_")
    path: Path = SAMPLE_DATA_DIR / f"{safe_name}.csv"
    if not path.exists():
        return None
    try:
        df = pd.read_csv(path)
        return _clean_yf_dataframe(df)
    except Exception as exc:
        logger.warning("Failed to read sample CSV for %s: %s", symbol, exc)
        return None


def _df_to_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    return df[["date", "open", "high", "low", "close", "volume"]].to_dict(orient="records")


def _records_to_df(records: list[dict[str, Any]]) -> pd.DataFrame:
    if not records:
        return pd.DataFrame()
    df = pd.DataFrame(records)
    return df.sort_values("date").reset_index(drop=True)


def _fetch_yahoo_chart_fallback(
    symbol: str, range_str: str = "5y"
) -> tuple[pd.DataFrame, dict[str, Any], str]:
    """Free Yahoo Finance v8 chart JSON provider across query1/query2 endpoints."""
    hosts = ["query1.finance.yahoo.com", "query2.finance.yahoo.com"]
    for idx, host in enumerate(hosts):
        url = f"https://{host}/v8/finance/chart/{quote(symbol)}?range={range_str}&interval=1d"
        try:
            resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=12)
            if resp.status_code == 429:
                logger.warning("Rate limited (429) on %s for %s", host, symbol)
                time.sleep(0.5 * (idx + 1))
                continue
            if resp.status_code != 200:
                continue
            data = resp.json()
            result_list = data.get("chart", {}).get("result") or []
            if not result_list:
                continue
            res = result_list[0]
            timestamps = res.get("timestamp") or []
            quote_obj = (res.get("indicators", {}).get("quote") or [{}])[0]
            adj_obj = (res.get("indicators", {}).get("adjclose") or [{}])[0]
            if not timestamps or not quote_obj:
                continue

            closes = adj_obj.get("adjclose") or quote_obj.get("close")
            df = pd.DataFrame(
                {
                    "date": pd.to_datetime(timestamps, unit="s", utc=True).strftime("%Y-%m-%d"),
                    "open": quote_obj.get("open"),
                    "high": quote_obj.get("high"),
                    "low": quote_obj.get("low"),
                    "close": closes,
                    "volume": quote_obj.get("volume"),
                }
            )
            for col in ["open", "high", "low", "close", "volume"]:
                df[col] = pd.to_numeric(df[col], errors="coerce")
            df = df.dropna(subset=["open", "high", "low", "close"])
            df["volume"] = df["volume"].fillna(0.0)
            df = df[df["close"] > 0].drop_duplicates(subset=["date"]).sort_values("date").reset_index(drop=True)
            if not df.empty:
                return df, (res.get("meta") or {}), f"Yahoo Chart API ({host})"
        except Exception as exc:
            logger.warning("Yahoo chart endpoint %s failed for %s: %s", host, symbol, exc)
    return pd.DataFrame(), {}, ""


def _classify_cache_freshness(age_seconds: float) -> str:
    if age_seconds <= settings.STALE_CACHE_THRESHOLD_SECONDS:
        return "CACHED"
    return "STALE"


def fetch_historical_ohlcv(
    symbol: str, force_refresh: bool = False
) -> tuple[pd.DataFrame, dict[str, str], str, str, str]:
    """Return (df, meta, data_source, data_notice, fetched_at) for 5y daily bars when available.

    Never fabricates prices. Clearly distinguishes delayed yfinance, SQLite cache, and offline sample CSV.
    """
    norm_symbol = normalize_indian_symbol(symbol)
    now = datetime.now(timezone.utc)
    cached = repo.get_cached_ohlcv(norm_symbol)

    if cached and not force_refresh:
        try:
            fetched_dt = datetime.fromisoformat(cached["fetched_at"])
            age_seconds = max(0.0, (now - fetched_dt).total_seconds())
            if age_seconds <= settings.PRICE_CACHE_TTL_SECONDS:
                records = json.loads(cached["payload_json"])
                meta = json.loads(cached["meta_json"])
                df = _records_to_df(records)
                if not df.empty:
                    secs = int(age_seconds)
                    age_label = f"{secs}s ago" if secs < 60 else f"{secs // 60}m ago"
                    notice = (
                        f"Cached Yahoo Finance data (updated {age_label}; "
                        "subject to ~15 min NSE/BSE exchange delay)."
                    )
                    return df, meta, "sqlite_cache", notice, cached["fetched_at"]
        except Exception as exc:
            logger.warning("Cache parse warning for %s: %s", norm_symbol, exc)

    # Primary Provider: yfinance; Secondary Free Provider: Yahoo Finance v8 Chart Mirror
    try:
        ticker = yf.Ticker(norm_symbol)
        raw_hist = ticker.history(period="5y", interval="1d", auto_adjust=True)
        df = _clean_yf_dataframe(raw_hist)
        chart_meta: dict[str, Any] = {}
        provider_label = "Yahoo Finance (yfinance)"
        if df.empty or len(df) < 2:
            df, chart_meta, fallback_label = _fetch_yahoo_chart_fallback(norm_symbol, "5y")
            if fallback_label:
                provider_label = fallback_label
        if not df.empty and len(df) >= 2:
            info_dict: dict[str, Any] = dict(chart_meta)
            try:
                fast = getattr(ticker, "fast_info", None)
                if fast:
                    info_dict["yearHigh"] = fast.get("year_high")
                    info_dict["yearLow"] = fast.get("year_low")
            except Exception:
                pass
            if norm_symbol not in CATALOG_BY_SYMBOL and norm_symbol not in {
                i["symbol"] for i in INDEX_SYMBOLS
            }:
                try:
                    info_raw = ticker.info or {}
                    info_dict.update(info_raw)
                except Exception:
                    pass

            meta = infer_metadata(norm_symbol, info_dict)
            meta["provider_name"] = provider_label
            fetched_at = now.isoformat()
            repo.save_cached_ohlcv(
                norm_symbol,
                json.dumps(_df_to_records(df)),
                json.dumps(meta),
                fetched_at,
            )
            notice = f"Delayed {provider_label} market data (~15 min exchange delay for NSE/BSE)."
            return df, meta, "yfinance_delayed", notice, fetched_at
    except Exception as exc:
        logger.warning("Market provider fetch failed for %s: %s", norm_symbol, exc)

    # Fallback 1: stale SQLite cache if available
    if cached:
        try:
            records = json.loads(cached["payload_json"])
            meta = json.loads(cached["meta_json"])
            df = _records_to_df(records)
            if not df.empty:
                notice = (
                    f"Stale cached snapshot from {cached['fetched_at'][:19]} UTC "
                    "(market provider temporarily unreachable)."
                )
                return df, meta, "sqlite_cache", notice, cached["fetched_at"]
        except Exception:
            pass

    # Fallback 2: offline sample historical CSV dataset
    sample_df = _load_sample_csv(norm_symbol)
    if sample_df is not None and not sample_df.empty:
        meta = infer_metadata(norm_symbol)
        meta["provider_name"] = "Offline Historical CSV"
        fetched_at = now.isoformat()
        notice = (
            "Offline historical sample dataset (CSV) — shown for testing or when "
            "free market providers are unreachable. Not live prices."
        )
        return sample_df, meta, "sample_historical_csv", notice, fetched_at

    raise MarketDataError(
        f"No market data available for '{norm_symbol}'. Verify the NSE (.NS) or BSE (.BO) ticker symbol."
    )


def compute_freshness_status(data_source: str, fetched_at: str) -> str:
    if data_source == "yfinance_delayed":
        return "DELAYED"
    if data_source == "sample_historical_csv":
        return "HISTORICAL"
    try:
        age = max(0.0, (datetime.now(timezone.utc) - datetime.fromisoformat(fetched_at)).total_seconds())
        return _classify_cache_freshness(age)
    except Exception:
        return "CACHED"


def get_stock_info(symbol: str, force_refresh: bool = False) -> dict[str, Any]:
    df, meta, data_source, data_notice, fetched_at = fetch_historical_ohlcv(
        symbol, force_refresh=force_refresh
    )
    latest = df.iloc[-1]
    prev = df.iloc[-2] if len(df) >= 2 else latest
    latest_close = round(float(latest["close"]), 2)
    prev_close = round(float(prev["close"]), 2)
    change = round(latest_close - prev_close, 2)
    change_pct = round((change / prev_close) * 100.0, 2) if prev_close > 0 else 0.0

    last_252 = df.tail(252)
    freshness = compute_freshness_status(data_source, fetched_at)
    return {
        "symbol": meta["symbol"],
        "name": meta["name"],
        "exchange": meta["exchange"],
        "sector": meta["sector"],
        "currency": "INR",
        "latest_price": latest_close,
        "previous_close": prev_close,
        "change": change,
        "change_percent": change_pct,
        "day_high": round(float(latest["high"]), 2),
        "day_low": round(float(latest["low"]), 2),
        "volume": float(latest["volume"]),
        "high_52w": round(float(last_252["high"].max()), 2),
        "low_52w": round(float(last_252["low"].min()), 2),
        "last_bar_date": str(latest["date"]),
        "fetched_at": fetched_at,
        "data_source": data_source,
        "freshness_status": freshness,
        "provider_name": meta.get("provider_name", "Yahoo Finance"),
        "data_notice": data_notice,
    }


def get_stock_history(symbol: str, period: str = "6mo") -> dict[str, Any]:
    df, meta, data_source, data_notice, fetched_at = fetch_historical_ohlcv(symbol)
    enriched = compute_indicators(df)
    limit = PERIOD_TO_DAYS.get(period, 130)
    sliced = enriched.tail(limit).copy()

    def _opt_float(val: Any) -> Optional[float]:
        if pd.isna(val):
            return None
        return round(float(val), 4)

    bars: list[dict[str, Any]] = []
    for _, row in sliced.iterrows():
        bars.append(
            {
                "time": str(row["date"]),
                "open": round(float(row["open"]), 2),
                "high": round(float(row["high"]), 2),
                "low": round(float(row["low"]), 2),
                "close": round(float(row["close"]), 2),
                "volume": float(row["volume"]),
                "sma_20": _opt_float(row.get("sma_20")),
                "ema_20": _opt_float(row.get("ema_20")),
                "sma_50": _opt_float(row.get("sma_50")),
                "rsi_14": _opt_float(row.get("rsi_14")),
                "macd": _opt_float(row.get("macd")),
                "macd_signal": _opt_float(row.get("macd_signal")),
                "macd_hist": _opt_float(row.get("macd_hist")),
            }
        )

    freshness = compute_freshness_status(data_source, fetched_at)
    return {
        "symbol": meta["symbol"],
        "name": meta["name"],
        "exchange": meta["exchange"],
        "period": period,
        "bars": bars,
        "fetched_at": fetched_at,
        "data_source": data_source,
        "freshness_status": freshness,
        "provider_name": meta.get("provider_name", "Yahoo Finance"),
        "data_notice": data_notice,
    }
