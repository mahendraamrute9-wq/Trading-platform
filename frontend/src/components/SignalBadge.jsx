import React from 'react';
import { ArrowDownRight, ArrowUpRight, Minus } from 'lucide-react';

const SIGNAL_STYLES = {
  BUY: {
    cls: 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300',
    Icon: ArrowUpRight,
  },
  SELL: {
    cls: 'border-rose-500/40 bg-rose-500/15 text-rose-300',
    Icon: ArrowDownRight,
  },
  HOLD: {
    cls: 'border-amber-500/40 bg-amber-500/15 text-amber-300',
    Icon: Minus,
  },
};

export default function SignalBadge({ signal, size = 'md' }) {
  const cfg = SIGNAL_STYLES[signal] || SIGNAL_STYLES.HOLD;
  const { Icon } = cfg;
  const padding = size === 'sm' ? 'px-2 py-0.5 text-xs' : 'px-3 py-1 text-sm';

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-md border font-semibold tracking-wide ${padding} ${cfg.cls}`}
    >
      <Icon className={size === 'sm' ? 'h-3.5 w-3.5' : 'h-4 w-4'} aria-hidden="true" />
      <span>{signal}</span>
    </span>
  );
}
