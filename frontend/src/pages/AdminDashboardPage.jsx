import React, { useCallback, useEffect, useState } from 'react';
import { RefreshCw, ShieldAlert, ShieldCheck, UserCheck, UserX } from 'lucide-react';
import { api } from '../services/api';
import { formatINR } from '../utils/format';
import ResponsiveTable from '../components/ResponsiveTable';
import { useAuth } from '../context/AuthContext';

export default function AdminDashboardPage() {
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const loadUsers = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await api.adminListUsers();
      setUsers(data);
    } catch (err) {
      setError(err.message || 'Failed to load user accounts.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const handleToggleStatus = async (targetUser) => {
    const nextStatus = targetUser.status === 'active' ? 'suspended' : 'active';
    setError('');
    setNotice('');
    try {
      const updated = await api.adminUpdateUserStatus(targetUser.id, nextStatus);
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
      setNotice(`Account @${updated.username} is now ${updated.status}.`);
    } catch (err) {
      setError(err.message || 'Could not update account status.');
    }
  };

  const handleToggleRole = async (targetUser) => {
    const nextRole = targetUser.role === 'admin' ? 'user' : 'admin';
    setError('');
    setNotice('');
    try {
      const updated = await api.adminUpdateUserRole(targetUser.id, nextRole);
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
      setNotice(`Updated @${updated.username} role to ${updated.role}.`);
    } catch (err) {
      setError(err.message || 'Could not update role.');
    }
  };

  const activeCount = users.filter((u) => u.status === 'active').length;
  const suspendedCount = users.filter((u) => u.status === 'suspended').length;
  const adminCount = users.filter((u) => u.role === 'admin').length;

  const columns = [
    {
      key: 'full_name',
      label: 'Account',
      render: (u) => (
        <div>
          <div className="font-semibold text-white">{u.full_name}</div>
          <div className="font-num text-xs text-sky-300">@{u.username}</div>
        </div>
      ),
    },
    {
      key: 'role',
      label: 'Role',
      render: (u) => (
        <span
          className={`rounded px-2 py-0.5 text-[11px] font-bold uppercase ${
            u.role === 'admin' ? 'bg-sky-500/20 text-sky-300' : 'bg-navy-800 text-slate-300'
          }`}
        >
          {u.role}
        </span>
      ),
    },
    {
      key: 'status',
      label: 'Status',
      render: (u) => (
        <span
          className={`rounded px-2 py-0.5 text-[11px] font-bold uppercase ${
            u.status === 'active'
              ? 'bg-emerald-500/15 text-emerald-300'
              : 'bg-rose-500/15 text-rose-300'
          }`}
        >
          {u.status}
        </span>
      ),
    },
    {
      key: 'virtual_balance',
      label: 'Virtual Balance',
      align: 'right',
      render: (u) => <span className="font-num">{formatINR(u.virtual_balance)}</span>,
    },
    {
      key: 'created_at',
      label: 'Registered',
      render: (u) => (
        <span className="font-num text-xs text-slate-300">
          {new Date(u.created_at).toLocaleDateString('en-IN')}
        </span>
      ),
    },
    {
      key: 'last_login_at',
      label: 'Last Login',
      render: (u) => (
        <span className="font-num text-xs text-slate-400">
          {u.last_login_at ? new Date(u.last_login_at).toLocaleString('en-IN') : '—'}
        </span>
      ),
    },
    {
      key: 'actions',
      label: 'Access Control',
      align: 'right',
      render: (u) => {
        const isSelf = String(u.id) === String(currentUser?.id);
        return (
          <div className="flex items-center justify-end gap-2">
            <button
              type="button"
              disabled={isSelf}
              onClick={() => handleToggleStatus(u)}
              className={`inline-flex items-center gap-1 rounded-md border px-2.5 py-1 text-xs font-medium disabled:opacity-40 ${
                u.status === 'active'
                  ? 'border-rose-500/40 bg-rose-500/10 text-rose-300 hover:bg-rose-500/20'
                  : 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300 hover:bg-emerald-500/20'
              }`}
            >
              {u.status === 'active' ? (
                <>
                  <UserX className="h-3.5 w-3.5" aria-hidden="true" /> Suspend
                </>
              ) : (
                <>
                  <UserCheck className="h-3.5 w-3.5" aria-hidden="true" /> Activate
                </>
              )}
            </button>
            <button
              type="button"
              disabled={isSelf}
              onClick={() => handleToggleRole(u)}
              className="rounded-md border border-navy-700 bg-navy-800 px-2.5 py-1 text-xs font-medium text-slate-200 hover:border-sky-500/50 disabled:opacity-40"
            >
              {u.role === 'admin' ? 'Set User' : 'Make Admin'}
            </button>
          </div>
        );
      },
    },
  ];

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-6 w-6 text-sky-400" aria-hidden="true" />
            <h1 className="text-2xl font-bold text-white">Admin Account Management</h1>
          </div>
          <p className="mt-1 text-sm text-slate-400">
            View registered user accounts, registration dates, and manage access. Passwords and tokens are never stored or displayed in plain text.
          </p>
        </div>

        <button
          type="button"
          onClick={loadUsers}
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-lg border border-navy-700 bg-navy-900 px-3.5 py-2 text-xs font-medium text-slate-200 hover:bg-navy-800"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
          <span>Refresh</span>
        </button>
      </div>

      <div className="grid gap-4 sm:grid-cols-4">
        <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
          <div className="text-xs text-slate-400">Total Registered Users</div>
          <div className="font-num mt-1 text-2xl font-bold text-white">{users.length}</div>
        </div>
        <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
          <div className="text-xs text-slate-400">Active Accounts</div>
          <div className="font-num mt-1 text-2xl font-bold text-emerald-400">{activeCount}</div>
        </div>
        <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
          <div className="text-xs text-slate-400">Suspended Accounts</div>
          <div className="font-num mt-1 text-2xl font-bold text-rose-400">{suspendedCount}</div>
        </div>
        <div className="rounded-xl border border-navy-700 bg-navy-900 p-4">
          <div className="text-xs text-slate-400">Administrators</div>
          <div className="font-num mt-1 text-2xl font-bold text-sky-400">{adminCount}</div>
        </div>
      </div>

      {error && (
        <div role="alert" className="flex items-center gap-2 rounded-xl border border-rose-500/40 bg-rose-500/10 p-3.5 text-sm text-rose-200">
          <ShieldAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {notice && (
        <div role="status" className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-3.5 text-sm text-emerald-200">
          {notice}
        </div>
      )}

      <ResponsiveTable
        caption="Registered TradeMind AI user accounts"
        columns={columns}
        rows={users}
        emptyMessage="No user accounts found."
      />
    </div>
  );
}
