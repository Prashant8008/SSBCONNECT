import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { hasValidToken, refreshSession } from '../services/session';
import { API_BASE_URL } from '../services/api';

interface AuthContextValue {
  isAuthenticated: boolean;
  login: (access: string, refresh: string) => void;
  logoutLocal: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [isAuthenticated, setIsAuthenticated] = useState(hasValidToken);
  const [restoring, setRestoring] = useState(() => !hasValidToken() && !!localStorage.getItem('refresh_token'));
  const [restoreError, setRestoreError] = useState(false);
  const [restoreAttempt, setRestoreAttempt] = useState(0);

  const login = useCallback((access: string, refresh: string) => {
    localStorage.setItem('access_token', access);
    localStorage.setItem('refresh_token', refresh);
    setIsAuthenticated(true);
    window.dispatchEvent(new Event('auth:login'));
  }, []);

  const logoutLocal = useCallback(() => {
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    setIsAuthenticated(false);
    window.dispatchEvent(new Event('auth:logout'));
  }, []);

  useEffect(() => {
    const sync = () => setIsAuthenticated(hasValidToken());
    window.addEventListener('storage', sync);
    window.addEventListener('auth:login', sync);
    window.addEventListener('auth:logout', sync);
    return () => {
      window.removeEventListener('storage', sync);
      window.removeEventListener('auth:login', sync);
      window.removeEventListener('auth:logout', sync);
    };
  }, []);

  useEffect(() => {
    let active = true;
    if (hasValidToken() || !localStorage.getItem('refresh_token')) {
      setRestoring(false);
      return;
    }
    setRestoring(true);
    setRestoreError(false);
    refreshSession(API_BASE_URL)
      .then(() => { if (active) setIsAuthenticated(hasValidToken()); })
      .catch(() => { if (active) setRestoreError(!!localStorage.getItem('refresh_token')); })
      .finally(() => { if (active) setRestoring(false); });
    return () => { active = false; };
  }, [restoreAttempt]);

  if (restoring) return <div role="status" className="p-8 text-center">Restoring your session...</div>;
  if (restoreError) return (
    <div role="alert" className="p-8 text-center space-y-4">
      <p>We could not restore your session. Check your connection and try again.</p>
      <button onClick={() => setRestoreAttempt(value => value + 1)} className="px-4 py-2 border rounded">Retry</button>
      <button onClick={() => { logoutLocal(); setRestoreError(false); }} className="px-4 py-2 border rounded">Sign out</button>
    </div>
  );

  return (
    <AuthContext.Provider value={{ isAuthenticated, login, logoutLocal }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
