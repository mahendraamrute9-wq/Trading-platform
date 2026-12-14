import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Briefcase, RefreshCw, ShieldCheck, TrendingUp, Wallet } from 'lucide-react';
import { api } from '../services/api';
import { formatINR, formatPct, pnlColorClass } from '../utils/format';
import DisclaimerBanner from '../components/DisclaimerBanner';
import DataSourceBadge from '../components/DataSourceBadge';
import SignalBadge from '../components/SignalBadge';
import { useAuth } from '../context/AuthContext';
import { useLiveMarket } from '../context/LiveMarketContext';

export default function DashboardPage() {
  const { user, refreshUser } = useAuth();
  const { refreshTick, lastUpdateAt } = useLiveMarket();
  const [portfolio, setPortfolio] = useState(null);
  const [watchlist, setWatchlist] = useState([]);
  const [overview, setOverview] = useState([]);
  const [aiHistory, setAiHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [pf, wl, ov, myAi] = await Promise.all([
        api.getPortfolio(),
        api.getWatchlist(),
        api.getMarketOverview(),
        api.getMyAIHistory(6).catch(() => []),
      ]);
      setPortfolio(pf);
      setWatchlist(wl);
      setOverview(ov);
      setAiHistory(myAi);
      await refreshUser();
    } catch (err) {
      setError(err.message || 'Failed to load dashboard data.');
    } finally {
      setLoading(false);
    }
  }, [refreshUser]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard, refreshTick]);

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">
            Welcome back, {user?.full_name?.split(' ')[0] || 'Trader'}
          </h1>
          <p className="text-sm text-slate-400">
            Auto-updating every 60 seconds • Virtual INR portfolio, Indian market overview, and AI watchlist signals
          </p>
        </div>
        <div className="flex items-center gap-3">
          {lastUpdateAt && (
            <span className="font-num hidden text-xs text-slate-400 sm:inline">
              Synced: {new Date(lastUpdateAt).toLocaleTimeString('en-IN')}
            </span>
          )}
          <button
            type="button"
            onClick={loadDashboard}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-lg border border-navy-700 bg-navy-900 px-3.5 py-2 text-xs font-medium text-slate-200 transition hover:bg-navy-800 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
            <span>Refresh Now</span>
          </button>
        </div>
      </div>

      <DisclaimerBanner compact />

      {error && (
        <div role="alert" className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">
          {error}
        </div>
      )}

      {/* KPI Cards */}
      <section aria-label="Virtual portfolio summary" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <div className="flex items-center justify-between text-xs font-medium text-slate-400">
            <span>Total Virtual Balance</span>
            <Wallet className="h-4 w-4 text-sky-400" aria-hidden="true" />
          </div>
          <div className="font-num mt-2 text-2xl font-bold text-white">
            {portfolio ? formatINR(portfolio.virtual_balance) : '—'}
          </div>
          <div className="mt-1 text-xs text-slate-400">
            Available: <span className="font-num text-emerald-300">{portfolio ? formatINR(portfolio.available_funds) : '—'}</span>
            {portfolio?.reserved_funds > 0 && (
              <span> • Reserved: {formatINR(portfolio.reserved_funds)}</span>
            )}
          </div>
        </div>

        <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <div className="flex items-center justify-between text-xs font-medium text-slate-400">
            <span>Total Portfolio Value</span>
            <Briefcase className="h-4 w-4 text-emerald-400" aria-hidden="true" />
          </div>
          <div className="font-num mt-2 text-2xl font-bold text-white">
            {portfolio ? formatINR(portfolio.total_portfolio_value) : '—'}
          </div>
          <div className="mt-1 text-xs text-slate-400">
            Invested: <span className="font-num text-slate-200">{portfolio ? formatINR(portfolio.invested_value) : '—'}</span> •{' '}
            <span className={`font-num font-medium ${pnlColorClass(portfolio?.total_return_pct)}`}>
              {portfolio ? formatPct(portfolio.total_return_pct) : '—'}
            </span>
          </div>
        </div>

        <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <div className="flex items-center justify-between text-xs font-medium text-slate-400">
            <span>Total Profit / Loss</span>
            <TrendingUp className="h-4 w-4 text-sky-400" aria-hidden="true" />
          </div>
          <div className={`font-num mt-2 text-2xl font-bold ${pnlColorClass(portfolio?.total_pnl)}`}>
            {portfolio ? formatINR(portfolio.total_pnl, { signed: true }) : '—'}
          </div>
          <div className="mt-1 text-xs text-slate-400">
            Daily: <span className={`font-num ${pnlColorClass(portfolio?.daily_simulated_pnl)}`}>
              {portfolio ? formatINR(portfolio.daily_simulated_pnl, { signed: true }) : '—'}
            </span>
          </div>
        </div>

        <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <div className="flex items-center justify-between text-xs font-medium text-slate-400">
            <span>Risk Exposure &amp; P&amp;L Split</span>
            <ShieldCheck className="h-4 w-4 text-sky-400" aria-hidden="true" />
          </div>
          <div className="font-num mt-2 text-xl font-bold text-white">
            {portfolio ? `${portfolio.portfolio_exposure_pct.toFixed(1)}% Invested` : '—'}
          </div>
          <div className="mt-1 text-xs text-slate-400">
            Unrl: <span className={`font-num ${pnlColorClass(portfolio?.unrealised_pnl)}`}>
              {portfolio ? formatINR(portfolio.unrealised_pnl, { signed: true }) : '—'}
            </span>{' '}
            • Real: <span className={`font-num ${pnlColorClass(portfolio?.realised_pnl)}`}>
              {portfolio ? formatINR(portfolio.realised_pnl, { signed: true }) : '—'}
            </span>
          </div>
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Market Overview */}
        <section className="rounded-xl border border-navy-700 bg-navy-900 p-5 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-lg font-semibold text-white">Indian Market Overview (NSE &amp; BSE)</h2>
              <p className="text-xs text-slate-400">
                Delayed / cached / historical reference quotes — click any ticker for charts &amp; AI
              </p>
            </div>
            <Link to="/stocks" className="text-xs font-medium text-sky-400 hover:underline">
              Search all stocks →
            </Link>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            {overview.map((item) => {
              const isIndex = item.symbol.startsWith('^');
              return (
                <Link
                  key={item.symbol}
                  to={isIndex ? '/stocks' : `/stocks/${encodeURIComponent(item.symbol)}`}
                  className="flex items-center justify-between rounded-xl border border-navy-700 bg-navy-950/70 p-3.5 transition hover:border-sky-500/50"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="truncate font-semibold text-white">{item.symbol}</span>
                      <span className="rounded bg-navy-800 px-1.5 py-0.5 text-[10px] font-medium text-slate-300">
                        {item.exchange}
                      </span>
                    </div>
                    <div className="truncate text-xs text-slate-400">{item.name}</div>
                    <div className="mt-1.5">
                      <DataSourceBadge
                        source={item.data_source}
                        freshness={item.freshness_status}
                        fetchedAt={item.fetched_at}
                        notice={item.data_notice}
                      />
                    </div>
                  </div>
                  <div className="ml-3 shrink-0 text-right">
                    <div className="font-num text-sm font-semibold text-white">
                      {isIndex ? item.latest_price.toLocaleString('en-IN') : formatINR(item.latest_price)}
                    </div>
                    <div className={`font-num text-xs font-medium ${pnlColorClass(item.change)}`}>
                      {formatPct(item.change_percent)}
                    </div>
                    <div className="mt-1 text-[10px] text-slate-500">{item.last_bar_date}</div>
                  </div>
                </Link>
              );
            })}
          </div>
        </section>

        {/* Watchlist Snapshot */}
        <section className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-lg font-semibold text-white">Watchlist &amp; AI Signals</h2>
            <Link to="/watchlist" className="text-xs font-medium text-sky-400 hover:underline">
              Manage →
            </Link>
          </div>

          {watchlist.length === 0 ? (
            <p className="text-sm text-slate-400">Your watchlist is empty. Add Indian stocks to track.</p>
          ) : (
            <div className="space-y-3">
              {watchlist.map((w) => (
                <Link
                  key={w.symbol}
                  to={`/stocks/${encodeURIComponent(w.symbol)}`}
                  className="flex items-center justify-between rounded-xl border border-navy-700 bg-navy-950/70 p-3 transition hover:border-sky-500/50"
                >
                  <div className="min-w-0">
                    <div className="font-semibold text-white">{w.symbol}</div>
                    <div className="font-num text-xs text-slate-300">
                      {formatINR(w.latest_price)}{' '}
                      <span className={pnlColorClass(w.change_percent)}>{formatPct(w.change_percent)}</span>
                    </div>
                    <div className="mt-1 text-[10px] text-slate-500">
                      {w.freshness_status} • {w.last_bar_date}
                    </div>
                  </div>
                  <div className="flex flex-col items-end gap-1">
                    {w.ai_signal ? (
                      <SignalBadge signal={w.ai_signal} size="sm" />
                    ) : (
                      <span className="text-xs text-slate-500">N/A</span>
                    )}
                    {w.ai_confidence != null && (
                      <span className="font-num text-[11px] text-slate-400">
                        {w.ai_confidence.toFixed(1)}% conf (exp.)
                      </span>
                    )}
                  </div>
                </Link>
              ))}
            </div>
          )}

          <Link
            to="/trade"
            className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-xl border border-sky-500/40 bg-sky-500/10 py-2.5 text-sm font-medium text-sky-300 transition hover:bg-sky-500/20"
          >
            <span>Open Paper Trading Terminal</span>
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
        </section>
      </div>

      {/* Saved User AI Prediction History */}
      <section className="rounded-xl border border-navy-700 bg-navy-900 p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-lg font-semibold text-white">Your Recent AI Prediction History</h2>
            <p className="text-xs text-slate-400">
              Private experimental signal snapshots saved to your account so you can continue where you left off.
            </p>
          </div>
          <Link to="/stocks" className="text-xs font-medium text-sky-400 hover:underline">
            Run new analysis →
          </Link>
        </div>

        {aiHistory.length === 0 ? (
          <p className="text-xs text-slate-400">
            No saved AI analyses yet. Open any stock page to generate and save a Random Forest prediction.
          </p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {aiHistory.map((item) => (
              <Link
                key={item.id}
                to={`/stocks/${encodeURIComponent(item.symbol)}`}
                className="flex items-center justify-between rounded-xl border border-navy-700 bg-navy-950/70 p-3 transition hover:border-sky-500/50"
              >
                <div>
                  <div className="font-semibold text-white">{item.symbol}</div>
                  <div className="font-num text-xs text-slate-400">
                    {formatINR(item.latest_close)} • {item.horizon_days}D • {item.as_of_date}
                  </div>
                </div>
                <div className="text-right">
                  <SignalBadge signal={item.signal} size="sm" />
                  <div className="font-num mt-1 text-[11px] text-slate-400">
                    {Number(item.confidence).toFixed(1)}% conf
                  </div>
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
