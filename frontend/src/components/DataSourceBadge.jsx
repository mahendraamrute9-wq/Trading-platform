import React from 'react';
import { Clock, Database, FileSpreadsheet, AlertCircle } from 'lucide-react';

const SOURCE_CONFIG = {
  yfinance_delayed: {
    label: 'Yahoo Finance (Delayed ~15m)',
    icon: Clock,
    cls: 'border-sky-500/30 bg-sky-500/10 text-sky-300',
  },
  sqlite_cache: {
    label: 'Cached • Yahoo Finance',
    icon: Database,
    cls: 'border-amber-500/30 bg-amber-500/10 text-amber-300',
  },
  sample_historical_csv: {
    label: 'Historical Sample • CSV',
    icon: FileSpreadsheet,
    cls: 'border-purple-500/30 bg-purple-500/10 text-purple-300',
  },
};

const FRESHNESS_STYLES = {
  DELAYED: 'bg-sky-500/20 text-sky-200',
  CACHED: 'bg-amber-500/20 text-amber-200',
  STALE: 'bg-rose-500/20 text-rose-200',
  HISTORICAL: 'bg-purple-500/20 text-purple-200',
};

export default function DataSourceBadge({ source, freshness, fetchedAt, notice }) {
  const cfg = SOURCE_CONFIG[source] || SOURCE_CONFIG.sqlite_cache;
  const Icon = freshness === 'STALE' ? AlertCircle : cfg.icon;
  const freshnessText = freshness || (source === 'yfinance_delayed' ? 'DELAYED' : source === 'sample_historical_csv' ? 'HISTORICAL' : 'CACHED');
  const freshnessCls = FRESHNESS_STYLES[freshnessText] || FRESHNESS_STYLES.CACHED;

  const formattedTime = fetchedAt
    ? new Date(fetchedAt).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
    : null;

  return (
    <span
      title={notice || cfg.label}
      className={`inline-flex flex-wrap items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${cfg.cls}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{cfg.label}</span>
      <span className={`rounded px-1.5 py-0.2 text-[10px] font-bold uppercase ${freshnessCls}`}>
        {freshnessText}
      </span>
      {formattedTime && <span className="font-num text-[10px] opacity-80">{formattedTime}</span>}
    </span>
  );
}
