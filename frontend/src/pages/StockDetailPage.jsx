import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  Bookmark,
  BookmarkCheck,
  BrainCircuit,
  CheckCircle2,
  RefreshCw,
  ShieldAlert,
} from 'lucide-react';
import { api } from '../services/api';
import { formatINR, formatPct, formatVolume, pnlColorClass } from '../utils/format';
import CandlestickChart from '../components/CandlestickChart';
import DataSourceBadge from '../components/DataSourceBadge';
import DisclaimerBanner from '../components/DisclaimerBanner';
import SignalBadge from '../components/SignalBadge';
import { useAuth } from '../context/AuthContext';
import { useLiveMarket } from '../context/LiveMarketContext';

const PERIODS = [
  { id: '1mo', label: '1M' },
  { id: '3mo', label: '3M' },
  { id: '6mo', label: '6M' },
  { id: '1y', label: '1Y' },
  { id: '2y', label: '2Y' },
  { id: '5y', label: '5Y' },
];

export default function StockDetailPage() {
  const { symbol: rawSymbol } = useParams();
  const symbol = decodeURIComponent(rawSymbol || 'RELIANCE.NS');
  const { user, refreshUser, updatePreferences } = useAuth();
  const { refreshTick } = useLiveMarket();

  const prefs = user?.preferences || {};
  const [info, setInfo] = useState(null);
  const [history, setHistory] = useState(null);
  const [prediction, setPrediction] = useState(null);
  const [period, setPeriod] = useState(prefs.default_timeframe || '6mo');
  const [horizon, setHorizon] = useState(prefs.default_horizon_days || 5);
  const [showSma20, setShowSma20] = useState(prefs.show_sma20 ?? true);
  const [showEma20, setShowEma20] = useState(prefs.show_ema20 ?? true);
  const [showSma50, setShowSma50] = useState(prefs.show_sma50 ?? false);
  const [prefsSavedMsg, setPrefsSavedMsg] = useState('');

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [inWatchlist, setInWatchlist] = useState(false);
  const [side, setSide] = useState('BUY');
  const [orderType, setOrderType] = useState(prefs.default_order_type || 'MARKET');
  const [qty, setQty] = useState(1);
  const [limitPrice, setLimitPrice] = useState('');
  const [stopLossPrice, setStopLossPrice] = useState('');
  const [takeProfitPrice, setTakeProfitPrice] = useState('');
  const [orderMsg, setOrderMsg] = useState('');
  const [orderErr, setOrderErr] = useState('');
  const [ordering, setOrdering] = useState(false);

  const loadStock = useCallback(
    async (forceRefresh = false) => {
      setLoading(true);
      setError('');
      try {
        const [stockInfo, stockHist, pred] = await Promise.all([
          api.getStockInfo(symbol, forceRefresh),
          api.getStockHistory(symbol, period),
          api.getPrediction(symbol, horizon).catch(() => null),
        ]);
        setInfo(stockInfo);
        setHistory(stockHist);
        setPrediction(pred);
      } catch (err) {
        setError(err.message || `Could not load data for ${symbol}`);
      } finally {
        setLoading(false);
      }
    },
    [symbol, period, horizon]
  );

  useEffect(() => {
    loadStock(false);
  }, [loadStock, refreshTick]);

  useEffect(() => {
    if (!user) return;
    api
      .getWatchlist()
      .then((wl) => setInWatchlist(wl.some((item) => item.symbol === (info?.symbol || symbol))))
      .catch(() => {});
  }, [user, info?.symbol, symbol]);

  const toggleWatchlist = async () => {
    if (!user) return;
    const targetSym = info?.symbol || symbol;
    try {
      if (inWatchlist) {
        await api.removeFromWatchlist(targetSym);
        setInWatchlist(false);
      } else {
        await api.addToWatchlist(targetSym);
        setInWatchlist(true);
      }
    } catch {
      // ignore
    }
  };

  const handlePaperOrder = async (e) => {
    e.preventDefault();
    setOrderMsg('');
    setOrderErr('');
    setOrdering(true);
    try {
      const payload = {
        symbol: info?.symbol || symbol,
        side,
        order_type: orderType,
        quantity: Number(qty),
      };
      if (orderType === 'LIMIT' && limitPrice) payload.limit_price = Number(limitPrice);
      if (side === 'BUY' && stopLossPrice) payload.stop_loss_price = Number(stopLossPrice);
      if (side === 'BUY' && takeProfitPrice) payload.take_profit_price = Number(takeProfitPrice);

      const res = await api.placeOrder(payload);
      setOrderMsg(res.message);
      await refreshUser();
    } catch (err) {
      setOrderErr(err.message || 'Simulated order failed.');
    } finally {
      setOrdering(false);
    }
  };

  if (loading && !info) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-12 text-center text-sm text-slate-400">
        Loading {symbol} market data &amp; Random Forest analysis...
      </div>
    );
  }

  if (error) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-12">
        <div role="alert" className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-6 text-rose-200">
          <h1 className="text-lg font-semibold">Unable to load {symbol}</h1>
          <p className="mt-2 text-sm">{error}</p>
          <Link
            to="/stocks"
            className="mt-4 inline-block rounded-lg bg-navy-800 px-4 py-2 text-xs font-medium text-white"
          >
            ← Back to Stock Search
          </Link>
        </div>
      </div>
    );
  }

  const bars = history?.bars || [];
  const latestBar = bars[bars.length - 1];
  const effectivePrice =
    orderType === 'LIMIT' && Number(limitPrice) > 0 ? Number(limitPrice) : info.latest_price;

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6">
      {/* Header Quote Card */}
      <div className="flex flex-wrap items-start justify-between gap-4 rounded-xl border border-navy-700 bg-navy-900 p-5">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold text-white">{info.symbol}</h1>
            <span className="rounded-md bg-navy-800 px-2 py-0.5 text-xs font-semibold text-sky-300">
              {info.exchange}
            </span>
            <span className="rounded-md bg-navy-800 px-2 py-0.5 text-xs text-slate-300">
              {info.sector}
            </span>
            <DataSourceBadge
              source={info.data_source}
              freshness={info.freshness_status}
              fetchedAt={info.fetched_at}
              notice={info.data_notice}
            />
          </div>
          <p className="mt-1 text-sm text-slate-300">{info.name}</p>
          <p className="mt-1 text-xs text-slate-400">
            Last bar date: <span className="font-num text-slate-300">{info.last_bar_date}</span> •{' '}
            {info.data_notice}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-4">
          <div className="text-right">
            <div className="font-num text-2xl font-bold text-white">
              {formatINR(info.latest_price)}
            </div>
            <div className={`font-num text-sm font-medium ${pnlColorClass(info.change)}`}>
              {formatINR(info.change, { signed: true })} ({formatPct(info.change_percent)})
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => loadStock(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-navy-700 bg-navy-800 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-navy-700"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
              <span>Refresh</span>
            </button>

            {user && (
              <button
                type="button"
                onClick={toggleWatchlist}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium transition ${
                  inWatchlist
                    ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300'
                    : 'border-navy-700 bg-navy-800 text-slate-200 hover:border-sky-500/50'
                }`}
              >
                {inWatchlist ? (
                  <>
                    <BookmarkCheck className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>In Watchlist</span>
                  </>
                ) : (
                  <>
                    <Bookmark className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Watchlist</span>
                  </>
                )}
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Key Stats Strip */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {[
          { label: 'Prev Close', value: formatINR(info.previous_close) },
          { label: 'Bar High', value: formatINR(info.day_high) },
          { label: 'Bar Low', value: formatINR(info.day_low) },
          {
            label: '52W High / Low',
            value: `${formatINR(info.high_52w, { decimals: 0 })} / ${formatINR(info.low_52w, { decimals: 0 })}`,
          },
          { label: 'Volume', value: formatVolume(info.volume) },
        ].map((stat) => (
          <div key={stat.label} className="rounded-xl border border-navy-700 bg-navy-900 px-4 py-3">
            <div className="text-[11px] font-medium text-slate-400">{stat.label}</div>
            <div className="font-num mt-1 text-sm font-semibold text-slate-100">{stat.value}</div>
          </div>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Chart Column */}
        <div className="space-y-4 rounded-xl border border-navy-700 bg-navy-900 p-5 lg:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div role="tablist" aria-label="Chart timeframe" className="border-b-0">
              {PERIODS.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  role="tab"
                  aria-selected={period === p.id}
                  onClick={() => setPeriod(p.id)}
                  className="px-3 py-1.5 text-xs font-semibold"
                >
                  {p.label}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-3 text-xs">
              <label className="inline-flex cursor-pointer items-center gap-1.5 text-sky-300">
                <input
                  type="checkbox"
                  checked={showSma20}
                  onChange={(e) => setShowSma20(e.target.checked)}
                />
                SMA 20
              </label>
              <label className="inline-flex cursor-pointer items-center gap-1.5 text-amber-300">
                <input
                  type="checkbox"
                  checked={showEma20}
                  onChange={(e) => setShowEma20(e.target.checked)}
                />
                EMA 20
              </label>
              <label className="inline-flex cursor-pointer items-center gap-1.5 text-purple-300">
                <input
                  type="checkbox"
                  checked={showSma50}
                  onChange={(e) => setShowSma50(e.target.checked)}
                />
                SMA 50
              </label>
              {user && (
                <button
                  type="button"
                  onClick={async () => {
                    try {
                      await updatePreferences({
                        default_exchange: info?.exchange === 'BSE' ? 'BSE' : 'NSE',
                        default_horizon_days: horizon,
                        default_order_type: orderType,
                        default_timeframe: period,
                        show_sma20: showSma20,
                        show_ema20: showEma20,
                        show_sma50: showSma50,
                      });
                      setPrefsSavedMsg('Saved!');
                      setTimeout(() => setPrefsSavedMsg(''), 2500);
                    } catch {
                      // ignore
                    }
                  }}
                  className="rounded-md border border-navy-700 bg-navy-800 px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:border-sky-500/50"
                >
                  {prefsSavedMsg || 'Save Preferences'}
                </button>
              )}
            </div>
          </div>

          <CandlestickChart
            bars={bars}
            showSma20={showSma20}
            showEma20={showEma20}
            showSma50={showSma50}
          />

          {/* Latest Technical Indicators Summary */}
          {latestBar && (
            <div className="grid grid-cols-2 gap-3 border-t border-navy-800 pt-4 sm:grid-cols-4">
              <div>
                <div className="text-[11px] text-slate-400">RSI (14)</div>
                <div className="font-num text-sm font-semibold text-white">
                  {latestBar.rsi_14 != null ? latestBar.rsi_14.toFixed(2) : '—'}
                </div>
              </div>
              <div>
                <div className="text-[11px] text-slate-400">MACD (12,26,9)</div>
                <div className="font-num text-sm font-semibold text-white">
                  {latestBar.macd != null ? latestBar.macd.toFixed(2) : '—'}
                </div>
              </div>
              <div>
                <div className="text-[11px] text-slate-400">MACD Signal</div>
                <div className="font-num text-sm font-semibold text-white">
                  {latestBar.macd_signal != null ? latestBar.macd_signal.toFixed(2) : '—'}
                </div>
              </div>
              <div>
                <div className="text-[11px] text-slate-400">MACD Hist</div>
                <div className={`font-num text-sm font-semibold ${pnlColorClass(latestBar.macd_hist)}`}>
                  {latestBar.macd_hist != null ? latestBar.macd_hist.toFixed(2) : '—'}
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Right Column: AI Prediction Engine + Quick Paper Order */}
        <div className="space-y-6">
          <section className="rounded-xl border border-navy-700 bg-navy-900 p-5">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <BrainCircuit className="h-5 w-5 text-sky-400" aria-hidden="true" />
                <h2 className="text-lg font-semibold text-white">AI Prediction Engine</h2>
              </div>
              <select
                aria-label="Prediction horizon in trading days"
                value={horizon}
                onChange={(e) => setHorizon(Number(e.target.value))}
                className="rounded-lg border border-navy-700 bg-navy-950 px-2.5 py-1 text-xs text-slate-200"
              >
                <option value={3}>3-Day Horizon</option>
                <option value={5}>5-Day Horizon</option>
                <option value={10}>10-Day Horizon</option>
              </select>
            </div>

            {prediction ? (
              <div className="mt-4 space-y-4">
                <div className="flex items-center justify-between rounded-xl border border-navy-700 bg-navy-950/80 p-3.5">
                  <div>
                    <div className="text-xs text-slate-400">Experimental Signal</div>
                    <div className="mt-1">
                      <SignalBadge signal={prediction.signal} />
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-xs text-slate-400">Model Confidence</div>
                    <div className="font-num mt-0.5 text-xl font-bold text-white">
                      {prediction.confidence.toFixed(1)}%
                    </div>
                    <div className="text-[11px] text-slate-400">
                      Horizon: {prediction.horizon_days} trading days
                    </div>
                  </div>
                </div>

                <div>
                  <div className="mb-1 flex justify-between text-xs">
                    <span className="text-emerald-400">P(Up): {prediction.prob_up.toFixed(1)}%</span>
                    <span className="text-rose-400">P(Down): {prediction.prob_down.toFixed(1)}%</span>
                  </div>
                  <div className="flex h-2 overflow-hidden rounded-full bg-navy-800">
                    <div className="bg-emerald-500" style={{ width: `${prediction.prob_up}%` }} />
                    <div className="bg-rose-500" style={{ width: `${prediction.prob_down}%` }} />
                  </div>
                </div>

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Why This Signal Was Generated
                  </h3>
                  <ul className="mt-2 space-y-1.5 text-xs leading-relaxed text-slate-300">
                    {prediction.reasons.map((r, i) => (
                      <li key={i} className="flex items-start gap-2">
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sky-400" aria-hidden="true" />
                        <span>{r}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Top Random Forest Features
                  </h3>
                  <div className="mt-2 space-y-1.5">
                    {prediction.top_features.slice(0, 4).map((f) => (
                      <div key={f.feature} className="text-xs">
                        <div className="flex justify-between text-slate-300">
                          <span>{f.label}</span>
                          <span className="font-num text-slate-400">
                            {(f.importance * 100).toFixed(1)}%
                          </span>
                        </div>
                        <div className="mt-1 h-1.5 rounded-full bg-navy-800">
                          <div
                            className="h-full rounded-full bg-sky-500"
                            style={{ width: `${Math.min(100, f.importance * 300)}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-2.5 text-[11px] leading-relaxed text-amber-200">
                  <div className="flex items-start gap-1.5">
                    <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" aria-hidden="true" />
                    <span>
                      {prediction.disclaimer} Source: {prediction.data_source} ({prediction.freshness_status}) •
                      Bar {prediction.as_of_date}.
                    </span>
                  </div>
                </div>

                <Link
                  to={`/performance?symbol=${encodeURIComponent(info.symbol)}`}
                  className="block w-full rounded-lg border border-navy-700 bg-navy-800 py-2 text-center text-xs font-medium text-sky-300 transition hover:bg-navy-700"
                >
                  View Walk-Forward Accuracy &amp; Backtest →
                </Link>
              </div>
            ) : (
              <p className="mt-4 text-xs text-slate-400">
                Insufficient historical bars to run Random Forest training for this symbol.
              </p>
            )}
          </section>

          {/* Quick Paper Trade Ticket */}
          <section className="rounded-xl border border-navy-700 bg-navy-900 p-5">
            <h2 className="text-base font-semibold text-white">Paper Trade Ticket (Virtual ₹)</h2>
            <p className="mt-0.5 text-xs text-slate-400">
              Latest available close: {formatINR(info.latest_price)} • Virtual money only.
            </p>

            {!user ? (
              <div className="mt-4 space-y-3">
                <p className="text-xs text-slate-300">
                  Sign in or create a free account to receive ₹1,00,000 virtual capital and place simulated orders.
                </p>
                <Link
                  to="/auth?mode=register"
                  className="block w-full rounded-lg bg-sky-500 py-2 text-center text-xs font-semibold text-navy-950"
                >
                  Register for ₹1,00,000 Virtual Cash
                </Link>
              </div>
            ) : (
              <form onSubmit={handlePaperOrder} className="mt-4 space-y-3">
                <div className="grid grid-cols-2 gap-2">
                  {['BUY', 'SELL'].map((s) => (
                    <button
                      key={s}
                      type="button"
                      onClick={() => setSide(s)}
                      className={`rounded-lg border py-2 text-xs font-bold transition ${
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
                    <label htmlFor="quick-order-type" className="mb-1 block text-xs font-medium text-slate-300">
                      Order Type
                    </label>
                    <select
                      id="quick-order-type"
                      value={orderType}
                      onChange={(e) => setOrderType(e.target.value)}
                      className="tm-input py-2 text-xs"
                    >
                      <option value="MARKET">MARKET</option>
                      <option value="LIMIT">LIMIT</option>
                    </select>
                  </div>
                  <div>
                    <label htmlFor="quick-qty" className="mb-1 block text-xs font-medium text-slate-300">
                      Quantity
                    </label>
                    <input
                      id="quick-qty"
                      type="number"
                      min={1}
                      max={10000}
                      required
                      value={qty}
                      onChange={(e) => setQty(Math.max(1, Number(e.target.value) || 1))}
                      className="tm-input font-num py-2 text-xs"
                    />
                  </div>
                </div>

                {orderType === 'LIMIT' && (
                  <div>
                    <label htmlFor="quick-limit" className="mb-1 block text-xs font-medium text-slate-300">
                      Limit Price (₹)
                    </label>
                    <input
                      id="quick-limit"
                      type="number"
                      step="0.05"
                      min="1"
                      required
                      value={limitPrice}
                      onChange={(e) => setLimitPrice(e.target.value)}
                      placeholder={String(info.latest_price)}
                      className="tm-input font-num py-2 text-xs"
                    />
                  </div>
                )}

                {side === 'BUY' && (
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label htmlFor="quick-sl" className="mb-1 block text-[11px] text-slate-400">
                        Stop-Loss (opt.)
                      </label>
                      <input
                        id="quick-sl"
                        type="number"
                        step="0.05"
                        min="1"
                        value={stopLossPrice}
                        onChange={(e) => setStopLossPrice(e.target.value)}
                        placeholder="e.g. -5%"
                        className="tm-input font-num py-1.5 text-xs"
                      />
                    </div>
                    <div>
                      <label htmlFor="quick-tp" className="mb-1 block text-[11px] text-slate-400">
                        Take-Profit (opt.)
                      </label>
                      <input
                        id="quick-tp"
                        type="number"
                        step="0.05"
                        min="1"
                        value={takeProfitPrice}
                        onChange={(e) => setTakeProfitPrice(e.target.value)}
                        placeholder="e.g. +8%"
                        className="tm-input font-num py-1.5 text-xs"
                      />
                    </div>
                  </div>
                )}

                <div className="flex items-center justify-between text-xs text-slate-300">
                  <span>Estimated Value</span>
                  <span className="font-num font-semibold text-white">
                    {formatINR(effectivePrice * qty)}
                  </span>
                </div>

                {orderMsg && (
                  <div role="status" className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-2.5 text-xs text-emerald-200">
                    {orderMsg}
                  </div>
                )}
                {orderErr && (
                  <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-2.5 text-xs text-rose-200">
                    {orderErr}
                  </div>
                )}

                <button
                  type="submit"
                  disabled={ordering}
                  className={`w-full rounded-xl py-2.5 text-xs font-bold text-navy-950 transition disabled:opacity-50 ${
                    side === 'BUY'
                      ? 'bg-emerald-400 hover:bg-emerald-300'
                      : 'bg-rose-400 hover:bg-rose-300'
                  }`}
                >
                  {ordering ? 'Processing...' : `Submit Virtual ${orderType} ${side}`}
                </button>
              </form>
            )}
          </section>
        </div>
      </div>

      <DisclaimerBanner compact />
    </div>
  );
}
