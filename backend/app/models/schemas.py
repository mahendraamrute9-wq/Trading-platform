"""Pydantic schemas for TradeMind AI API requests and responses."""

from __future__ import annotations

import re
from typing import Literal, Optional, Union
from pydantic import BaseModel, Field, field_validator, model_validator

USERNAME_REGEX = re.compile(r"^[a-z0-9][a-z0-9_.-]{2,31}$")


def _normalize_username(v: str) -> str:
    clean = v.strip().lower()
    if not USERNAME_REGEX.match(clean):
        raise ValueError(
            "Username must be 3–32 characters, start with a letter or number, and contain only letters, numbers, '_', '.', or '-'."
        )
    return clean


# --- Auth & User Preferences ---
class TradingPreferences(BaseModel):
    default_exchange: Literal["NSE", "BSE"] = "NSE"
    default_horizon_days: int = Field(default=5, ge=1, le=20)
    default_order_type: Literal["MARKET", "LIMIT"] = "MARKET"
    default_timeframe: Literal["1mo", "3mo", "6mo", "1y", "2y", "5y"] = "6mo"
    show_sma20: bool = True
    show_ema20: bool = True
    show_sma50: bool = False


class UserRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=80)
    username: str = Field(..., min_length=3, max_length=32)
    password: str = Field(..., min_length=6, max_length=128)
    confirm_password: str = Field(..., min_length=6, max_length=128)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, v: str) -> str:
        return _normalize_username(v)

    @model_validator(mode="after")
    def passwords_match(self) -> "UserRegisterRequest":
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        return self


class UserLoginRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, v: str) -> str:
        return v.strip().lower()


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=6, max_length=128)
    confirm_new_password: str = Field(..., min_length=6, max_length=128)

    @model_validator(mode="after")
    def validate_passwords(self) -> "ChangePasswordRequest":
        if self.new_password != self.confirm_new_password:
            raise ValueError("New passwords do not match.")
        if self.new_password == self.current_password:
            raise ValueError("New password must differ from current password.")
        return self


class RecoverAccountRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    recovery_code: str = Field(..., min_length=8, max_length=64)
    new_password: str = Field(..., min_length=6, max_length=128)
    confirm_new_password: str = Field(..., min_length=6, max_length=128)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, v: str) -> str:
        return v.strip().lower()

    @model_validator(mode="after")
    def passwords_match(self) -> "RecoverAccountRequest":
        if self.new_password != self.confirm_new_password:
            raise ValueError("New passwords do not match.")
        return self


class RegenerateRecoveryRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: Union[int, str]
    full_name: str
    username: str
    role: Literal["user", "admin"] = "user"
    status: Literal["active", "suspended"] = "active"
    virtual_balance: float
    realised_pnl: float
    preferences: TradingPreferences = Field(default_factory=TradingPreferences)
    last_login_at: Optional[str] = None
    created_at: str


class AuthResponse(BaseModel):
    access_token: str = ""
    token_type: str = "bearer"
    recovery_code: Optional[str] = None
    message: str = "Authenticated successfully."
    user: UserResponse


class RecoveryResponse(BaseModel):
    message: str
    new_recovery_code: str


class MessageResponse(BaseModel):
    message: str


class AdminUserItem(BaseModel):
    id: Union[int, str]
    full_name: str
    username: str
    role: Literal["user", "admin"]
    status: Literal["active", "suspended"]
    virtual_balance: float
    realised_pnl: float
    last_login_at: Optional[str] = None
    created_at: str


class AdminUpdateStatusRequest(BaseModel):
    status: Literal["active", "suspended"]


class AdminUpdateRoleRequest(BaseModel):
    role: Literal["user", "admin"]


# --- Market Data ---
DataSourceType = Literal["yfinance_delayed", "sqlite_cache", "sample_historical_csv"]
FreshnessStatusType = Literal["DELAYED", "CACHED", "STALE", "HISTORICAL"]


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
    freshness_status: FreshnessStatusType = "DELAYED"
    provider_name: str = "Yahoo Finance"
    data_notice: str


class StockHistoryResponse(BaseModel):
    symbol: str
    name: str
    exchange: str
    period: str
    bars: list[OHLCVBar]
    fetched_at: str
    data_source: DataSourceType
    freshness_status: FreshnessStatusType = "DELAYED"
    provider_name: str = "Yahoo Finance"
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
    generated_at: Optional[str] = None
    indicators: dict[str, Optional[float]]
    reasons: list[str]
    top_features: list[FeatureImportanceItem]
    training_samples: int
    model_name: str = "RandomForestClassifier (scikit-learn)"
    lookahead_bias_free: bool = True
    disclaimer: str
    data_source: DataSourceType
    freshness_status: FreshnessStatusType = "DELAYED"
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
    freshness_status: FreshnessStatusType = "DELAYED"
    data_notice: str


# --- Paper Trading & Risk Management ---
OrderType = Literal["MARKET", "LIMIT", "STOP_LOSS", "TAKE_PROFIT"]
OrderStatus = Literal["PENDING", "FILLED", "CANCELLED", "REJECTED"]


class PaperOrderRequest(BaseModel):
    symbol: str
    side: Literal["BUY", "SELL"]
    order_type: OrderType = "MARKET"
    quantity: int = Field(..., gt=0, le=1_000_000)
    limit_price: Optional[float] = Field(default=None, gt=0)
    stop_loss_price: Optional[float] = Field(default=None, gt=0)
    take_profit_price: Optional[float] = Field(default=None, gt=0)

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, v: str) -> str:
        return v.strip().upper()


class OrderItem(BaseModel):
    id: int
    symbol: str
    side: Literal["BUY", "SELL"]
    order_type: OrderType
    quantity: int
    limit_price: Optional[float] = None
    stop_loss_price: Optional[float] = None
    take_profit_price: Optional[float] = None
    executed_price: Optional[float] = None
    status: OrderStatus
    rejection_reason: Optional[str] = None
    data_source: str
    created_at: str
    updated_at: str
    filled_at: Optional[str] = None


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
    stop_loss_price: Optional[float] = None
    take_profit_price: Optional[float] = None
    data_source: DataSourceType
    freshness_status: FreshnessStatusType = "DELAYED"
    last_bar_date: str


class TransactionItem(BaseModel):
    id: int
    order_id: Optional[int] = None
    symbol: str
    side: Literal["BUY", "SELL"]
    quantity: int
    price: float
    total_value: float
    realised_pnl: float
    data_source: DataSourceType
    executed_at: str


class RiskLimitsInfo(BaseModel):
    max_order_value_inr: float
    max_order_quantity: int
    max_position_exposure_pct: float
    max_open_positions: int


class PortfolioResponse(BaseModel):
    trading_mode: str = "PAPER"
    live_trading_enabled: bool = False
    virtual_balance: float
    available_funds: float
    reserved_funds: float
    invested_value: float
    holdings_market_value: float
    total_portfolio_value: float
    unrealised_pnl: float
    realised_pnl: float
    total_pnl: float
    daily_simulated_pnl: float
    total_return_pct: float
    portfolio_exposure_pct: float
    last_market_update: Optional[str] = None
    risk_limits: RiskLimitsInfo
    holdings: list[HoldingItem]
    orders: list[OrderItem] = []
    transactions: list[TransactionItem]
    paper_trading_notice: str = (
        "PAPER TRADING – ACTIVE: Simulated trading using virtual ₹ INR only. LIVE TRADING – COMING SOON."
    )


class OrderExecutionResponse(BaseModel):
    order: OrderItem
    transaction: Optional[TransactionItem] = None
    portfolio: PortfolioResponse
    message: str


class CancelOrderResponse(BaseModel):
    order: OrderItem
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
    fetched_at: Optional[str] = None
    data_source: DataSourceType
    freshness_status: FreshnessStatusType = "DELAYED"
    data_notice: str
    ai_signal: Optional[Literal["BUY", "SELL", "HOLD"]] = None
    ai_confidence: Optional[float] = None
    horizon_days: int = 5


# --- System & Brokers ---
class BrokerStatusItem(BaseModel):
    broker_id: str
    display_name: str
    status: Literal["ACTIVE", "COMING_SOON"]
    live_trading_enabled: bool
    supports_nse: bool
    supports_bse: bool
    configured: bool
    description: str


class SystemStatusResponse(BaseModel):
    app: str
    version: str
    trading_mode: str
    live_trading_enabled: bool
    paper_trading_badge: str
    live_trading_badge: str
    database_backend: str
    refresh_interval_seconds: int
    scheduler_running: bool
    last_refresh_at: Optional[str] = None
    last_refresh_error: Optional[str] = None
    tracked_symbols_count: int
    brokers: list[BrokerStatusItem]
