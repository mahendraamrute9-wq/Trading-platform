"""Tests for causal technical indicators, zero look-ahead bias, and backtesting."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.services.ai_engine import (
    evaluate_and_backtest_from_df,
    generate_prediction_from_df,
    prepare_supervised_dataset,
)
from app.services.indicators import FEATURE_COLUMNS, compute_indicators


def _make_sample_ohlcv(n_bars: int = 320, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2025-01-01", periods=n_bars).strftime("%Y-%m-%d")
    returns = rng.normal(loc=0.0005, scale=0.014, size=n_bars)
    close = 1500.0 * np.exp(np.cumsum(returns))
    open_p = np.roll(close, 1)
    open_p[0] = close[0]
    high = np.maximum(open_p, close) * (1.0 + rng.uniform(0.001, 0.012, size=n_bars))
    low = np.minimum(open_p, close) * (1.0 - rng.uniform(0.001, 0.012, size=n_bars))
    volume = rng.integers(500_000, 3_500_000, size=n_bars).astype(float)
    return pd.DataFrame(
        {
            "date": dates,
            "open": open_p,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
        }
    )


def test_indicators_have_zero_lookahead_bias() -> None:
    full_df = _make_sample_ohlcv(260)
    cutoff = 180
    truncated_df = full_df.iloc[:cutoff].copy()

    # Corrupt future bars wildly to prove earlier rows are unaffected
    perturbed_full = full_df.copy()
    perturbed_full.loc[cutoff:, "close"] *= 5.0
    perturbed_full.loc[cutoff:, "volume"] *= 20.0

    ind_trunc = compute_indicators(truncated_df)
    ind_perturbed = compute_indicators(perturbed_full)

    for col in FEATURE_COLUMNS:
        v1 = ind_trunc.iloc[-1][col]
        v2 = ind_perturbed.iloc[cutoff - 1][col]
        if pd.isna(v1) and pd.isna(v2):
            continue
        assert v1 == pytest.approx(v2, rel=1e-9, abs=1e-9), f"Look-ahead leak in {col}"


def test_target_is_unlabelled_for_latest_horizon_bars() -> None:
    df = _make_sample_ohlcv(200)
    horizon = 5
    enriched, _ = prepare_supervised_dataset(df, horizon_days=horizon)
    assert enriched["target"].iloc[-horizon:].isna().all()
    assert enriched["target"].iloc[:-horizon].notna().all()


def test_prediction_and_backtest_with_transaction_costs() -> None:
    df = _make_sample_ohlcv(340, seed=21)
    meta = {
        "symbol": "RELIANCE.NS",
        "name": "Reliance Industries Ltd",
        "exchange": "NSE",
        "sector": "Energy & Telecom",
    }

    pred = generate_prediction_from_df(
        df=df,
        meta=meta,
        data_source="sample_historical_csv",
        data_notice="Offline sample CSV for test",
        horizon_days=5,
    )
    assert pred["signal"] in {"BUY", "SELL", "HOLD"}
    assert 0.0 <= pred["confidence"] <= 100.0
    assert pred["prob_up"] + pred["prob_down"] == pytest.approx(100.0, abs=0.1)
    assert pred["lookahead_bias_free"] is True
    assert len(pred["reasons"]) >= 3
    assert "EXPERIMENTAL" in pred["disclaimer"]

    bt_zero = evaluate_and_backtest_from_df(
        df=df,
        meta=meta,
        data_source="sample_historical_csv",
        data_notice="Offline sample CSV for test",
        horizon_days=5,
        transaction_cost_bps=0.0,
    )
    bt_cost = evaluate_and_backtest_from_df(
        df=df,
        meta=meta,
        data_source="sample_historical_csv",
        data_notice="Offline sample CSV for test",
        horizon_days=5,
        transaction_cost_bps=25.0,
    )

    cm = bt_cost["confusion_matrix"]
    assert cm["true_up"] + cm["true_down"] + cm["false_up"] + cm["false_down"] == bt_cost["evaluated_predictions"]
    assert len(bt_cost["equity_curve"]) == bt_cost["evaluated_predictions"]

    if bt_cost["backtest"]["total_trades"] > 0:
        assert bt_cost["backtest"]["total_transaction_costs"] > 0.0
        assert bt_cost["backtest"]["final_strategy_equity"] <= bt_zero["backtest"]["final_strategy_equity"]
