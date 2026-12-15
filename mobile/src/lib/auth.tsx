import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { Api, ApiError, createClient } from './api';
import { apiBaseUrl } from './config';
import { clearToken, loadToken, saveToken } from './storage';
import type { User } from './types';

interface AuthState {
  api: Api;
  user: User | null;
  loading: boolean;
  signIn: (email: string, password: string) => Promise<User>;
  signInWith: (token: string, user: User) => Promise<void>;
  signOut: () => Promise<void>;
}

const Ctx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const tokenRef = useRef<string | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const signOut = useCallback(async () => {
    tokenRef.current = null;
    await clearToken();
    setUser(null);
  }, []);

  const api = useMemo(
    () => createClient({
      baseUrl: apiBaseUrl(),
      getToken: () => tokenRef.current,
      onUnauthorized: () => { void signOut(); }, // expired token or account removed
    }),
    [signOut],
  );

  // Restore the session on start. The server re-checks the account (e.g. a suspended agronomist is refused).
  useEffect(() => {
    (async () => {
      const t = await loadToken();
      if (t) {
        tokenRef.current = t;
        try {
          setUser(await api.me());
        } catch (e) {
          if (e instanceof ApiError && e.status !== 0) { tokenRef.current = null; await clearToken(); }
          else setUser(null); // offline: stay on the login screen, keep the token for next time
        }
      }
      setLoading(false);
    })();
  }, [api]);

  const signInWith = useCallback(async (token: string, u: User) => {
    tokenRef.current = token;
    await saveToken(token);
    setUser(u);
  }, []);

  const signIn = useCallback(async (email: string, password: string) => {
    const r = await api.login(email.trim(), password);
    await signInWith(r.token, r.user);
    return r.user;
  }, [api, signInWith]);

  const value = useMemo(() => ({ api, user, loading, signIn, signInWith, signOut }),
    [api, user, loading, signIn, signInWith, signOut]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthState {
  const v = useContext(Ctx);
  if (!v) throw new Error('useAuth must be used inside AuthProvider');
  return v;
}

/** The logged-in user, for screens that are only reachable when logged in. */
export function useUser(): User {
  const { user } = useAuth();
  if (!user) throw new Error('No user');
  return user;
}
