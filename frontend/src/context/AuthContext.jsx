import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api } from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadSession = useCallback(async () => {
    const token = localStorage.getItem('trademind_token');
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await api.me();
      setUser(me);
    } catch {
      localStorage.removeItem('trademind_token');
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSession();
  }, [loadSession]);

  const login = async (username, password) => {
    const res = await api.login({ username, password });
    localStorage.setItem('trademind_token', res.access_token);
    setUser(res.user);
    return res.user;
  };

  const register = async (full_name, username, password, confirm_password) => {
    const res = await api.register({ full_name, username, password, confirm_password });
    if (res.access_token) {
      localStorage.setItem('trademind_token', res.access_token);
      setUser(res.user);
    }
    return res;
  };

  const logout = async () => {
    const token = localStorage.getItem('trademind_token');
    if (token) {
      try {
        await api.logout();
      } catch {
        // Proceed clearing client session even if token already expired
      }
    }
    localStorage.removeItem('trademind_token');
    setUser(null);
  };

  const refreshUser = async () => {
    try {
      const me = await api.me();
      setUser(me);
    } catch {
      // ignore
    }
  };

  const updatePreferences = async (prefs) => {
    const updated = await api.updatePreferences(prefs);
    setUser((prev) => (prev ? { ...prev, preferences: updated } : prev));
    return updated;
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        login,
        register,
        logout,
        refreshUser,
        updatePreferences,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
