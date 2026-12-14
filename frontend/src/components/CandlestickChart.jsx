import React, { useEffect, useRef } from 'react';
import { createChart, CrosshairMode } from 'lightweight-charts';

export default function CandlestickChart({
  bars = [],
  showSma20 = true,
  showEma20 = true,
  showSma50 = false,
  height = 420,
}) {
  const containerRef = useRef(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || bars.length === 0) return;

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
      crosshair: {
        mode: CrosshairMode.Normal,
      },
      rightPriceScale: {
        borderColor: '#1a2540',
      },
      timeScale: {
        borderColor: '#1a2540',
        timeVisible: true,
      },
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: '#10b981',
      downColor: '#f43f5e',
      borderVisible: false,
      wickUpColor: '#34d399',
      wickDownColor: '#fb7185',
    });

    candleSeries.setData(
      bars.map((b) => ({
        time: b.time,
        open: b.open,
        high: b.high,
        low: b.low,
        close: b.close,
      }))
    );

    const volumeSeries = chart.addHistogramSeries({
      priceFormat: { type: 'volume' },
      priceScaleId: '',
    });
    volumeSeries.priceScale().applyOptions({
      scaleMargins: { top: 0.78, bottom: 0 },
    });
    volumeSeries.setData(
      bars.map((b) => ({
        time: b.time,
        value: b.volume,
        color: b.close >= b.open ? 'rgba(16, 185, 129, 0.35)' : 'rgba(244, 63, 94, 0.35)',
      }))
    );

    if (showSma20) {
      const sma20 = chart.addLineSeries({
        color: '#38bdf8',
        lineWidth: 1.5,
        title: 'SMA 20',
      });
      sma20.setData(
        bars.filter((b) => b.sma_20 != null).map((b) => ({ time: b.time, value: b.sma_20 }))
      );
    }

    if (showEma20) {
      const ema20 = chart.addLineSeries({
        color: '#f59e0b',
        lineWidth: 1.5,
        title: 'EMA 20',
      });
      ema20.setData(
        bars.filter((b) => b.ema_20 != null).map((b) => ({ time: b.time, value: b.ema_20 }))
      );
    }

    if (showSma50) {
      const sma50 = chart.addLineSeries({
        color: '#c084fc',
        lineWidth: 1.5,
        title: 'SMA 50',
      });
      sma50.setData(
        bars.filter((b) => b.sma_50 != null).map((b) => ({ time: b.time, value: b.sma_50 }))
      );
    }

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
  }, [bars, showSma20, showEma20, showSma50, height]);

  return (
    <div
      ref={containerRef}
      className="w-full overflow-hidden rounded-lg"
      aria-label="Interactive candlestick price and volume chart"
    />
  );
}
