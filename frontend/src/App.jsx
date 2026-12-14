import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { LiveMarketProvider } from './context/LiveMarketContext';
import Navbar from './components/Navbar';
import LandingPage from './pages/LandingPage';
import AuthPage from './pages/AuthPage';
import DashboardPage from './pages/DashboardPage';
import StockSearchPage from './pages/StockSearchPage';
import StockDetailPage from './pages/StockDetailPage';
import PaperTradingPage from './pages/PaperTradingPage';
import AIPerformancePage from './pages/AIPerformancePage';
import WatchlistPage from './pages/WatchlistPage';
import AdminDashboardPage from './pages/AdminDashboardPage';
import AccountPage from './pages/AccountPage';

function ProtectedRoute({ children }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center text-sm text-slate-400">
        Restoring session...
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/auth?mode=login" replace />;
  }
  return children;
}

function AdminRoute({ children }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center text-sm text-slate-400">
        Verifying admin access...
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/auth?mode=login" replace />;
  }
  if (user.role !== 'admin') {
    return <Navigate to="/dashboard" replace />;
  }
  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <LiveMarketProvider>
        <BrowserRouter>
          <div className="flex min-h-screen flex-col bg-navy-950 text-slate-100">
            <Navbar />
            <main className="flex-1">
              <Routes>
                <Route path="/" element={<LandingPage />} />
                <Route path="/auth" element={<AuthPage />} />
                <Route path="/stocks" element={<StockSearchPage />} />
                <Route path="/stocks/:symbol" element={<StockDetailPage />} />
                <Route path="/performance" element={<AIPerformancePage />} />

                <Route
                  path="/dashboard"
                  element={
                    <ProtectedRoute>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/trade"
                  element={
                    <ProtectedRoute>
                      <PaperTradingPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/watchlist"
                  element={
                    <ProtectedRoute>
                      <WatchlistPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/account"
                  element={
                    <ProtectedRoute>
                      <AccountPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/admin"
                  element={
                    <AdminRoute>
                      <AdminDashboardPage />
                    </AdminRoute>
                  }
                />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </main>
            <footer className="border-t border-navy-800 bg-navy-900/60 py-4 text-center text-xs text-slate-400">
              TradeMind AI • PAPER TRADING – ACTIVE (Virtual ₹ INR Only) • LIVE TRADING – COMING SOON • Experimental AI Estimates Only
            </footer>
          </div>
        </BrowserRouter>
      </LiveMarketProvider>
    </AuthProvider>
  );
}
