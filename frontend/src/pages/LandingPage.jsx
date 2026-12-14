import React from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  BarChart3,
  BrainCircuit,
  Briefcase,
  CheckCircle2,
  ShieldCheck,
  TrendingUp,
} from 'lucide-react';
import DisclaimerBanner from '../components/DisclaimerBanner';
import { useAuth } from '../context/AuthContext';

const FEATURES = [
  {
    icon: BrainCircuit,
    title: 'Random Forest AI Engine',
    desc: 'Analyses historical NSE & BSE prices using causal RSI(14), MACD, SMA, EMA, and volatility features with strict chronological walk-forward training—zero look-ahead bias.',
  },
  {
    icon: Briefcase,
    title: '₹1,00,000 Virtual Paper Trading',
    desc: 'Practise BUY and SELL orders using virtual INR. Tracks weighted-average purchase price, holdings, realised & unrealised P&L, and full order history with zero financial risk.',
  },
  {
    icon: BarChart3,
    title: 'Transparent Backtesting',
    desc: 'Inspect out-of-sample directional accuracy, confusion matrices, Sharpe ratio, max drawdown, and strategy equity curves net of configurable transaction costs.',
  },
  {
    icon: TrendingUp,
    title: 'TradingView-Style Charts',
    desc: 'Interactive candlestick charts with volume histograms, SMA/EMA overlays, multi-timeframe switching, and Indian market ticker search across NSE (.NS) and BSE (.BO).',
  },
];

export default function LandingPage() {
  const { user } = useAuth();

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:py-16">
      <section className="relative overflow-hidden rounded-2xl border border-navy-700 bg-gradient-to-br from-navy-900 via-navy-900 to-navy-800 p-6 sm:p-10 lg:p-14">
        <div className="max-w-3xl">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-sky-500/30 bg-sky-500/10 px-3 py-1 text-xs font-medium text-sky-300">
            <Activity className="h-3.5 w-3.5" aria-hidden="true" />
            <span>100% Free • Indian Equities (NSE &amp; BSE) • Virtual Paper Trading</span>
          </div>

          <h1 className="text-3xl font-bold tracking-tight text-white sm:text-5xl">
            Master Indian Stock Analysis &amp; Paper Trading with{' '}
            <span className="text-sky-400">TradeMind AI</span>
          </h1>

          <p className="mt-4 text-base leading-relaxed text-slate-300 sm:text-lg">
            Analyse historical NSE and BSE price action with scikit-learn Random Forest signals,
            inspect technical indicators on TradingView Lightweight Charts, and practise trading
            strategies with <strong className="text-emerald-400">₹1,00,000 virtual capital</strong>.
          </p>

          <div className="mt-8 flex flex-wrap items-center gap-3">
            {user ? (
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-2 rounded-xl bg-sky-500 px-6 py-3 text-sm font-semibold text-navy-950 transition hover:bg-sky-400"
              >
                <span>Open Dashboard</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            ) : (
              <>
                <Link
                  to="/auth?mode=register"
                  className="inline-flex items-center gap-2 rounded-xl bg-sky-500 px-6 py-3 text-sm font-semibold text-navy-950 transition hover:bg-sky-400"
                >
                  <span>Start Paper Trading (₹1,00,000 Free)</span>
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
                <Link
                  to="/auth?mode=login"
                  className="inline-flex items-center gap-2 rounded-xl border border-navy-600 bg-navy-800 px-5 py-3 text-sm font-semibold text-slate-100 transition hover:bg-navy-700"
                >
                  <span>Log In</span>
                </Link>
              </>
            )}
            <Link
              to="/stocks"
              className="inline-flex items-center gap-2 rounded-xl border border-navy-700 px-5 py-3 text-sm font-medium text-slate-300 transition hover:border-sky-500/50 hover:text-white"
            >
              <span>Explore NSE/BSE Stocks</span>
            </Link>
          </div>

          <div className="mt-8 flex flex-wrap gap-x-6 gap-y-2 text-xs text-slate-400">
            <span className="inline-flex items-center gap-1.5">
              <CheckCircle2 className="h-4 w-4 text-emerald-400" aria-hidden="true" />
              No paid API keys
            </span>
            <span className="inline-flex items-center gap-1.5">
              <CheckCircle2 className="h-4 w-4 text-emerald-400" aria-hidden="true" />
              No real-money risk
            </span>
            <span className="inline-flex items-center gap-1.5">
              <ShieldCheck className="h-4 w-4 text-sky-400" aria-hidden="true" />
              Experimental AI estimates clearly labelled
            </span>
          </div>
        </div>
      </section>

      <div className="mt-6">
        <DisclaimerBanner />
      </div>

      <section className="mt-12 grid gap-6 sm:grid-cols-2">
        {FEATURES.map((feat) => {
          const Icon = feat.icon;
          return (
            <article
              key={feat.title}
              className="rounded-xl border border-navy-700 bg-navy-900 p-6 transition hover:border-navy-600"
            >
              <div className="mb-3 inline-flex h-10 w-10 items-center justify-center rounded-lg bg-sky-500/15 text-sky-400">
                <Icon className="h-5 w-5" aria-hidden="true" />
              </div>
              <h2 className="text-lg font-semibold text-white">{feat.title}</h2>
              <p className="mt-2 text-sm leading-relaxed text-slate-300">{feat.desc}</p>
            </article>
          );
        })}
      </section>
    </div>
  );
}
