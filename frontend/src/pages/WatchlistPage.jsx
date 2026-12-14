import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Plus, Trash2 } from 'lucide-react';
import { api } from '../services/api';
import { formatINR, formatPct, pnlColorClass } from '../utils/format';
import DataSourceBadge from '../components/DataSourceBadge';
import DisclaimerBanner from '../components/DisclaimerBanner';
import ResponsiveTable from '../components/ResponsiveTable';
import SignalBadge from '../components/SignalBadge';
import { useLiveMarket } from '../context/LiveMarketContext';

export default function WatchlistPage() {
  const { refreshTick } = useLiveMarket();
  const [items, setItems] = useState([]);
  const [symbolInput, setSymbolInput] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [adding, setAdding] = useState(false);

  const loadWatchlist = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getWatchlist();
      setItems(data);
    } catch (err) {
      setError(err.message || 'Failed to load watchlist.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadWatchlist();
  }, [loadWatchlist, refreshTick]);

  const handleAdd = async (e) => {
    e.preventDefault();
    const clean = symbolInput.trim().toUpperCase();
    if (!clean) return;
    setError('');
    setAdding(true);
    try {
      const updated = await api.addToWatchlist(clean);
      setItems(updated);
      setSymbolInput('');
    } catch (err) {
      setError(err.message || `Could not add ${clean}.`);
    } finally {
      setAdding(false);
    }
  };

  const handleRemove = async (sym) => {
    try {
      const updated = await api.removeFromWatchlist(sym);
      setItems(updated);
    } catch (err) {
      setError(err.message || `Could not remove ${sym}.`);
    }
  };

  const columns = [
    {
      key: 'symbol',
      label: 'Stock',
      render: (w) => (
        <div>
          <Link
            to={`/stocks/${encodeURIComponent(w.symbol)}`}
            className="font-semibold text-sky-300 hover:underline"
          >
            {w.symbol}
          </Link>
          <div className="text-xs text-slate-400">{w.name}</div>
        </div>
      ),
    },
    {
      key: 'latest_price',
      label: 'Latest Available Price',
      align: 'right',
      render: (w) => <span className="font-num font-semibold">{formatINR(w.latest_price)}</span>,
    },
    {
      key: 'change_percent',
      label: 'Change',
      align: 'right',
      render: (w) => (
        <span className={`font-num font-semibold ${pnlColorClass(w.change)}`}>
          {formatINR(w.change, { signed: true })} ({formatPct(w.change_percent)})
        </span>
      ),
    },
    {
      key: 'ai_signal',
      label: 'AI Analysis (5D Exp.)',
      render: (w) =>
        w.ai_signal ? (
          <div className="flex items-center gap-2">
            <SignalBadge signal={w.ai_signal} size="sm" />
            {w.ai_confidence != null && (
              <span className="font-num text-xs text-slate-300">{w.ai_confidence.toFixed(1)}%</span>
            )}
          </div>
        ) : (
          <span className="text-xs text-slate-500">N/A</span>
        ),
    },
    {
      key: 'data_source',
      label: 'Data Source & Freshness',
      render: (w) => (
        <DataSourceBadge
          source={w.data_source}
          freshness={w.freshness_status}
          fetchedAt={w.fetched_at}
          notice={w.data_notice}
        />
      ),
    },
    {
      key: 'actions',
      label: 'Actions',
      align: 'right',
      render: (w) => (
        <div className="flex items-center justify-end gap-2">
          <Link
            to={`/stocks/${encodeURIComponent(w.symbol)}`}
            className="rounded-md border border-navy-700 bg-navy-800 px-2.5 py-1 text-xs font-medium text-slate-200 hover:border-sky-500/50"
          >
            Charts
          </Link>
          <button
            type="button"
            onClick={() => handleRemove(w.symbol)}
            aria-label={`Remove ${w.symbol} from watchlist`}
            className="rounded-md border border-rose-500/30 bg-rose-500/10 p-1.5 text-rose-300 hover:bg-rose-500/20"
          >
            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Indian Stock Watchlist</h1>
        <p className="text-sm text-slate-400">
          Auto-refreshing NSE (.NS) and BSE (.BO) equities with latest available prices and experimental AI signals.
        </p>
      </div>

      <DisclaimerBanner compact />

      <form
        onSubmit={handleAdd}
        className="flex flex-wrap items-center gap-3 rounded-xl border border-navy-700 bg-navy-900 p-4"
      >
        <label htmlFor="watchlist-symbol" className="text-xs font-medium text-slate-300">
          Add NSE/BSE Symbol:
        </label>
        <input
          id="watchlist-symbol"
          type="text"
          value={symbolInput}
          onChange={(e) => setSymbolInput(e.target.value)}
          placeholder="e.g. WIPRO.NS, SBIN.BO, ITC.NS"
          className="tm-input max-w-xs py-2 text-sm"
        />
        <button
          type="submit"
          disabled={adding || !symbolInput.trim()}
          className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-4 py-2 text-xs font-semibold text-navy-950 transition hover:bg-sky-400 disabled:opacity-50"
        >
          <Plus className="h-4 w-4" aria-hidden="true" />
          <span>{adding ? 'Adding...' : 'Add to Watchlist'}</span>
        </button>
      </form>

      {error && (
        <div role="alert" className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-3.5 text-sm text-rose-200">
          {error}
        </div>
      )}

      {loading && items.length === 0 ? (
        <div className="py-12 text-center text-sm text-slate-400">Loading watchlist &amp; AI signals...</div>
      ) : (
        <ResponsiveTable
          caption="User watchlist with latest available prices and AI analysis"
          columns={columns}
          rows={items}
          emptyMessage="Your watchlist is empty. Add any NSE (.NS) or BSE (.BO) symbol above."
        />
      )}
    </div>
  );
}
