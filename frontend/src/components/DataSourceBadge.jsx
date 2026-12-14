import React from 'react';
import { Clock, Database, FileSpreadsheet } from 'lucide-react';

const SOURCE_CONFIG = {
  yfinance_delayed: {
    label: 'Delayed • Yahoo Finance (~15m)',
    icon: Clock,
    cls: 'border-sky-500/30 bg-sky-500/10 text-sky-300',
  },
  sqlite_cache: {
    label: 'Cached • Yahoo Finance',
    icon: Database,
    cls: 'border-amber-500/30 bg-amber-500/10 text-amber-300',
  },
  sample_historical_csv: {
    label: 'Historical Sample • Offline CSV',
    icon: FileSpreadsheet,
    cls: 'border-purple-500/30 bg-purple-500/10 text-purple-300',
  },
};

export default function DataSourceBadge({ source, notice }) {
  const cfg = SOURCE_CONFIG[source] || SOURCE_CONFIG.sqlite_cache;
  const Icon = cfg.icon;
  return (
    <span
      title={notice || cfg.label}
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${cfg.cls}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{cfg.label}</span>
    </span>
  );
}
