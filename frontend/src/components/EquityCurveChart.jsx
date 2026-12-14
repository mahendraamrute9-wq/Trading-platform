import React, { useEffect, useRef } from 'react';
import { createChart } from 'lightweight-charts';

export default function EquityCurveChart({ points = [], height = 320 }) {
  const containerRef = useRef(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || points.length === 0) return;

    const chart = createChart(el, {
      width: el.clientWidth,
      height,
      layout: {
        background: { color: '#0b1120' },
        textColor: '#94a3b8',
      },
      grid: {
        vertLines: { color: 'rgba(38, 53, 89, 0.35)' },
        horzLines: { color: 'rgba(38, 53, 89, 0.35)' },
      },
      rightPriceScale: { borderColor: '#1a2540' },
      timeScale: { borderColor: '#1a2540' },
    });

    const stratSeries = chart.addAreaSeries({
      lineColor: '#10b981',
      topColor: 'rgba(16, 185, 129, 0.28)',
      bottomColor: 'rgba(16, 185, 129, 0.02)',
      lineWidth: 2,
      title: 'AI Strategy (net of costs)',
    });
    stratSeries.setData(points.map((p) => ({ time: p.time, value: p.strategy_equity })));

    const benchSeries = chart.addLineSeries({
      color: '#38bdf8',
      lineWidth: 2,
      lineStyle: 2,
      title: 'Buy & Hold',
    });
    benchSeries.setData(points.map((p) => ({ time: p.time, value: p.benchmark_equity })));

    chart.timeScale().fitContent();

    const ro = new ResizeObserver((entries) => {
      for (const entry of entries) {
        if (entry.contentRect.width > 0) {
          chart.applyOptions({ width: entry.contentRect.width });
        }
      }
    });
    ro.observe(el);

    return () => {
      ro.disconnect();
      chart.remove();
    };
  }, [points, height]);

  return (
    <div
      ref={containerRef}
      className="w-full overflow-hidden rounded-lg"
      aria-label="Backtest equity curve comparing AI strategy to buy and hold"
    />
  );
}
