import React from 'react';
import { AlertTriangle } from 'lucide-react';

export default function DisclaimerBanner({ compact = false }) {
  return (
    <div
      role="note"
      className={`rounded-xl border border-amber-500/30 bg-amber-500/10 text-amber-100 ${
        compact ? 'px-3.5 py-2 text-xs' : 'px-4 py-3 text-sm'
      }`}
    >
      <div className="flex items-start gap-2.5">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" aria-hidden="true" />
        <p className="leading-relaxed">
          <strong className="font-semibold text-amber-200">Experimental AI &amp; Paper Trading Only:</strong>{' '}
          All predictions are experimental statistical estimates from historical NSE/BSE data—not financial
          advice or guaranteed outcomes. Market quotes from Yahoo Finance may be delayed (~15 min), cached,
          or historical samples. Paper orders use virtual ₹ INR only.
        </p>
      </div>
    </div>
  );
}
