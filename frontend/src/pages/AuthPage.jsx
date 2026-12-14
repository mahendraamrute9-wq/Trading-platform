import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Lock, Mail, Sparkles, User } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import DisclaimerBanner from '../components/DisclaimerBanner';

export default function AuthPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialMode = searchParams.get('mode') === 'register' ? 'register' : 'login';
  const [mode, setMode] = useState(initialMode);
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [touched, setTouched] = useState({});
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const { login, register, user } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    const paramMode = searchParams.get('mode');
    if (paramMode === 'register' || paramMode === 'login') {
      setMode(paramMode);
    }
  }, [searchParams]);

  useEffect(() => {
    if (user) {
      navigate('/dashboard', { replace: true });
    }
  }, [user, navigate]);

  const switchMode = (nextMode) => {
    setMode(nextMode);
    setError('');
    setTouched({});
    setSearchParams({ mode: nextMode });
  };

  const handleBlur = (field) => {
    setTouched((prev) => ({ ...prev, [field]: true }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setTouched({ fullName: true, email: true, password: true });

    if (!e.currentTarget.checkValidity()) {
      const firstInvalid = e.currentTarget.querySelector(':invalid');
      firstInvalid?.focus();
      return;
    }

    setSubmitting(true);
    try {
      if (mode === 'register') {
        await register(fullName.trim(), email.trim(), password);
      } else {
        await login(email.trim(), password);
      }
      navigate('/dashboard');
    } catch (err) {
      setError(err.message || 'Authentication failed. Please check your details.');
    } finally {
      setSubmitting(false);
    }
  };

  const emailInvalid = touched.email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim());
  const passwordInvalid = touched.password && password.length < 6;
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
            {mode === 'register' ? 'Create TradeMind Account' : 'Sign in to TradeMind AI'}
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            {mode === 'register'
              ? 'Practise NSE & BSE paper trading with zero real money.'
              : 'Access your virtual portfolio, watchlist, and AI signals.'}
          </p>
        </div>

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

        {error && (
          <div
            role="alert"
            className="mb-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-200"
          >
            {error}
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

          <div>
            <label htmlFor="password" className="mb-1 block text-sm font-medium text-slate-200">
              Password
            </label>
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
                autoComplete={mode === 'register' ? 'new-password' : 'current-password'}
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

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-xl bg-sky-500 py-2.5 text-sm font-semibold text-navy-950 transition hover:bg-sky-400 disabled:opacity-60"
          >
            {submitting
              ? 'Please wait...'
              : mode === 'register'
                ? 'Create Account & Claim ₹1,00,000'
                : 'Sign In'}
          </button>
        </form>
      </div>

      <div className="mt-6">
        <DisclaimerBanner compact />
      </div>
    </div>
  );
}
