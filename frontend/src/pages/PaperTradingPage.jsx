import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Briefcase, RotateCcw, Wallet } from 'lucide-react';
import { api } from '../services/api';
import { formatINR, formatPct, pnlColorClass } from '../utils/format';
import DisclaimerBanner from '../components/DisclaimerBanner';
import ResponsiveTable from '../components/ResponsiveTable';
import DataSourceBadge from '../components/DataSourceBadge';
import { useAuth } from '../context/AuthContext';

export default function PaperTradingPage() {
  const { refreshUser } = useAuth();
  const [portfolio, setPortfolio] = useState(null);
  const [catalog, setCatalog] = useState([]);
  const [symbol, setSymbol] = useState('RELIANCE.NS');
  const [quote, setQuote] = useState(null);
  const [side, setSide] = useState('BUY');
  const [quantity, setQuantity] = useState(5);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState({ type: '', text: '' });

  const loadPortfolio = useCallback(async () => {
    setLoading(true);
    try {
      const [pf, stocks] = await Promise.all([api.getPortfolio(), api.searchStocks('')]);
      setPortfolio(pf);
      setCatalog(stocks);
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Failed to load paper portfolio.' });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadPortfolio();
  }, [loadPortfolio]);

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
  }, [symbol]);

  const handleOrder = async (e) => {
    e.preventDefault();
    setFeedback({ type: '', text: '' });
    setSubmitting(true);
    try {
      const res = await api.placeOrder({
        symbol: symbol.trim().toUpperCase(),
        side,
        quantity: Number(quantity),
      });
      setPortfolio(res.portfolio);
      setFeedback({ type: 'success', text: res.message });
      await refreshUser();
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Order rejected.' });
    } finally {
      setSubmitting(false);
    }
  };

  const handleReset = async () => {
    if (!window.confirm('Reset your paper account back to ₹1,00,000 virtual cash and clear holdings/history?')) {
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
      render: (h) => <span className="font-num">{formatINR(h.latest_price)}</span>,
    },
    {
      key: 'market_value',
      label: 'Market Value',
      align: 'right',
      render: (h) => <span className="font-num">{formatINR(h.market_value)}</span>,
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

  const txColumns = [
    {
      key: 'symbol',
      label: 'Symbol',
      render: (t) => <span className="font-semibold text-white">{t.symbol}</span>,
    },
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
          <div className="inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-0.5 text-xs font-semibold text-emerald-300">
            PAPER TRADING • VIRTUAL ₹ INR ONLY (NO REAL MONEY)
          </div>
          <h1 className="mt-2 text-2xl font-bold text-white">Simulated Trading Terminal</h1>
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
              Virtual Cash
            </div>
            <div className="font-num mt-1 text-xl font-bold text-white">
              {formatINR(portfolio.virtual_balance)}
            </div>
          </div>
          <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
            <div className="flex items-center gap-1.5 text-xs text-slate-400">
              <Briefcase className="h-3.5 w-3.5 text-sky-400" aria-hidden="true" />
              Holdings Value
            </div>
            <div className="font-num mt-1 text-xl font-bold text-white">
              {formatINR(portfolio.holdings_market_value)}
            </div>
          </div>
          <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
            <div className="text-xs text-slate-400">Total Equity</div>
            <div className="font-num mt-1 text-xl font-bold text-white">
              {formatINR(portfolio.total_portfolio_value)}
            </div>
          </div>
          <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
            <div className="text-xs text-slate-400">Unrealised P&amp;L</div>
            <div className={`font-num mt-1 text-xl font-bold ${pnlColorClass(portfolio.unrealised_pnl)}`}>
              {formatINR(portfolio.unrealised_pnl, { signed: true })}
            </div>
          </div>
          <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
            <div className="text-xs text-slate-400">Realised P&amp;L</div>
            <div className={`font-num mt-1 text-xl font-bold ${pnlColorClass(portfolio.realised_pnl)}`}>
              {formatINR(portfolio.realised_pnl, { signed: true })}
            </div>
          </div>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Order Ticket */}
        <section className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <h2 className="text-lg font-semibold text-white">Place Simulated Order</h2>
          <p className="mt-1 text-xs text-slate-400">
            Orders fill at the latest available NSE/BSE close price.
          </p>

          <form onSubmit={handleOrder} className="mt-4 space-y-4">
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
                  <DataSourceBadge source={quote.data_source} notice={quote.data_notice} />
                </div>
              </div>
            )}

            <div className="grid grid-cols-2 gap-2">
              {['BUY', 'SELL'].map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setSide(s)}
                  className={`rounded-lg border py-2.5 text-xs font-bold transition ${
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

            <div>
              <label htmlFor="order-qty" className="mb-1 block text-xs font-medium text-slate-300">
                Quantity
              </label>
              <input
                id="order-qty"
                type="number"
                min={1}
                max={100000}
                required
                value={quantity}
                onChange={(e) => setQuantity(Math.max(1, Number(e.target.value) || 1))}
                className="tm-input font-num py-2 text-sm"
              />
            </div>

            {quote && (
              <div className="flex items-center justify-between border-t border-navy-800 pt-3 text-xs">
                <span className="text-slate-400">Estimated Order Value</span>
                <span className="font-num text-sm font-semibold text-white">
                  {formatINR(quote.latest_price * quantity)}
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
              {submitting ? 'Processing...' : `Execute Virtual ${side}`}
            </button>
          </form>
        </section>

        {/* Holdings Table */}
        <section className="space-y-4 lg:col-span-2">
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
    </div>
  );
}
