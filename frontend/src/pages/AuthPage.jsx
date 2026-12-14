import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { KeyRound, Lock, Mail, Sparkles, User } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import DisclaimerBanner from '../components/DisclaimerBanner';

export default function AuthPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialMode = searchParams.get('mode') || 'login';
  const [mode, setMode] = useState(
    ['login', 'register', 'forgot', 'reset'].includes(initialMode) ? initialMode : 'login'
  );
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [resetToken, setResetToken] = useState(searchParams.get('token') || '');
  const [touched, setTouched] = useState({});
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const { login, register, user } = useAuth();
  const navigate = useNavigate();

  // Detect Supabase email recovery hash (#access_token=...&type=recovery) or query token
  useEffect(() => {
    if (window.location.hash) {
      const hashParams = new URLSearchParams(window.location.hash.slice(1));
      const accessToken = hashParams.get('access_token');
      const type = hashParams.get('type');
      if (accessToken && type === 'recovery') {
        setResetToken(accessToken);
        setMode('reset');
        return;
      }
    }
    const paramMode = searchParams.get('mode');
    if (paramMode && ['login', 'register', 'forgot', 'reset'].includes(paramMode)) {
      setMode(paramMode);
    }
    const qToken = searchParams.get('token');
    if (qToken) setResetToken(qToken);
  }, [searchParams]);

  useEffect(() => {
    if (user && mode !== 'reset') {
      navigate('/dashboard', { replace: true });
    }
  }, [user, mode, navigate]);

  const switchMode = (nextMode) => {
    setMode(nextMode);
    setError('');
    setNotice('');
    setTouched({});
    setSearchParams({ mode: nextMode });
  };

  const handleBlur = (field) => {
    setTouched((prev) => ({ ...prev, [field]: true }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setNotice('');
    setTouched({ fullName: true, email: true, password: true, resetToken: true });

    if (!e.currentTarget.checkValidity()) {
      const firstInvalid = e.currentTarget.querySelector(':invalid');
      firstInvalid?.focus();
      return;
    }

    setSubmitting(true);
    try {
      if (mode === 'register') {
        const res = await register(fullName.trim(), email.trim(), password);
        if (res.requires_email_confirmation) {
          setNotice(res.message);
          setMode('login');
        } else {
          navigate('/dashboard');
        }
      } else if (mode === 'login') {
        await login(email.trim(), password);
        navigate('/dashboard');
      } else if (mode === 'forgot') {
        const res = await api.forgotPassword(email.trim());
        setNotice(res.message);
      } else if (mode === 'reset') {
        const res = await api.resetPassword(resetToken.trim(), password);
        setNotice(res.message);
        setPassword('');
        setMode('login');
      }
    } catch (err) {
      setError(err.message || 'Authentication request failed. Please check your details.');
    } finally {
      setSubmitting(false);
    }
  };

  const emailInvalid =
    (mode === 'login' || mode === 'register' || mode === 'forgot') &&
    touched.email &&
    !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim());
  const passwordInvalid =
    (mode === 'login' || mode === 'register' || mode === 'reset') &&
    touched.password &&
    password.length < 6;
  const nameInvalid = mode === 'register' && touched.fullName && fullName.trim().length < 2;

  return (
    <div className="mx-auto max-w-md px-4 py-12 sm:px-6">
      <div className="rounded-2xl border border-navy-700 bg-navy-900 p-6 shadow-xl sm:p-8">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-300">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            <span>New accounts receive ₹1,00,000 virtual capital</span>
          </div>
          <h1 className="text-2xl font-bold text-white">
            {mode === 'register'
              ? 'Create TradeMind Account'
              : mode === 'forgot'
                ? 'Reset Your Password'
                : mode === 'reset'
                  ? 'Set a New Password'
                  : 'Sign in to TradeMind AI'}
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            {mode === 'register'
              ? 'Practise NSE & BSE paper trading with private, persistent accounts.'
              : mode === 'forgot'
                ? 'Enter your registered email to receive password reset instructions.'
                : mode === 'reset'
                  ? 'Enter your reset token and choose a new password.'
                  : 'Restore your saved portfolio, watchlist, and trading preferences.'}
          </p>
        </div>

        {(mode === 'login' || mode === 'register') && (
          <div role="tablist" aria-label="Authentication mode" className="mb-6">
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'login'}
              onClick={() => switchMode('login')}
              className="flex-1 text-center"
            >
              Log In
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'register'}
              onClick={() => switchMode('register')}
              className="flex-1 text-center"
            >
              Register Free
            </button>
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="mb-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-200"
          >
            {error}
          </div>
        )}

        {notice && (
          <div
            role="status"
            className="mb-4 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-3.5 py-2.5 text-sm text-emerald-200"
          >
            {notice}
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          {mode === 'register' && (
            <div>
              <label htmlFor="full-name" className="mb-1 block text-sm font-medium text-slate-200">
                Full Name
              </label>
              <span id="name-hint" className="mb-1.5 block text-xs text-slate-400">
                At least 2 characters
              </span>
              <div className="relative">
                <User
                  className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="full-name"
                  name="fullName"
                  type="text"
                  required
                  minLength={2}
                  autoComplete="name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  onBlur={() => handleBlur('fullName')}
                  aria-invalid={nameInvalid ? 'true' : 'false'}
                  aria-describedby={nameInvalid ? 'name-hint name-error' : 'name-hint'}
                  className={`tm-input pl-9 ${nameInvalid ? 'user-invalid-fallback' : ''}`}
                  placeholder="Aarav Sharma"
                />
                <div id="name-error" className="tm-error-msg">
                  <span role="img" aria-label="Error">
                    !
                  </span>
                  <span>Please enter your full name (minimum 2 characters).</span>
                </div>
              </div>
            </div>
          )}

          {(mode === 'login' || mode === 'register' || mode === 'forgot') && (
            <div>
              <label htmlFor="email" className="mb-1 block text-sm font-medium text-slate-200">
                Email Address
              </label>
              <span id="email-hint" className="mb-1.5 block text-xs text-slate-400">
                Format: you@example.com
              </span>
              <div className="relative">
                <Mail
                  className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="email"
                  name="email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  onBlur={() => handleBlur('email')}
                  aria-invalid={emailInvalid ? 'true' : 'false'}
                  aria-describedby={emailInvalid ? 'email-hint email-error' : 'email-hint'}
                  className={`tm-input pl-9 ${emailInvalid ? 'user-invalid-fallback' : ''}`}
                  placeholder="trader@example.com"
                />
                <div id="email-error" className="tm-error-msg">
                  <span role="img" aria-label="Error">
                    !
                  </span>
                  <span>Enter an email address in the format you@example.com.</span>
                </div>
              </div>
            </div>
          )}

          {mode === 'reset' && (
            <div>
              <label htmlFor="reset-token" className="mb-1 block text-sm font-medium text-slate-200">
                Reset Token
              </label>
              <div className="relative">
                <KeyRound
                  className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="reset-token"
                  name="resetToken"
                  type="text"
                  required
                  minLength={10}
                  value={resetToken}
                  onChange={(e) => setResetToken(e.target.value)}
                  className="tm-input pl-9 font-num text-xs"
                  placeholder="Paste reset token from your email"
                />
              </div>
            </div>
          )}

          {(mode === 'login' || mode === 'register' || mode === 'reset') && (
            <div>
              <div className="mb-1 flex items-center justify-between">
                <label htmlFor="password" className="block text-sm font-medium text-slate-200">
                  {mode === 'reset' ? 'New Password' : 'Password'}
                </label>
                {mode === 'login' && (
                  <button
                    type="button"
                    onClick={() => switchMode('forgot')}
                    className="text-xs font-medium text-sky-400 hover:underline"
                  >
                    Forgot password?
                  </button>
                )}
              </div>
              <span id="password-hint" className="mb-1.5 block text-xs text-slate-400">
                Minimum 6 characters
              </span>
              <div className="relative">
                <Lock
                  className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="password"
                  name="password"
                  type="password"
                  required
                  minLength={6}
                  autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  onBlur={() => handleBlur('password')}
                  aria-invalid={passwordInvalid ? 'true' : 'false'}
                  aria-describedby={passwordInvalid ? 'password-hint password-error' : 'password-hint'}
                  className={`tm-input pl-9 ${passwordInvalid ? 'user-invalid-fallback' : ''}`}
                  placeholder="••••••••"
                />
                <div id="password-error" className="tm-error-msg">
                  <span role="img" aria-label="Error">
                    !
                  </span>
                  <span>Password must be at least 6 characters long.</span>
                </div>
              </div>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-xl bg-sky-500 py-2.5 text-sm font-semibold text-navy-950 transition hover:bg-sky-400 disabled:opacity-60"
          >
            {submitting
              ? 'Please wait...'
              : mode === 'register'
                ? 'Create Account & Claim ₹1,00,000'
                : mode === 'forgot'
                  ? 'Send Password Reset Email'
                  : mode === 'reset'
                    ? 'Update Password'
                    : 'Sign In'}
          </button>

          {(mode === 'forgot' || mode === 'reset') && (
            <button
              type="button"
              onClick={() => switchMode('login')}
              className="w-full text-center text-xs font-medium text-slate-400 hover:text-slate-200"
            >
              ← Back to Sign In
            </button>
          )}
        </form>
      </div>

      <div className="mt-6">
        <DisclaimerBanner compact />
      </div>
    </div>
  );
}
