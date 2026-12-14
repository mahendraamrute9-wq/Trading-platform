"""Strictly causal (look-ahead-free) technical indicators for OHLCV DataFrames."""

from __future__ import annotations

import numpy as np
import pandas as pd

FEATURE_METADATA: list[tuple[str, str]] = [
    ("rsi_14", "RSI (14)"),
    ("macd_hist", "MACD Histogram (12,26,9)"),
    ("macd", "MACD Line"),
    ("price_vs_sma20", "Price vs SMA(20) %"),
    ("price_vs_ema20", "Price vs EMA(20) %"),
    ("price_vs_sma50", "Price vs SMA(50) %"),
    ("ema12_vs_ema26", "EMA(12) vs EMA(26) %"),
    ("return_1d", "1-Day Return %"),
    ("return_5d", "5-Day Return %"),
    ("return_10d", "10-Day Return %"),
    ("volatility_10d", "10-Day Volatility %"),
    ("volatility_20d", "20-Day Volatility %"),
    ("volume_ratio_20", "Volume / 20D Avg"),
    ("bb_position", "Bollinger Band Position"),
]

FEATURE_COLUMNS: list[str] = [col for col, _ in FEATURE_METADATA]
FEATURE_LABELS: dict[str, str] = dict(FEATURE_METADATA)


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Compute backward-looking technical indicators on a chronologically sorted OHLCV DataFrame.

    Every indicator at index t uses ONLY observations <= t to prevent look-ahead bias.
    """
    if df.empty:
        return df.copy()

    out = df.copy()
    out = out.sort_values("date").reset_index(drop=True)

    close = out["close"].astype(float)
    volume = out["volume"].astype(float)

    # Moving averages
    out["sma_20"] = close.rolling(window=20, min_periods=20).mean()
    out["sma_50"] = close.rolling(window=50, min_periods=50).mean()
    out["ema_12"] = close.ewm(span=12, adjust=False, min_periods=12).mean()
    out["ema_20"] = close.ewm(span=20, adjust=False, min_periods=20).mean()
    out["ema_26"] = close.ewm(span=26, adjust=False, min_periods=26).mean()

    # Wilder's RSI (14)
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / 14.0, adjust=False, min_periods=14).mean()
    avg_loss = loss.ewm(alpha=1.0 / 14.0, adjust=False, min_periods=14).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    # When avg_loss == 0 and avg_gain > 0, RSI is 100; when both 0, 50
    rsi = rsi.where(~((avg_loss == 0.0) & (avg_gain > 0.0)), 100.0)
    rsi = rsi.where(~((avg_loss == 0.0) & (avg_gain == 0.0)), 50.0)
    out["rsi_14"] = rsi

    # MACD (12, 26, 9)
    out["macd"] = out["ema_12"] - out["ema_26"]
    out["macd_signal"] = out["macd"].ewm(span=9, adjust=False, min_periods=9).mean()
    out["macd_hist"] = out["macd"] - out["macd_signal"]

    # Relative distances & momentum features (all strictly backward-looking)
    out["price_vs_sma20"] = ((close - out["sma_20"]) / out["sma_20"]) * 100.0
    out["price_vs_ema20"] = ((close - out["ema_20"]) / out["ema_20"]) * 100.0
    out["price_vs_sma50"] = ((close - out["sma_50"]) / out["sma_50"]) * 100.0
    out["ema12_vs_ema26"] = ((out["ema_12"] - out["ema_26"]) / out["ema_26"]) * 100.0

    out["return_1d"] = close.pct_change(1) * 100.0
    out["return_5d"] = close.pct_change(5) * 100.0
    out["return_10d"] = close.pct_change(10) * 100.0
    out["volatility_10d"] = close.pct_change(1).rolling(10, min_periods=10).std() * 100.0
    out["volatility_20d"] = close.pct_change(1).rolling(20, min_periods=20).std() * 100.0

    vol_sma_20 = volume.rolling(window=20, min_periods=20).mean().replace(0.0, np.nan)
    out["volume_ratio_20"] = (volume / vol_sma_20).fillna(1.0)

    # Bollinger Band position (0 = lower band, 1 = upper band)
    bb_std = close.rolling(window=20, min_periods=20).std()
    bb_upper = out["sma_20"] + 2.0 * bb_std
    bb_lower = out["sma_20"] - 2.0 * bb_std
    bb_width = (bb_upper - bb_lower).replace(0.0, np.nan)
    out["bb_position"] = ((close - bb_lower) / bb_width).clip(-0.5, 1.5)

    return out
