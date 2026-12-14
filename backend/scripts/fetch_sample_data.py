"""Fetch historical NSE/BSE datasets from Yahoo Finance into backend/sample_data/."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import yfinance as yf
from app.config import SAMPLE_DATA_DIR
from app.services.market_data import _clean_yf_dataframe, _fetch_yahoo_chart_fallback

SYMBOLS = [
    "RELIANCE.NS",
    "TCS.NS",
    "INFY.NS",
    "HDFCBANK.NS",
    "SBIN.NS",
    "RELIANCE.BO",
    "TCS.BO",
    "^NSEI",
    "^BSESN",
]


def main() -> None:
    SAMPLE_DATA_DIR.mkdir(parents=True, exist_ok=True)
    for sym in SYMBOLS:
        print(f"Fetching {sym}...")
        try:
            raw = yf.Ticker(sym).history(period="2y", interval="1d", auto_adjust=True)
            df = _clean_yf_dataframe(raw)
            if df.empty:
                df, _ = _fetch_yahoo_chart_fallback(sym, "2y")
            if df.empty:
                print(f"  WARN: No data returned for {sym}")
                continue
            safe_name = sym.replace("^", "INDEX_")
            out_path = SAMPLE_DATA_DIR / f"{safe_name}.csv"
            df.to_csv(out_path, index=False)
            print(f"  Saved {len(df)} bars to {out_path.name}")
        except Exception as exc:
            print(f"  ERROR fetching {sym}: {exc}")


if __name__ == "__main__":
    main()
