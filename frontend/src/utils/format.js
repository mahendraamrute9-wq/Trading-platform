export function formatINR(value, options = {}) {
  const num = Number(value ?? 0);
  const { signed = false, decimals = 2 } = options;
  const absFormatted = new Intl.NumberFormat('en-IN', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(Math.abs(num));

  if (signed) {
    const sign = num > 0 ? '+' : num < 0 ? '-' : '';
    return `${sign}₹${absFormatted}`;
  }
  return num < 0 ? `-₹${absFormatted}` : `₹${absFormatted}`;
}

export function formatPct(value, signed = true) {
  const num = Number(value ?? 0);
  const fixed = Math.abs(num).toFixed(2);
  if (!signed) return `${num.toFixed(2)}%`;
  const sign = num > 0 ? '+' : num < 0 ? '-' : '';
  return `${sign}${fixed}%`;
}

export function formatVolume(vol) {
  const num = Number(vol ?? 0);
  if (num >= 1e7) return `${(num / 1e7).toFixed(2)} Cr`;
  if (num >= 1e5) return `${(num / 1e5).toFixed(2)} L`;
  if (num >= 1e3) return `${(num / 1e3).toFixed(1)} K`;
  return String(Math.round(num));
}

export function pnlColorClass(value) {
  const num = Number(value ?? 0);
  if (num > 0) return 'text-emerald-400';
  if (num < 0) return 'text-rose-400';
  return 'text-slate-300';
}
