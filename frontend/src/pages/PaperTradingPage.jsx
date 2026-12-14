import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Briefcase, Lock, RotateCcw, ShieldCheck, Wallet, XCircle } from 'lucide-react';
import { api } from '../services/api';
import { formatINR, formatPct, pnlColorClass } from '../utils/format';
import DisclaimerBanner from '../components/DisclaimerBanner';
import ResponsiveTable from '../components/ResponsiveTable';
import DataSourceBadge from '../components/DataSourceBadge';
import { useAuth } from '../context/AuthContext';
import { useLiveMarket } from '../context/LiveMarketContext';

const ORDER_STATUS_BADGES = {
  FILLED: 'bg-emerald-500/15 text-emerald-300',
  PENDING: 'bg-amber-500/15 text-amber-300',
  CANCELLED: 'bg-slate-600/30 text-slate-300',
  REJECTED: 'bg-rose-500/15 text-rose-300',
};

export default function PaperTradingPage() {
  const { refreshUser } = useAuth();
  const { refreshTick, systemStatus } = useLiveMarket();
  const [portfolio, setPortfolio] = useState(null);
  const [catalog, setCatalog] = useState([]);
  const [symbol, setSymbol] = useState('RELIANCE.NS');
  const [quote, setQuote] = useState(null);
  const [side, setSide] = useState('BUY');
  const [orderType, setOrderType] = useState('MARKET');
  const [quantity, setQuantity] = useState(5);
  const [limitPrice, setLimitPrice] = useState('');
  const [stopLossPrice, setStopLossPrice] = useState('');
  const [takeProfitPrice, setTakeProfitPrice] = useState('');
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState({ type: '', text: '' });

  const loadPortfolio = useCallback(async () => {
    setLoading(true);
    try {
      const [pf, stocks] = await Promise.all([api.getPortfolio(), api.searchStocks('')]);
      setPortfolio(pf);
      setCatalog(stocks);
      await refreshUser();
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Failed to load paper portfolio.' });
    } finally {
      setLoading(false);
    }
  }, [refreshUser]);

  useEffect(() => {
    loadPortfolio();
  }, [loadPortfolio, refreshTick]);

  useEffect(() => {
    if (!symbol.trim()) return;
    let active = true;
    api
      .getStockInfo(symbol.trim())
      .then((q) => {
        if (active) setQuote(q);
      })
      .catch(() => {
        if (active) setQuote(null);
      });
    return () => {
      active = false;
    };
  }, [symbol, refreshTick]);

  const handleOrderTypeChange = (nextType) => {
    setOrderType(nextType);
    if (nextType === 'STOP_LOSS' || nextType === 'TAKE_PROFIT') {
      setSide('SELL');
    }
  };

  const handleOrder = async (e) => {
    e.preventDefault();
    setFeedback({ type: '', text: '' });
    setSubmitting(true);
    try {
      const payload = {
        symbol: symbol.trim().toUpperCase(),
        side,
        order_type: orderType,
        quantity: Number(quantity),
      };
      if (orderType === 'LIMIT' && limitPrice) payload.limit_price = Number(limitPrice);
      if ((orderType === 'STOP_LOSS' || side === 'BUY') && stopLossPrice) {
        payload.stop_loss_price = Number(stopLossPrice);
      }
      if ((orderType === 'TAKE_PROFIT' || side === 'BUY') && takeProfitPrice) {
        payload.take_profit_price = Number(takeProfitPrice);
      }

      const res = await api.placeOrder(payload);
      setPortfolio(res.portfolio);
      setFeedback({ type: 'success', text: res.message });
      await refreshUser();
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Order rejected.' });
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancelOrder = async (orderId) => {
    setFeedback({ type: '', text: '' });
    try {
      const res = await api.cancelOrder(orderId);
      setPortfolio(res.portfolio);
      setFeedback({ type: 'success', text: res.message });
      await refreshUser();
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Could not cancel order.' });
    }
  };

  const handleReset = async () => {
    if (!window.confirm('Reset your paper account back to ₹1,00,000 virtual cash and clear holdings, orders, and history?')) {
      return;
    }
    try {
      const pf = await api.resetPaperAccount();
      setPortfolio(pf);
      setFeedback({ type: 'success', text: 'Paper account reset to ₹1,00,000.00 virtual INR.' });
      await refreshUser();
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Could not reset account.' });
    }
  };

  const estimatedPrice =
    orderType === 'LIMIT' && Number(limitPrice) > 0
      ? Number(limitPrice)
      : orderType === 'STOP_LOSS' && Number(stopLossPrice) > 0
        ? Number(stopLossPrice)
        : orderType === 'TAKE_PROFIT' && Number(takeProfitPrice) > 0
          ? Number(takeProfitPrice)
          : quote?.latest_price || 0;

  const holdingColumns = [
    {
      key: 'symbol',
      label: 'Symbol',
      render: (h) => (
        <Link to={`/stocks/${encodeURIComponent(h.symbol)}`} className="font-semibold text-sky-300 hover:underline">
          {h.symbol}
        </Link>
      ),
    },
    { key: 'quantity', label: 'Qty', align: 'right', render: (h) => <span className="font-num">{h.quantity}</span> },
    {
      key: 'average_price',
      label: 'Avg Buy',
      align: 'right',
      render: (h) => <span className="font-num">{formatINR(h.average_price)}</span>,
    },
    {
      key: 'latest_price',
      label: 'Latest Price',
      align: 'right',
      render: (h) => (
        <div className="text-right">
          <div className="font-num">{formatINR(h.latest_price)}</div>
          <div className="text-[10px] text-slate-400">{h.freshness_status}</div>
        </div>
      ),
    },
    {
      key: 'sl_tp',
      label: 'SL / TP',
      align: 'right',
      render: (h) => (
        <span className="font-num text-xs text-slate-300">
          {h.stop_loss_price ? formatINR(h.stop_loss_price, { decimals: 0 }) : '—'} /{' '}
          {h.take_profit_price ? formatINR(h.take_profit_price, { decimals: 0 }) : '—'}
        </span>
      ),
    },
    {
      key: 'unrealised_pnl',
      label: 'Unrealised P&L',
      align: 'right',
      render: (h) => (
        <span className={`font-num font-semibold ${pnlColorClass(h.unrealised_pnl)}`}>
          {formatINR(h.unrealised_pnl, { signed: true })} ({formatPct(h.unrealised_pnl_pct)})
        </span>
      ),
    },
    {
      key: 'action',
      label: 'Quick Trade',
      align: 'right',
      render: (h) => (
        <button
          type="button"
          onClick={() => {
            setSymbol(h.symbol);
            setOrderType('MARKET');
            setSide('SELL');
            setQuantity(h.quantity);
          }}
          className="rounded-md border border-rose-500/40 bg-rose-500/10 px-2.5 py-1 text-xs font-semibold text-rose-300 hover:bg-rose-500/20"
        >
          Sell All
        </button>
      ),
    },
  ];

  const orderColumns = [
    { key: 'id', label: 'Order #', render: (o) => <span className="font-num text-slate-400">#{o.id}</span> },
    { key: 'symbol', label: 'Symbol', render: (o) => <span className="font-semibold text-white">{o.symbol}</span> },
    {
      key: 'type_side',
      label: 'Type / Side',
      render: (o) => (
        <span className="text-xs">
          <span className="font-semibold text-slate-200">{o.order_type}</span>{' '}
          <span className={o.side === 'BUY' ? 'text-emerald-400' : 'text-rose-400'}>{o.side}</span>
        </span>
      ),
    },
    { key: 'quantity', label: 'Qty', align: 'right', render: (o) => <span className="font-num">{o.quantity}</span> },
    {
      key: 'price',
      label: 'Trigger / Exec',
      align: 'right',
      render: (o) => {
        const val = o.executed_price || o.limit_price || o.stop_loss_price || o.take_profit_price;
        return <span className="font-num">{val ? formatINR(val) : 'Market'}</span>;
      },
    },
    {
      key: 'status',
      label: 'Status',
      render: (o) => (
        <span className={`rounded px-2 py-0.5 text-[11px] font-bold ${ORDER_STATUS_BADGES[o.status] || ''}`}>
          {o.status}
        </span>
      ),
    },
    {
      key: 'cancel',
      label: 'Action',
      align: 'right',
      render: (o) =>
        o.status === 'PENDING' ? (
          <button
            type="button"
            onClick={() => handleCancelOrder(o.id)}
            className="inline-flex items-center gap-1 rounded-md border border-rose-500/40 bg-rose-500/10 px-2 py-1 text-xs font-medium text-rose-300 hover:bg-rose-500/20"
          >
            <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
            Cancel
          </button>
        ) : (
          <span className="text-xs text-slate-500">—</span>
        ),
    },
  ];

  const txColumns = [
    { key: 'symbol', label: 'Symbol', render: (t) => <span className="font-semibold text-white">{t.symbol}</span> },
    {
      key: 'side',
      label: 'Side',
      render: (t) => (
        <span
          className={`rounded px-2 py-0.5 text-xs font-bold ${
            t.side === 'BUY' ? 'bg-emerald-500/15 text-emerald-300' : 'bg-rose-500/15 text-rose-300'
          }`}
        >
          {t.side}
        </span>
      ),
    },
    { key: 'quantity', label: 'Qty', align: 'right', render: (t) => <span className="font-num">{t.quantity}</span> },
    { key: 'price', label: 'Exec Price', align: 'right', render: (t) => <span className="font-num">{formatINR(t.price)}</span> },
    {
      key: 'total_value',
      label: 'Total Value',
      align: 'right',
      render: (t) => <span className="font-num">{formatINR(t.total_value)}</span>,
    },
    {
      key: 'realised_pnl',
      label: 'Realised P&L',
      align: 'right',
      render: (t) =>
        t.side === 'SELL' ? (
          <span className={`font-num font-semibold ${pnlColorClass(t.realised_pnl)}`}>
            {formatINR(t.realised_pnl, { signed: true })}
          </span>
        ) : (
          <span className="text-slate-500">—</span>
        ),
    },
    {
      key: 'executed_at',
      label: 'Executed At',
      align: 'right',
      render: (t) => (
        <span className="font-num text-xs text-slate-400">
          {new Date(t.executed_at).toLocaleString('en-IN')}
        </span>
      ),
    },
  ];

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/40 bg-emerald-500/15 px-3 py-0.5 text-xs font-semibold text-emerald-300">
              PAPER TRADING – ACTIVE (VIRTUAL ₹ INR ONLY)
            </span>
            <span className="inline-flex items-center gap-1 rounded-full border border-slate-600/50 bg-navy-800 px-3 py-0.5 text-xs font-medium text-slate-300">
              <Lock className="h-3 w-3 text-amber-400" aria-hidden="true" />
              LIVE TRADING – COMING SOON
            </span>
          </div>
          <h1 className="mt-2 text-2xl font-bold text-white">Simulated Trading &amp; Risk Terminal</h1>
        </div>
        <button
          type="button"
          onClick={handleReset}
          className="inline-flex items-center gap-1.5 rounded-lg border border-navy-700 bg-navy-900 px-3.5 py-2 text-xs font-medium text-slate-300 hover:border-rose-500/40 hover:text-rose-300"
        >
          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Reset to ₹1,00,000</span>
        </button>
      </div>

      <DisclaimerBanner compact />

      {/* Summary KPIs */}
      {portfolio && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
            <div className="flex items-center gap-1.5 text-xs text-slate-400">
              <Wallet className="h-3.5 w-3.5 text-sky-400" aria-hidden="true" />
              Available Funds
            </div>
            <div className="font-num mt-1 text-xl font-bold text-white">
              {formatINR(portfolio.available_funds)}
            </div>
            <div className="mt-0.5 text-[11px] text-slate-400">
              Total Cash: {formatINR(portfolio.virtual_balance)}
            </div>
          </div>
          <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
            <div className="flex items-center gap-1.5 text-xs text-slate-400">
              <Briefcase className="h-3.5 w-3.5 text-sky-400" aria-hidden="true" />
              Invested / Mkt Value
            </div>
            <div className="font-num mt-1 text-xl font-bold text-white">
              {formatINR(portfolio.holdings_market_value)}
            </div>
            <div className="mt-0.5 text-[11px] text-slate-400">
              Cost Basis: {formatINR(portfolio.invested_value)}
            </div>
          </div>
          <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
            <div className="text-xs text-slate-400">Total Equity</div>
            <div className="font-num mt-1 text-xl font-bold text-white">
              {formatINR(portfolio.total_portfolio_value)}
            </div>
            <div className={`font-num mt-0.5 text-[11px] ${pnlColorClass(portfolio.total_return_pct)}`}>
              {formatPct(portfolio.total_return_pct)} overall
            </div>
          </div>
          <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
            <div className="text-xs text-slate-400">Unrealised / Realised</div>
            <div className={`font-num mt-1 text-lg font-bold ${pnlColorClass(portfolio.unrealised_pnl)}`}>
              {formatINR(portfolio.unrealised_pnl, { signed: true })}
            </div>
            <div className={`font-num text-xs ${pnlColorClass(portfolio.realised_pnl)}`}>
              Realised: {formatINR(portfolio.realised_pnl, { signed: true })}
            </div>
          </div>
          <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
            <div className="flex items-center gap-1.5 text-xs text-slate-400">
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
              Risk Exposure
            </div>
            <div className="font-num mt-1 text-xl font-bold text-white">
              {portfolio.portfolio_exposure_pct.toFixed(1)}%
            </div>
            <div className="mt-0.5 text-[11px] text-slate-400">
              Max Order: {formatINR(portfolio.risk_limits.max_order_value_inr, { decimals: 0 })}
            </div>
          </div>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Order Ticket */}
        <section className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <h2 className="text-lg font-semibold text-white">Place Simulated Order</h2>
          <p className="mt-1 text-xs text-slate-400">
            Supports MARKET, LIMIT, STOP_LOSS, and TAKE_PROFIT orders with backend risk checks.
          </p>

          <form onSubmit={handleOrder} className="mt-4 space-y-3.5">
            <div>
              <label htmlFor="order-symbol" className="mb-1 block text-xs font-medium text-slate-300">
                NSE / BSE Stock Symbol
              </label>
              <select
                id="order-symbol"
                value={symbol}
                onChange={(e) => setSymbol(e.target.value)}
                className="tm-input py-2 text-sm"
              >
                {catalog.map((s) => (
                  <option key={s.symbol} value={s.symbol}>
                    {s.symbol} — {s.name}
                  </option>
                ))}
              </select>
            </div>

            {quote && (
              <div className="rounded-lg border border-navy-700 bg-navy-950/70 p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Latest Available Price</span>
                  <span className="font-num text-sm font-bold text-white">
                    {formatINR(quote.latest_price)}
                  </span>
                </div>
                <div className="mt-2">
                  <DataSourceBadge
                    source={quote.data_source}
                    freshness={quote.freshness_status}
                    fetchedAt={quote.fetched_at}
                    notice={quote.data_notice}
                  />
                </div>
              </div>
            )}

            <div className="grid grid-cols-2 gap-2">
              {['BUY', 'SELL'].map((s) => (
                <button
                  key={s}
                  type="button"
                  disabled={s === 'BUY' && (orderType === 'STOP_LOSS' || orderType === 'TAKE_PROFIT')}
                  onClick={() => setSide(s)}
                  className={`rounded-lg border py-2 text-xs font-bold transition disabled:opacity-40 ${
                    side === s
                      ? s === 'BUY'
                        ? 'border-emerald-500 bg-emerald-500/20 text-emerald-300'
                        : 'border-rose-500 bg-rose-500/20 text-rose-300'
                      : 'border-navy-700 bg-navy-950 text-slate-400'
                  }`}
                >
                  {s}
                </button>
              ))}
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label htmlFor="order-type" className="mb-1 block text-xs font-medium text-slate-300">
                  Order Type
                </label>
                <select
                  id="order-type"
                  value={orderType}
                  onChange={(e) => handleOrderTypeChange(e.target.value)}
                  className="tm-input py-2 text-xs"
                >
                  <option value="MARKET">MARKET</option>
                  <option value="LIMIT">LIMIT</option>
                  <option value="STOP_LOSS">STOP_LOSS (SELL)</option>
                  <option value="TAKE_PROFIT">TAKE_PROFIT (SELL)</option>
                </select>
              </div>
              <div>
                <label htmlFor="order-qty" className="mb-1 block text-xs font-medium text-slate-300">
                  Quantity
                </label>
                <input
                  id="order-qty"
                  type="number"
                  min={1}
                  max={10000}
                  required
                  value={quantity}
                  onChange={(e) => setQuantity(Math.max(1, Number(e.target.value) || 1))}
                  className="tm-input font-num py-2 text-xs"
                />
              </div>
            </div>

            {orderType === 'LIMIT' && (
              <div>
                <label htmlFor="limit-price" className="mb-1 block text-xs font-medium text-slate-300">
                  Limit Price (₹)
                </label>
                <input
                  id="limit-price"
                  type="number"
                  step="0.05"
                  min="1"
                  required
                  value={limitPrice}
                  onChange={(e) => setLimitPrice(e.target.value)}
                  placeholder={quote ? String(quote.latest_price) : '0.00'}
                  className="tm-input font-num py-2 text-xs"
                />
              </div>
            )}

            {(orderType === 'STOP_LOSS' || (side === 'BUY' && (orderType === 'MARKET' || orderType === 'LIMIT'))) && (
              <div className="grid grid-cols-2 gap-2">
                {(orderType === 'STOP_LOSS' || side === 'BUY') && (
                  <div className={orderType === 'STOP_LOSS' ? 'col-span-2' : ''}>
                    <label htmlFor="sl-price" className="mb-1 block text-xs text-slate-300">
                      Stop-Loss Price {side === 'BUY' ? '(Optional)' : '(₹)'}
                    </label>
                    <input
                      id="sl-price"
                      type="number"
                      step="0.05"
                      min="1"
                      required={orderType === 'STOP_LOSS'}
                      value={stopLossPrice}
                      onChange={(e) => setStopLossPrice(e.target.value)}
                      placeholder="Below market price"
                      className="tm-input font-num py-2 text-xs"
                    />
                  </div>
                )}
                {side === 'BUY' && (
                  <div>
                    <label htmlFor="tp-price" className="mb-1 block text-xs text-slate-300">
                      Take-Profit (Optional)
                    </label>
                    <input
                      id="tp-price"
                      type="number"
                      step="0.05"
                      min="1"
                      value={takeProfitPrice}
                      onChange={(e) => setTakeProfitPrice(e.target.value)}
                      placeholder="Above market price"
                      className="tm-input font-num py-2 text-xs"
                    />
                  </div>
                )}
              </div>
            )}

            {orderType === 'TAKE_PROFIT' && (
              <div>
                <label htmlFor="tp-only-price" className="mb-1 block text-xs font-medium text-slate-300">
                  Take-Profit Target (₹)
                </label>
                <input
                  id="tp-only-price"
                  type="number"
                  step="0.05"
                  min="1"
                  required
                  value={takeProfitPrice}
                  onChange={(e) => setTakeProfitPrice(e.target.value)}
                  placeholder="Above current price"
                  className="tm-input font-num py-2 text-xs"
                />
              </div>
            )}

            {quote && (
              <div className="flex items-center justify-between border-t border-navy-800 pt-3 text-xs">
                <span className="text-slate-400">Estimated Order Value</span>
                <span className="font-num text-sm font-semibold text-white">
                  {formatINR(estimatedPrice * quantity)}
                </span>
              </div>
            )}

            {feedback.text && (
              <div
                role={feedback.type === 'error' ? 'alert' : 'status'}
                className={`rounded-lg border p-3 text-xs ${
                  feedback.type === 'error'
                    ? 'border-rose-500/40 bg-rose-500/10 text-rose-200'
                    : 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200'
                }`}
              >
                {feedback.text}
              </div>
            )}

            <button
              type="submit"
              disabled={submitting || !quote}
              className={`w-full rounded-xl py-2.5 text-sm font-bold text-navy-950 transition disabled:opacity-50 ${
                side === 'BUY'
                  ? 'bg-emerald-400 hover:bg-emerald-300'
                  : 'bg-rose-400 hover:bg-rose-300'
              }`}
            >
              {submitting ? 'Processing...' : `Submit Virtual ${orderType} ${side}`}
            </button>
          </form>
        </section>

        {/* Holdings + Orders */}
        <section className="space-y-6 lg:col-span-2">
          <div className="space-y-3">
            <h2 className="text-lg font-semibold text-white">Open Paper Holdings</h2>
            {loading && !portfolio ? (
              <div className="text-sm text-slate-400">Loading holdings...</div>
            ) : (
              <ResponsiveTable
                caption="Current virtual paper trading holdings"
                columns={holdingColumns}
                rows={portfolio?.holdings || []}
                emptyMessage="You have no open paper positions yet. Place a simulated BUY order to get started."
              />
            )}
          </div>

          <div className="space-y-3">
            <h2 className="text-lg font-semibold text-white">Order Book (Pending &amp; Completed)</h2>
            <ResponsiveTable
              caption="Paper trading order book including pending limit and stop-loss orders"
              columns={orderColumns}
              rows={portfolio?.orders || []}
              emptyMessage="No paper orders placed yet."
            />
          </div>
        </section>
      </div>

      {/* Transaction History */}
      <section className="space-y-3">
        <h2 className="text-lg font-semibold text-white">Simulated Transaction History</h2>
        <ResponsiveTable
          caption="Paper trading transaction history"
          columns={txColumns}
          rows={portfolio?.transactions || []}
          emptyMessage="No simulated trades executed yet."
        />
      </section>

      {/* Future Broker Integrations */}
      {systemStatus?.brokers && (
        <section className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-white">Broker Architecture Readiness</h2>
              <p className="text-xs text-slate-400">
                Modular interfaces prepared for future Indian broker APIs. Live order execution remains locked.
              </p>
            </div>
            <span className="rounded-full border border-slate-600 bg-navy-800 px-3 py-1 text-xs font-semibold text-amber-300">
              LIVE TRADING – COMING SOON
            </span>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {systemStatus.brokers.map((b) => (
              <div key={b.broker_id} className="rounded-lg border border-navy-700 bg-navy-950/70 p-3.5 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-white">{b.display_name}</span>
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                      b.status === 'ACTIVE'
                        ? 'bg-emerald-500/15 text-emerald-300'
                        : 'bg-slate-700/60 text-amber-300'
                    }`}
                  >
                    {b.status === 'ACTIVE' ? 'ACTIVE' : 'COMING SOON'}
                  </span>
                </div>
                <p className="mt-1.5 text-slate-400">{b.description}</p>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
