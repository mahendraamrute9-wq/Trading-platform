import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { BarChart3, CheckCircle2, XCircle } from 'lucide-react';
import { api } from '../services/api';
import { formatINR, formatPct, pnlColorClass } from '../utils/format';
import DataSourceBadge from '../components/DataSourceBadge';
import DisclaimerBanner from '../components/DisclaimerBanner';
import EquityCurveChart from '../components/EquityCurveChart';
import ResponsiveTable from '../components/ResponsiveTable';
import SignalBadge from '../components/SignalBadge';

export default function AIPerformancePage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [catalog, setCatalog] = useState([]);
  const [symbol, setSymbol] = useState(searchParams.get('symbol') || 'RELIANCE.NS');
  const [horizon, setHorizon] = useState(5);
  const [txCostBps, setTxCostBps] = useState(10);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    api.searchStocks('').then(setCatalog).catch(() => {});
  }, []);

  const loadPerformance = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.getAIPerformance(symbol, horizon, txCostBps);
      setData(res);
    } catch (err) {
      setError(err.message || 'Could not run walk-forward backtest.');
    } finally {
      setLoading(false);
    }
  }, [symbol, horizon, txCostBps]);

  useEffect(() => {
    loadPerformance();
  }, [loadPerformance]);

  const handleSymbolChange = (nextSym) => {
    setSymbol(nextSym);
    setSearchParams({ symbol: nextSym });
  };

  const recentCols = [
    { key: 'date', label: 'Signal Date', render: (r) => <span className="font-num">{r.date}</span> },
    { key: 'signal', label: 'Signal', render: (r) => <SignalBadge signal={r.signal} size="sm" /> },
    {
      key: 'predicted_direction',
      label: 'Predicted',
      render: (r) => (
        <span className={`font-semibold ${r.predicted_direction === 'UP' ? 'text-emerald-400' : 'text-rose-400'}`}>
          {r.predicted_direction} ({r.prob_up.toFixed(1)}%)
        </span>
      ),
    },
    {
      key: 'actual_direction',
      label: 'Actual',
      render: (r) => (
        <span className={`font-semibold ${r.actual_direction === 'UP' ? 'text-emerald-400' : 'text-rose-400'}`}>
          {r.actual_direction} ({formatPct(r.actual_return_pct)})
        </span>
      ),
    },
    {
      key: 'entry_close',
      label: 'Entry → Exit',
      align: 'right',
      render: (r) => (
        <span className="font-num text-xs">
          {formatINR(r.entry_close)} → {formatINR(r.exit_close)}
        </span>
      ),
    },
    {
      key: 'correct',
      label: 'Outcome',
      align: 'right',
      render: (r) =>
        r.correct ? (
          <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-400">
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" /> Correct
          </span>
        ) : (
          <span className="inline-flex items-center gap-1 text-xs font-semibold text-rose-400">
            <XCircle className="h-3.5 w-3.5" aria-hidden="true" /> Incorrect
          </span>
        ),
    },
  ];

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <BarChart3 className="h-6 w-6 text-sky-400" aria-hidden="true" />
            <h1 className="text-2xl font-bold text-white">AI Performance &amp; Backtesting</h1>
          </div>
          <p className="mt-1 text-sm text-slate-400">
            Chronological walk-forward out-of-sample evaluation (strictly zero look-ahead bias) with explicit transaction costs.
          </p>
        </div>

        {data && (
          <DataSourceBadge
            source={data.data_source}
            freshness={data.freshness_status}
            notice={data.data_notice}
          />
        )}
      </div>

      <DisclaimerBanner compact />

      {/* Controls */}
      <div className="grid gap-4 rounded-xl border border-navy-700 bg-navy-900 p-4 sm:grid-cols-3">
        <div>
          <label htmlFor="perf-symbol" className="mb-1 block text-xs font-medium text-slate-300">
            Indian Stock Symbol
          </label>
          <select
            id="perf-symbol"
            value={symbol}
            onChange={(e) => handleSymbolChange(e.target.value)}
            className="tm-input py-2 text-sm"
          >
            {(catalog.length ? catalog : [{ symbol: 'RELIANCE.NS', name: 'Reliance Industries Ltd' }]).map((s) => (
              <option key={s.symbol} value={s.symbol}>
                {s.symbol} — {s.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="perf-horizon" className="mb-1 block text-xs font-medium text-slate-300">
            Prediction Horizon
          </label>
          <select
            id="perf-horizon"
            value={horizon}
            onChange={(e) => setHorizon(Number(e.target.value))}
            className="tm-input py-2 text-sm"
          >
            <option value={3}>3 Trading Days</option>
            <option value={5}>5 Trading Days</option>
            <option value={10}>10 Trading Days</option>
          </select>
        </div>

        <div>
          <label htmlFor="perf-tx-cost" className="mb-1 block text-xs font-medium text-slate-300">
            Simulated Transaction Cost (bps per side)
          </label>
          <input
            id="perf-tx-cost"
            type="number"
            min={0}
            max={100}
            step={1}
            value={txCostBps}
            onChange={(e) => setTxCostBps(Math.max(0, Math.min(100, Number(e.target.value) || 0)))}
            className="tm-input font-num py-2 text-sm"
          />
          <span className="mt-1 block text-[11px] text-slate-400">
            {txCostBps} bps = {(txCostBps / 100).toFixed(2)}% per BUY/SELL (brokerage + STT estimate)
          </span>
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">
          {error}
        </div>
      )}

      {loading && !data ? (
        <div className="py-12 text-center text-sm text-slate-400">
          Running walk-forward Random Forest evaluation &amp; backtest...
        </div>
      ) : (
        data && (
          <>
            {/* Classification & Confusion Matrix */}
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
              <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
                <div className="text-xs text-slate-400">Out-of-Sample Accuracy</div>
                <div className="font-num mt-1 text-2xl font-bold text-white">
                  {data.accuracy_pct.toFixed(1)}%
                </div>
                <div className="mt-1 text-xs text-slate-400">
                  <span className="text-emerald-400">{data.correct_predictions} right</span> /{' '}
                  <span className="text-rose-400">{data.incorrect_predictions} wrong</span>
                </div>
              </div>
              <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
                <div className="text-xs text-slate-400">Precision (UP)</div>
                <div className="font-num mt-1 text-2xl font-bold text-white">
                  {data.precision_pct.toFixed(1)}%
                </div>
              </div>
              <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
                <div className="text-xs text-slate-400">Recall (UP)</div>
                <div className="font-num mt-1 text-2xl font-bold text-white">
                  {data.recall_pct.toFixed(1)}%
                </div>
              </div>
              <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
                <div className="text-xs text-slate-400">F1 Score / ROC-AUC</div>
                <div className="font-num mt-1 text-xl font-bold text-white">
                  {data.f1_pct.toFixed(1)}%{' '}
                  <span className="text-sm font-normal text-slate-400">
                    / {data.roc_auc != null ? data.roc_auc.toFixed(3) : 'N/A'}
                  </span>
                </div>
              </div>
              <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
                <div className="text-xs text-slate-400">Confusion Matrix</div>
                <div className="font-num mt-1.5 grid grid-cols-2 gap-1 text-[11px]">
                  <span className="text-emerald-400">TU: {data.confusion_matrix.true_up}</span>
                  <span className="text-rose-400">FU: {data.confusion_matrix.false_up}</span>
                  <span className="text-emerald-400">TD: {data.confusion_matrix.true_down}</span>
                  <span className="text-rose-400">FD: {data.confusion_matrix.false_down}</span>
                </div>
              </div>
            </div>

            {/* Equity Curve + Backtest Summary */}
            <div className="grid gap-6 lg:grid-cols-3">
              <div className="rounded-xl border border-navy-700 bg-navy-900 p-5 lg:col-span-2">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-lg font-semibold text-white">
                      Backtest Equity Curve ({data.symbol})
                    </h2>
                    <p className="text-xs text-slate-400">
                      Green: AI Strategy (after {data.backtest.transaction_cost_bps} bps tx costs) • Dashed Blue: Buy &amp; Hold
                    </p>
                  </div>
                </div>
                <EquityCurveChart points={data.equity_curve} />
              </div>

              <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
                <h2 className="text-lg font-semibold text-white">Backtest Metrics</h2>
                <dl className="mt-4 space-y-2.5 text-sm">
                  {[
                    ['Initial Capital', formatINR(data.backtest.initial_capital)],
                    ['Final Strategy Equity', formatINR(data.backtest.final_strategy_equity)],
                    ['Strategy Return', formatPct(data.backtest.strategy_return_pct), pnlColorClass(data.backtest.strategy_return_pct)],
                    ['Buy & Hold Return', formatPct(data.backtest.benchmark_return_pct), pnlColorClass(data.backtest.benchmark_return_pct)],
                    ['Net Profit', formatINR(data.backtest.net_profit, { signed: true }), pnlColorClass(data.backtest.net_profit)],
                    ['Total Closed Trades', String(data.backtest.total_trades)],
                    ['Win Rate', `${data.backtest.win_rate_pct.toFixed(1)}%`],
                    ['Max Drawdown', `-${data.backtest.max_drawdown_pct.toFixed(2)}%`, 'text-rose-400'],
                    ['Annualized Sharpe', String(data.backtest.sharpe_ratio)],
                    ['Transaction Costs Paid', formatINR(data.backtest.total_transaction_costs), 'text-amber-300'],
                  ].map(([k, v, cls]) => (
                    <div key={k} className="flex items-center justify-between border-b border-navy-800 pb-2">
                      <dt className="text-xs text-slate-400">{k}</dt>
                      <dd className={`font-num text-sm font-semibold ${cls || 'text-white'}`}>{v}</dd>
                    </div>
                  ))}
                </dl>
              </div>
            </div>

            {/* Recent Out-of-Sample Predictions */}
            <section className="space-y-3">
              <h2 className="text-lg font-semibold text-white">
                Recent Out-of-Sample Predictions vs Actual Outcomes
              </h2>
              <ResponsiveTable
                caption="Recent out-of-sample AI predictions compared with actual returns"
                columns={recentCols}
                rows={data.recent_predictions}
              />
            </section>
          </>
        )
      )}
    </div>
  );
}
