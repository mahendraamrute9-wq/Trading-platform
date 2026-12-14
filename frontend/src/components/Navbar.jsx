import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bookmark,
  Briefcase,
  LayoutDashboard,
  Lock,
  LogOut,
  Menu,
  Radio,
  Search,
  ShieldCheck,
  Sparkles,
  User,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useLiveMarket } from '../context/LiveMarketContext';
import { formatINR } from '../utils/format';

const AUTH_NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/stocks', label: 'Stocks', icon: Search },
  { to: '/trade', label: 'Paper Trade', icon: Briefcase },
  { to: '/performance', label: 'AI Performance', icon: BarChart3 },
  { to: '/watchlist', label: 'Watchlist', icon: Bookmark },
];

export default function Navbar() {
  const { user, logout } = useAuth();
  const { streamStatus, lastUpdateAt } = useLiveMarket();
  const location = useLocation();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems = user
    ? user.role === 'admin'
      ? [...AUTH_NAV_ITEMS, { to: '/admin', label: 'Admin', icon: ShieldCheck }]
      : AUTH_NAV_ITEMS
    : [{ to: '/stocks', label: 'Explore Markets', icon: Search }];

  const isCurrent = (path) =>
    location.pathname === path || (path !== '/' && location.pathname.startsWith(`${path}/`));

  const handleLogout = async () => {
    await logout();
    setMobileOpen(false);
    navigate('/');
  };

  const formattedLastUpdate = lastUpdateAt
    ? new Date(lastUpdateAt).toLocaleTimeString('en-IN', {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
      })
    : 'Syncing...';

  return (
    <header className="sticky top-0 z-40 border-b border-navy-700/80 bg-navy-900/95 backdrop-blur">
      {/* Trading Mode & Auto-Refresh Status Strip */}
      <div className="border-b border-navy-800/90 bg-navy-950/90 px-4 py-1.5 text-[11px] sm:px-6">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-0.5 font-semibold text-emerald-300">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" aria-hidden="true" />
              PAPER TRADING – ACTIVE
            </span>
            <span className="inline-flex items-center gap-1 rounded-full border border-slate-600/50 bg-navy-800 px-2.5 py-0.5 font-medium text-slate-300">
              <Lock className="h-3 w-3 text-amber-400" aria-hidden="true" />
              LIVE TRADING – COMING SOON
            </span>
          </div>

          <div className="flex items-center gap-3 text-slate-400" aria-live="polite">
            <span className="inline-flex items-center gap-1.5">
              <Radio
                className={`h-3.5 w-3.5 ${
                  streamStatus === 'live' ? 'text-emerald-400' : 'text-amber-400'
                }`}
                aria-hidden="true"
              />
              <span>
                {streamStatus === 'live'
                  ? '60s Auto-Refresh Active'
                  : streamStatus === 'reconnecting'
                    ? 'Reconnecting stream...'
                    : 'Connecting stream...'}
              </span>
            </span>
            <span className="hidden sm:inline">•</span>
            <span className="font-num hidden sm:inline">Last Update: {formattedLastUpdate}</span>
          </div>
        </div>
      </div>

      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <Link
          to={user ? '/dashboard' : '/'}
          className="flex items-center gap-2.5 text-slate-100 no-underline"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-sky-500/15 text-sky-400 ring-1 ring-sky-500/30">
            <Activity className="h-5 w-5" aria-hidden="true" />
          </span>
          <span className="flex flex-col">
            <span className="text-base font-bold tracking-tight">TradeMind AI</span>
            <span className="text-[11px] font-medium text-slate-400">NSE / BSE Paper Terminal</span>
          </span>
        </Link>

        <nav aria-label="Primary" className="hidden items-center gap-1 lg:flex">
          {navItems.map((item) => {
              const Icon = item.icon;
              const active = isCurrent(item.to);
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  aria-current={active ? 'page' : undefined}
                  className="nav-link inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium text-slate-300 transition hover:bg-navy-800 hover:text-white"
                >
                  <Icon className="h-4 w-4 text-sky-400" aria-hidden="true" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
        </nav>

        <div className="flex items-center gap-2.5">
          {user ? (
            <>
              <div className="hidden items-center gap-2 rounded-lg border border-navy-700 bg-navy-950/80 px-3 py-1.5 text-xs sm:flex">
                <Sparkles className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
                <span className="text-slate-400">Cash:</span>
                <span className="font-num font-semibold text-emerald-400">
                  {formatINR(user.virtual_balance)}
                </span>
              </div>
              <Link
                to="/account"
                aria-current={isCurrent('/account') ? 'page' : undefined}
                className="nav-link hidden items-center gap-1.5 rounded-lg border border-navy-700 bg-navy-800 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-sky-500/50 sm:inline-flex"
              >
                <User className="h-3.5 w-3.5 text-sky-400" aria-hidden="true" />
                <span>@{user.username}</span>
              </Link>
              <button
                type="button"
                onClick={handleLogout}
                className="hidden items-center gap-1.5 rounded-lg border border-navy-700 bg-navy-800 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-rose-500/50 hover:text-rose-300 lg:inline-flex"
              >
                <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Sign out</span>
              </button>
            </>
          ) : (
            <div className="hidden items-center gap-2 sm:flex">
              <Link
                to="/auth?mode=login"
                className="rounded-lg border border-navy-700 px-3.5 py-1.5 text-sm font-medium text-slate-200 transition hover:bg-navy-800"
              >
                Log in
              </Link>
              <Link
                to="/auth?mode=register"
                className="rounded-lg bg-sky-500 px-3.5 py-1.5 text-sm font-semibold text-navy-950 transition hover:bg-sky-400"
              >
                Get ₹1,00,000 Virtual
              </Link>
            </div>
          )}

          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            aria-expanded={mobileOpen}
            aria-controls="mobile-nav-menu"
            aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
            className="inline-flex items-center justify-center rounded-lg border border-navy-700 bg-navy-800 p-2 text-slate-200 lg:hidden"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {mobileOpen && (
        <div
          id="mobile-nav-menu"
          className="border-t border-navy-700 bg-navy-900 px-4 py-3 lg:hidden"
        >
          <ul className="flex flex-col gap-1">
            {(user
              ? [...navItems, { to: '/account', label: `Account (@${user.username})`, icon: User }]
              : [
                  { to: '/', label: 'Home', icon: Activity },
                  { to: '/stocks', label: 'Explore Markets', icon: Search },
                ]
            ).map((item) => {
              const Icon = item.icon;
              const active = isCurrent(item.to);
              return (
                <li key={item.to}>
                  <Link
                    to={item.to}
                    onClick={() => setMobileOpen(false)}
                    aria-current={active ? 'page' : undefined}
                    className="nav-link flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-slate-200 hover:bg-navy-800"
                  >
                    <Icon className="h-4 w-4 text-sky-400" aria-hidden="true" />
                    <span>{item.label}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
          <div className="mt-3 border-t border-navy-700 pt-3">
            {user ? (
              <div className="flex items-center justify-between">
                <div className="text-xs">
                  <div className="text-slate-400">Virtual Balance</div>
                  <div className="font-num font-semibold text-emerald-400">
                    {formatINR(user.virtual_balance)}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-navy-700 bg-navy-800 px-3 py-1.5 text-xs font-medium text-rose-300"
                >
                  <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Sign out</span>
                </button>
              </div>
            ) : (
              <div className="flex gap-2">
                <Link
                  to="/auth?mode=login"
                  onClick={() => setMobileOpen(false)}
                  className="flex-1 rounded-lg border border-navy-700 py-2 text-center text-sm font-medium text-slate-200"
                >
                  Log in
                </Link>
                <Link
                  to="/auth?mode=register"
                  onClick={() => setMobileOpen(false)}
                  className="flex-1 rounded-lg bg-sky-500 py-2 text-center text-sm font-semibold text-navy-950"
                >
                  Register Free
                </Link>
              </div>
            )}
          </div>
        </div>
      )}
    </header>
  );
}
