import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { AtSign, Check, Copy, KeyRound, Lock, ShieldCheck, Sparkles, User } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import DisclaimerBanner from '../components/DisclaimerBanner';

const USERNAME_RE = /^[a-zA-Z0-9][a-zA-Z0-9_.-]{2,31}$/;

export default function AuthPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialMode = searchParams.get('mode') || 'login';
  const [mode, setMode] = useState(
    ['login', 'register', 'recover'].includes(initialMode) ? initialMode : 'login'
  );
  const [fullName, setFullName] = useState('');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [recoveryCode, setRecoveryCode] = useState('');
  const [issuedRecoveryCode, setIssuedRecoveryCode] = useState('');
  const [copied, setCopied] = useState(false);

  const [touched, setTouched] = useState({});
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const { login, register, user } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    const paramMode = searchParams.get('mode');
    if (paramMode && ['login', 'register', 'recover'].includes(paramMode)) {
      setMode(paramMode);
    }
  }, [searchParams]);

  useEffect(() => {
    if (user && !issuedRecoveryCode) {
      navigate('/dashboard', { replace: true });
    }
  }, [user, issuedRecoveryCode, navigate]);

  const switchMode = (nextMode) => {
    setMode(nextMode);
    setError('');
    setNotice('');
    setTouched({});
    setIssuedRecoveryCode('');
    setSearchParams({ mode: nextMode });
  };

  const handleBlur = (field) => {
    setTouched((prev) => ({ ...prev, [field]: true }));
  };

  const handleCopyCode = async () => {
    if (!issuedRecoveryCode) return;
    try {
      await navigator.clipboard.writeText(issuedRecoveryCode);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // ignore clipboard errors
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setNotice('');
    setTouched({
      fullName: true,
      username: true,
      password: true,
      confirmPassword: true,
      recoveryCode: true,
    });

    if (!e.currentTarget.checkValidity()) {
      const firstInvalid = e.currentTarget.querySelector(':invalid');
      firstInvalid?.focus();
      return;
    }

    if ((mode === 'register' || mode === 'recover') && password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    setSubmitting(true);
    try {
      if (mode === 'register') {
        const res = await register(fullName.trim(), username.trim(), password, confirmPassword);
        if (res.recovery_code) {
          setIssuedRecoveryCode(res.recovery_code);
          setNotice(res.message);
        } else {
          navigate('/dashboard');
        }
      } else if (mode === 'login') {
        await login(username.trim(), password);
        navigate('/dashboard');
      } else if (mode === 'recover') {
        const res = await api.recoverAccount({
          username: username.trim(),
          recovery_code: recoveryCode.trim(),
          new_password: password,
          confirm_new_password: confirmPassword,
        });
        setIssuedRecoveryCode(res.new_recovery_code);
        setNotice(res.message);
        setPassword('');
        setConfirmPassword('');
        setRecoveryCode('');
      }
    } catch (err) {
      setError(err.message || 'Authentication failed. Please check your details.');
    } finally {
      setSubmitting(false);
    }
  };

  const usernameInvalid =
    touched.username &&
    (mode === 'register' ? !USERNAME_RE.test(username.trim()) : username.trim().length < 3);
  const passwordInvalid = touched.password && password.length < 6;
  const confirmInvalid =
    (mode === 'register' || mode === 'recover') &&
    touched.confirmPassword &&
    (confirmPassword.length < 6 || confirmPassword !== password);
  const nameInvalid = mode === 'register' && touched.fullName && fullName.trim().length < 2;

  // Show one-time recovery code card right after signup or recovery
  if (issuedRecoveryCode) {
    return (
      <div className="mx-auto max-w-md px-4 py-12 sm:px-6">
        <div className="rounded-2xl border border-emerald-500/40 bg-navy-900 p-6 shadow-xl sm:p-8">
          <div className="mb-4 flex items-center gap-2 text-emerald-300">
            <ShieldCheck className="h-6 w-6" aria-hidden="true" />
            <h1 className="text-xl font-bold text-white">Save Your Account Recovery Code</h1>
          </div>
          <p className="text-sm text-slate-300">
            {notice ||
              'TradeMind AI does not use email. Store this single-use recovery code safely—you need it if you ever forget your password.'}
          </p>

          <div className="my-5 flex items-center justify-between gap-2 rounded-xl border border-navy-600 bg-navy-950 px-4 py-3">
            <code className="font-num text-base font-bold tracking-wider text-sky-300">
              {issuedRecoveryCode}
            </code>
            <button
              type="button"
              onClick={handleCopyCode}
              className="inline-flex items-center gap-1 rounded-lg border border-navy-700 bg-navy-800 px-2.5 py-1.5 text-xs font-medium text-slate-200 hover:border-sky-500/50"
            >
              {copied ? (
                <>
                  <Check className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
                  <span>Copied</span>
                </>
              ) : (
                <>
                  <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Copy</span>
                </>
              )}
            </button>
          </div>

          <button
            type="button"
            onClick={() => {
              setIssuedRecoveryCode('');
              if (user) {
                navigate('/dashboard');
              } else {
                switchMode('login');
              }
            }}
            className="w-full rounded-xl bg-sky-500 py-2.5 text-sm font-semibold text-navy-950 transition hover:bg-sky-400"
          >
            {user ? 'I Saved My Code — Open Dashboard' : 'I Saved My Code — Sign In'}
          </button>
        </div>
      </div>
    );
  }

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
              : mode === 'recover'
                ? 'Recover Account'
                : 'Sign in to TradeMind AI'}
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            {mode === 'register'
              ? 'Register with a unique username—no email required.'
              : mode === 'recover'
                ? 'Use your username and backup recovery code to set a new password.'
                : 'Sign in with your username to restore your portfolio & preferences.'}
          </p>
        </div>

        {mode !== 'recover' && (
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

          <div>
            <label htmlFor="username" className="mb-1 block text-sm font-medium text-slate-200">
              Username
            </label>
            <span id="username-hint" className="mb-1.5 block text-xs text-slate-400">
              3–32 characters (letters, numbers, _, ., -), case-insensitive
            </span>
            <div className="relative">
              <AtSign
                className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400"
                aria-hidden="true"
              />
              <input
                id="username"
                name="username"
                type="text"
                required
                minLength={3}
                maxLength={32}
                pattern="[A-Za-z0-9][A-Za-z0-9_.\-]{2,31}"
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                onBlur={() => handleBlur('username')}
                aria-invalid={usernameInvalid ? 'true' : 'false'}
                aria-describedby={usernameInvalid ? 'username-hint username-error' : 'username-hint'}
                className={`tm-input pl-9 ${usernameInvalid ? 'user-invalid-fallback' : ''}`}
                placeholder="aarav_trades"
              />
              <div id="username-error" className="tm-error-msg">
                <span role="img" aria-label="Error">
                  !
                </span>
                <span>Enter a valid username (3–32 characters, starting with a letter or digit).</span>
              </div>
            </div>
          </div>

          {mode === 'recover' && (
            <div>
              <label htmlFor="recovery-code" className="mb-1 block text-sm font-medium text-slate-200">
                Backup Recovery Code
              </label>
              <span id="recovery-hint" className="mb-1.5 block text-xs text-slate-400">
                Format: TMND-XXXX-XXXX-XXXX
              </span>
              <div className="relative">
                <KeyRound
                  className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="recovery-code"
                  name="recoveryCode"
                  type="text"
                  required
                  minLength={8}
                  value={recoveryCode}
                  onChange={(e) => setRecoveryCode(e.target.value)}
                  aria-describedby="recovery-hint"
                  className="tm-input pl-9 font-num uppercase"
                  placeholder="TMND-XXXX-XXXX-XXXX"
                />
              </div>
            </div>
          )}

          <div>
            <div className="mb-1 flex items-center justify-between">
              <label htmlFor="password" className="block text-sm font-medium text-slate-200">
                {mode === 'recover' ? 'New Password' : 'Password'}
              </label>
              {mode === 'login' && (
                <button
                  type="button"
                  onClick={() => switchMode('recover')}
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

          {(mode === 'register' || mode === 'recover') && (
            <div>
              <label
                htmlFor="confirm-password"
                className="mb-1 block text-sm font-medium text-slate-200"
              >
                {mode === 'recover' ? 'Confirm New Password' : 'Confirm Password'}
              </label>
              <div className="relative">
                <Lock
                  className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="confirm-password"
                  name="confirmPassword"
                  type="password"
                  required
                  minLength={6}
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  onBlur={() => handleBlur('confirmPassword')}
                  aria-invalid={confirmInvalid ? 'true' : 'false'}
                  aria-describedby={confirmInvalid ? 'confirm-error' : undefined}
                  className={`tm-input pl-9 ${confirmInvalid ? 'user-invalid-fallback' : ''}`}
                  placeholder="••••••••"
                />
                <div id="confirm-error" className="tm-error-msg">
                  <span role="img" aria-label="Error">
                    !
                  </span>
                  <span>Passwords must match and be at least 6 characters.</span>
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
                : mode === 'recover'
                  ? 'Reset Password with Recovery Code'
                  : 'Sign In'}
          </button>

          {mode === 'recover' && (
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
