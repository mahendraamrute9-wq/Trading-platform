import React, { useState } from 'react';
import { Check, Copy, KeyRound, Lock, ShieldCheck, Sliders, User } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';

export default function AccountPage() {
  const { user, updatePreferences } = useAuth();
  const prefs = user?.preferences || {};

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmNewPassword, setConfirmNewPassword] = useState('');
  const [pwMsg, setPwMsg] = useState({ type: '', text: '' });
  const [pwSaving, setPwSaving] = useState(false);

  const [regenPassword, setRegenPassword] = useState('');
  const [newRecoveryCode, setNewRecoveryCode] = useState('');
  const [regenErr, setRegenErr] = useState('');
  const [copied, setCopied] = useState(false);

  const [defaultExchange, setDefaultExchange] = useState(prefs.default_exchange || 'NSE');
  const [defaultHorizon, setDefaultHorizon] = useState(prefs.default_horizon_days || 5);
  const [defaultOrderType, setDefaultOrderType] = useState(prefs.default_order_type || 'MARKET');
  const [defaultTimeframe, setDefaultTimeframe] = useState(prefs.default_timeframe || '6mo');
  const [prefMsg, setPrefMsg] = useState('');

  const handlePasswordChange = async (e) => {
    e.preventDefault();
    setPwMsg({ type: '', text: '' });
    if (newPassword !== confirmNewPassword) {
      setPwMsg({ type: 'error', text: 'New passwords do not match.' });
      return;
    }
    setPwSaving(true);
    try {
      const res = await api.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
        confirm_new_password: confirmNewPassword,
      });
      setPwMsg({ type: 'success', text: res.message });
      setCurrentPassword('');
      setNewPassword('');
      setConfirmNewPassword('');
    } catch (err) {
      setPwMsg({ type: 'error', text: err.message || 'Could not change password.' });
    } finally {
      setPwSaving(false);
    }
  };

  const handleRegenerateCode = async (e) => {
    e.preventDefault();
    setRegenErr('');
    try {
      const res = await api.regenerateRecoveryCode({ current_password: regenPassword });
      setNewRecoveryCode(res.new_recovery_code);
      setRegenPassword('');
    } catch (err) {
      setRegenErr(err.message || 'Failed to regenerate recovery code.');
    }
  };

  const handleCopy = async () => {
    if (!newRecoveryCode) return;
    try {
      await navigator.clipboard.writeText(newRecoveryCode);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // ignore
    }
  };

  const handleSavePrefs = async (e) => {
    e.preventDefault();
    setPrefMsg('');
    try {
      await updatePreferences({
        ...prefs,
        default_exchange: defaultExchange,
        default_horizon_days: Number(defaultHorizon),
        default_order_type: defaultOrderType,
        default_timeframe: defaultTimeframe,
      });
      setPrefMsg('Trading preferences saved to your account.');
    } catch (err) {
      setPrefMsg(err.message || 'Failed to save preferences.');
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-6 sm:px-6">
      <div className="rounded-xl border border-navy-700 bg-navy-900 p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-sky-500/15 text-sky-400">
              <User className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <h1 className="text-xl font-bold text-white">{user?.full_name}</h1>
              <p className="font-num text-sm text-sky-300">@{user?.username}</p>
            </div>
          </div>
          <div className="text-right text-xs text-slate-400">
            <div>
              Role: <span className="font-semibold uppercase text-slate-200">{user?.role}</span> •
              Status: <span className="font-semibold uppercase text-emerald-400">{user?.status}</span>
            </div>
            <div className="mt-1">
              Joined: {user?.created_at ? new Date(user.created_at).toLocaleDateString('en-IN') : '—'}
            </div>
          </div>
        </div>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        {/* Change Password */}
        <section className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <div className="mb-4 flex items-center gap-2">
            <Lock className="h-5 w-5 text-sky-400" aria-hidden="true" />
            <h2 className="text-lg font-semibold text-white">Change Password</h2>
          </div>

          <form onSubmit={handlePasswordChange} className="space-y-3.5">
            <div>
              <label htmlFor="cur-pw" className="mb-1 block text-xs font-medium text-slate-300">
                Current Password
              </label>
              <input
                id="cur-pw"
                type="password"
                required
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                className="tm-input py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="new-pw" className="mb-1 block text-xs font-medium text-slate-300">
                New Password (min 6 chars)
              </label>
              <input
                id="new-pw"
                type="password"
                required
                minLength={6}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="tm-input py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="conf-new-pw" className="mb-1 block text-xs font-medium text-slate-300">
                Confirm New Password
              </label>
              <input
                id="conf-new-pw"
                type="password"
                required
                minLength={6}
                value={confirmNewPassword}
                onChange={(e) => setConfirmNewPassword(e.target.value)}
                className="tm-input py-2 text-sm"
              />
            </div>

            {pwMsg.text && (
              <div
                role={pwMsg.type === 'error' ? 'alert' : 'status'}
                className={`rounded-lg border p-2.5 text-xs ${
                  pwMsg.type === 'error'
                    ? 'border-rose-500/40 bg-rose-500/10 text-rose-200'
                    : 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200'
                }`}
              >
                {pwMsg.text}
              </div>
            )}

            <button
              type="submit"
              disabled={pwSaving}
              className="w-full rounded-xl bg-sky-500 py-2.5 text-xs font-semibold text-navy-950 transition hover:bg-sky-400 disabled:opacity-60"
            >
              {pwSaving ? 'Updating...' : 'Update Password'}
            </button>
          </form>
        </section>

        {/* Backup Recovery Code */}
        <section className="rounded-xl border border-navy-700 bg-navy-900 p-5">
          <div className="mb-4 flex items-center gap-2">
            <KeyRound className="h-5 w-5 text-emerald-400" aria-hidden="true" />
            <h2 className="text-lg font-semibold text-white">Account Recovery Code</h2>
          </div>
          <p className="text-xs leading-relaxed text-slate-400">
            Because TradeMind AI does not require email, your hashed backup recovery code lets you
            reset a forgotten password. Regenerating invalidates any previous code.
          </p>

          <form onSubmit={handleRegenerateCode} className="mt-4 space-y-3.5">
            <div>
              <label htmlFor="regen-pw" className="mb-1 block text-xs font-medium text-slate-300">
                Verify Current Password
              </label>
              <input
                id="regen-pw"
                type="password"
                required
                value={regenPassword}
                onChange={(e) => setRegenPassword(e.target.value)}
                className="tm-input py-2 text-sm"
              />
            </div>

            {regenErr && (
              <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-2.5 text-xs text-rose-200">
                {regenErr}
              </div>
            )}

            <button
              type="submit"
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl border border-emerald-500/40 bg-emerald-500/15 py-2.5 text-xs font-semibold text-emerald-300 hover:bg-emerald-500/25"
            >
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
              <span>Generate New Recovery Code</span>
            </button>
          </form>

          {newRecoveryCode && (
            <div className="mt-4 flex items-center justify-between gap-2 rounded-xl border border-emerald-500/40 bg-navy-950 px-3.5 py-2.5">
              <code className="font-num text-sm font-bold text-sky-300">{newRecoveryCode}</code>
              <button
                type="button"
                onClick={handleCopy}
                className="inline-flex items-center gap-1 rounded-md border border-navy-700 bg-navy-800 px-2 py-1 text-xs text-slate-200"
              >
                {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                <span>{copied ? 'Copied' : 'Copy'}</span>
              </button>
            </div>
          )}
        </section>
      </div>

      {/* Trading Preferences */}
      <section className="rounded-xl border border-navy-700 bg-navy-900 p-5">
        <div className="mb-4 flex items-center gap-2">
          <Sliders className="h-5 w-5 text-sky-400" aria-hidden="true" />
          <h2 className="text-lg font-semibold text-white">Default Trading &amp; Chart Preferences</h2>
        </div>

        <form onSubmit={handleSavePrefs} className="grid gap-4 sm:grid-cols-4">
          <div>
            <label htmlFor="pref-ex" className="mb-1 block text-xs text-slate-300">Exchange</label>
            <select
              id="pref-ex"
              value={defaultExchange}
              onChange={(e) => setDefaultExchange(e.target.value)}
              className="tm-input py-2 text-xs"
            >
              <option value="NSE">NSE (.NS)</option>
              <option value="BSE">BSE (.BO)</option>
            </select>
          </div>
          <div>
            <label htmlFor="pref-hor" className="mb-1 block text-xs text-slate-300">AI Horizon</label>
            <select
              id="pref-hor"
              value={defaultHorizon}
              onChange={(e) => setDefaultHorizon(Number(e.target.value))}
              className="tm-input py-2 text-xs"
            >
              <option value={3}>3 Trading Days</option>
              <option value={5}>5 Trading Days</option>
              <option value={10}>10 Trading Days</option>
            </select>
          </div>
          <div>
            <label htmlFor="pref-ord" className="mb-1 block text-xs text-slate-300">Order Type</label>
            <select
              id="pref-ord"
              value={defaultOrderType}
              onChange={(e) => setDefaultOrderType(e.target.value)}
              className="tm-input py-2 text-xs"
            >
              <option value="MARKET">MARKET</option>
              <option value="LIMIT">LIMIT</option>
            </select>
          </div>
          <div>
            <label htmlFor="pref-tf" className="mb-1 block text-xs text-slate-300">Chart Timeframe</label>
            <select
              id="pref-tf"
              value={defaultTimeframe}
              onChange={(e) => setDefaultTimeframe(e.target.value)}
              className="tm-input py-2 text-xs"
            >
              <option value="1mo">1M</option>
              <option value="3mo">3M</option>
              <option value="6mo">6M</option>
              <option value="1y">1Y</option>
              <option value="2y">2Y</option>
              <option value="5y">5Y</option>
            </select>
          </div>

          <div className="flex items-center justify-between gap-4 sm:col-span-4">
            <span className="text-xs text-emerald-300">{prefMsg}</span>
            <button
              type="submit"
              className="rounded-lg bg-sky-500 px-5 py-2 text-xs font-semibold text-navy-950 hover:bg-sky-400"
            >
              Save Preferences
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
