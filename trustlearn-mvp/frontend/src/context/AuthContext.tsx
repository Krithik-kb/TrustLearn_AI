import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import type { AuthenticatedUserV1 } from '../types/api';
import {
  fetchAuthMe,
  loginAuth,
  logoutAuth,
  setAuthCsrfToken,
  setUnauthorizedHandler,
} from '../services/api';

interface AuthContextValue {
  user: AuthenticatedUserV1 | null;
  csrfToken: string | null;
  authLoading: boolean;
  sessionNotice: string | null;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  clearAuth: (notice?: string) => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthenticatedUserV1 | null>(null);
  const [csrfToken, setCsrfToken] = useState<string | null>(null);
  const [authLoading, setAuthLoading] = useState<boolean>(true);
  const [sessionNotice, setSessionNotice] = useState<string | null>(null);

  const clearAuth = useCallback((notice?: string) => {
    setAuthCsrfToken(null);
    setCsrfToken(null);
    setUser(null);
    setSessionNotice(notice || null);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      clearAuth('Your session has expired or is invalid. Please sign in again.');
    });
    return () => {
      setUnauthorizedHandler(null);
    };
  }, [clearAuth]);

  useEffect(() => {
    let active = true;
    fetchAuthMe()
      .then((session) => {
        if (!active) return;
        setAuthCsrfToken(session.csrf_token);
        setCsrfToken(session.csrf_token);
        setUser(session.user);
        setSessionNotice(null);
      })
      .catch(() => {
        if (!active) return;
        setAuthCsrfToken(null);
        setCsrfToken(null);
        setUser(null);
      })
      .finally(() => {
        if (active) {
          setAuthLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (username: string, password: string) => {
    await loginAuth({ username, password });
    const session = await fetchAuthMe();
    setAuthCsrfToken(session.csrf_token);
    setCsrfToken(session.csrf_token);
    setUser(session.user);
    setSessionNotice(null);
  }, []);

  const logout = useCallback(async () => {
    try {
      await logoutAuth();
    } catch {
      // Gracefully clear local auth state even if session already expired on server
    } finally {
      clearAuth();
    }
  }, [clearAuth]);

  return (
    <AuthContext.Provider
      value={{
        user,
        csrfToken,
        authLoading,
        sessionNotice,
        login,
        logout,
        clearAuth,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider.');
  }
  return ctx;
}
