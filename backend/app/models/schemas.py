"""Pydantic schemas for TradeMind AI API requests and responses."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator


# --- Auth ---
class UserRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=80)
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("Enter a valid email address.")
        return v


class UserLoginRequest(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class UserResponse(BaseModel):
    id: int
    full_name: str
    email: str
    virtual_balance: float
    realised_pnl: float
    created_at: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# --- Market Data ---
DataSourceType = Literal["yfinance_delayed", "sqlite_cache", "sample_historical_csv"]


class OHLCVBar(BaseModel):
    time: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    sma_20: Optional[float] = None
    ema_20: Optional[float] = None
    sma_50: Optional[float] = None
    rsi_14: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_hist: Optional[float] = None


class StockInfo(BaseModel):
    symbol: str
    name: str
    exchange: str
    sector: str
    currency: str = "INR"
    latest_price: float
    previous_close: float
    change: float
    change_percent: float
    day_high: Optional[float] = None
    day_low: Optional[float] = None
    volume: Optional[float] = None
    high_52w: Optional[float] = None
    low_52w: Optional[float] = None
    last_bar_date: str
    fetched_at: str
    data_source: DataSourceType
    data_notice: str


class StockHistoryResponse(BaseModel):
    symbol: str
    name: str
    exchange: str
    period: str
    bars: list[OHLCVBar]
    fetched_at: str
    data_source: DataSourceType
    data_notice: str


class StockSearchItem(BaseModel):
    symbol: str
    name: str
    exchange: str
    sector: str


# --- AI Prediction & Backtesting ---
class FeatureImportanceItem(BaseModel):
    feature: str
    label: str
    importance: float
    current_value: float


class PredictionResponse(BaseModel):
    symbol: str
    name: str
    exchange: str
    signal: Literal["BUY", "SELL", "HOLD"]
    predicted_direction: Literal["UP", "DOWN", "NEUTRAL"]
    confidence: float
    prob_up: float
    prob_down: float
    horizon_days: int
    latest_close: float
    as_of_date: str
    indicators: dict[str, Optional[float]]
    reasons: list[str]
    top_features: list[FeatureImportanceItem]
    training_samples: int
    model_name: str = "RandomForestClassifier (scikit-learn)"
    lookahead_bias_free: bool = True
    disclaimer: str
    data_source: DataSourceType
    data_notice: str


class HistoricalPredictionRecord(BaseModel):
    date: str
    signal: Literal["BUY", "SELL", "HOLD"]
    predicted_direction: Literal["UP", "DOWN"]
    actual_direction: Literal["UP", "DOWN"]
    correct: bool
    prob_up: float
    entry_close: float
    exit_close: float
    actual_return_pct: float


class EquityPoint(BaseModel):
    time: str
    strategy_equity: float
    benchmark_equity: float


class BacktestSummary(BaseModel):
    initial_capital: float
    final_strategy_equity: float
    final_benchmark_equity: float
    strategy_return_pct: float
    benchmark_return_pct: float
    net_profit: float
    total_trades: int
    win_rate_pct: float
    max_drawdown_pct: float
    sharpe_ratio: float
    transaction_cost_bps: float
    total_transaction_costs: float


class AIPerformanceResponse(BaseModel):
    symbol: str
    name: str
    horizon_days: int
    evaluated_predictions: int
    correct_predictions: int
    incorrect_predictions: int
    accuracy_pct: float
    precision_pct: float
    recall_pct: float
    f1_pct: float
    roc_auc: Optional[float]
    confusion_matrix: dict[str, int]
    recent_predictions: list[HistoricalPredictionRecord]
    backtest: BacktestSummary
    equity_curve: list[EquityPoint]
    disclaimer: str
    data_source: DataSourceType
    data_notice: str


# --- Paper Trading ---
class PaperOrderRequest(BaseModel):
    symbol: str
    side: Literal["BUY", "SELL"]
    quantity: int = Field(..., gt=0, le=1_000_000)

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, v: str) -> str:
        return v.strip().upper()


class HoldingItem(BaseModel):
    symbol: str
    name: str
    exchange: str
    quantity: int
    average_price: float
    latest_price: float
    previous_close: float
    market_value: float
    invested_value: float
    unrealised_pnl: float
    unrealised_pnl_pct: float
    daily_pnl: float
    data_source: DataSourceType
    last_bar_date: str


class TransactionItem(BaseModel):
    id: int
    symbol: str
    side: Literal["BUY", "SELL"]
    quantity: int
    price: float
    total_value: float
    realised_pnl: float
    data_source: DataSourceType
    executed_at: str


class PortfolioResponse(BaseModel):
    virtual_balance: float
    invested_value: float
    holdings_market_value: float
    total_portfolio_value: float
    unrealised_pnl: float
    realised_pnl: float
    daily_simulated_pnl: float
    total_return_pct: float
    holdings: list[HoldingItem]
    transactions: list[TransactionItem]
    paper_trading_notice: str = (
        "Simulated paper trading using virtual ₹ INR only. No real money or live brokerage orders."
    )


class OrderExecutionResponse(BaseModel):
    transaction: TransactionItem
    portfolio: PortfolioResponse
    message: str


# --- Watchlist ---
class WatchlistAddRequest(BaseModel):
    symbol: str

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, v: str) -> str:
        return v.strip().upper()


class WatchlistItemResponse(BaseModel):
    symbol: str
    name: str
    exchange: str
    sector: str
    latest_price: float
    previous_close: float
    change: float
    change_percent: float
    last_bar_date: str
    data_source: DataSourceType
    data_notice: str
    ai_signal: Optional[Literal["BUY", "SELL", "HOLD"]] = None
    ai_confidence: Optional[float] = None
    horizon_days: int = 5
