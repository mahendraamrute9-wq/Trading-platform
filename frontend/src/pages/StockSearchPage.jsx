import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, Search } from 'lucide-react';
import { api } from '../services/api';

export default function StockSearchPage() {
  const [query, setQuery] = useState('');
  const [exchange, setExchange] = useState('');
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(true);
  const [customSymbol, setCustomSymbol] = useState('');
  const navigate = useNavigate();

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .searchStocks(query, exchange)
      .then((data) => {
        if (active) setResults(data);
      })
      .catch(() => {
        if (active) setResults([]);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [query, exchange]);

  const handleDirectLookup = (e) => {
    e.preventDefault();
    const sym = (customSymbol || query).trim().toUpperCase();
    if (!sym) return;
    const normalized = sym.endsWith('.NS') || sym.endsWith('.BO') ? sym : `${sym}.NS`;
    navigate(`/stocks/${encodeURIComponent(normalized)}`);
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Indian Stock Search (NSE &amp; BSE)</h1>
        <p className="text-sm text-slate-400">
          Search popular NSE (.NS) and BSE (.BO) equities or look up any valid Yahoo Finance Indian ticker.
        </p>
      </div>

      <div className="grid gap-4 rounded-xl border border-navy-700 bg-navy-900 p-4 sm:grid-cols-3">
        <div className="relative sm:col-span-2">
          <label htmlFor="stock-search" className="sr-only">
            Search Indian stocks by name, ticker, or sector
          </label>
          <Search
            className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400"
            aria-hidden="true"
          />
          <input
            id="stock-search"
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search RELIANCE.NS, TCS, Infosys, Banking..."
            className="tm-input pl-9"
          />
        </div>

        <div className="flex gap-2">
          {['', 'NSE', 'BSE'].map((ex) => (
            <button
              key={ex || 'ALL'}
              type="button"
              onClick={() => setExchange(ex)}
              className={`flex-1 rounded-lg border px-3 py-2 text-xs font-semibold transition ${
                exchange === ex
                  ? 'border-sky-400 bg-sky-500/15 text-sky-300'
                  : 'border-navy-700 bg-navy-950 text-slate-300 hover:bg-navy-800'
              }`}
            >
              {ex || 'All'}
            </button>
          ))}
        </div>
      </div>

      <form
        onSubmit={handleDirectLookup}
        className="flex flex-wrap items-center gap-3 rounded-xl border border-navy-700 bg-navy-900/70 p-4"
      >
        <label htmlFor="direct-ticker" className="text-xs font-medium text-slate-300">
          Direct NSE/BSE Ticker Lookup:
        </label>
        <input
          id="direct-ticker"
          type="text"
          value={customSymbol}
          onChange={(e) => setCustomSymbol(e.target.value)}
          placeholder="e.g. TATAMOTORS.NS or ITC.BO"
          className="tm-input max-w-xs py-1.5 text-sm"
        />
        <button
          type="submit"
          className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-4 py-2 text-xs font-semibold text-navy-950 transition hover:bg-sky-400"
        >
          <span>Analyse Ticker</span>
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </form>

      {loading ? (
        <div className="py-12 text-center text-sm text-slate-400">Loading Indian stocks...</div>
      ) : results.length === 0 ? (
        <div className="rounded-xl border border-navy-700 bg-navy-900 p-8 text-center text-sm text-slate-400">
          No catalog matches for &ldquo;{query}&rdquo;. Use Direct Ticker Lookup above to fetch any
          valid <code className="text-sky-300">.NS</code> or <code className="text-sky-300">.BO</code>{' '}
          symbol via Yahoo Finance.
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {results.map((stock) => (
            <Link
              key={stock.symbol}
              to={`/stocks/${encodeURIComponent(stock.symbol)}`}
              className="group flex flex-col justify-between rounded-xl border border-navy-700 bg-navy-900 p-5 transition hover:border-sky-500/60"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-base font-bold text-white group-hover:text-sky-300">
                    {stock.symbol}
                  </span>
                  <span className="rounded-md bg-navy-800 px-2 py-0.5 text-xs font-semibold text-sky-300">
                    {stock.exchange}
                  </span>
                </div>
                <p className="mt-1 text-sm text-slate-300">{stock.name}</p>
              </div>
              <div className="mt-4 flex items-center justify-between border-t border-navy-800 pt-3 text-xs text-slate-400">
                <span>{stock.sector}</span>
                <span className="inline-flex items-center gap-1 text-sky-400">
                  Charts &amp; AI <ArrowRight className="h-3 w-3" aria-hidden="true" />
                </span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
