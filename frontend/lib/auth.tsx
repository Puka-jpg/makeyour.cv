"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import {
  api,
  refreshSession,
  setAccessToken,
  setSessionLostHandler,
} from "@/lib/api";
import type { User } from "@/lib/types";

type Status = "loading" | "authed" | "anon";

type AuthContextValue = {
  status: Status;
  user: User | null;
  login: (email: string, password: string) => Promise<void>;
  signup: (input: {
    email: string;
    password: string;
    first_name: string;
    last_name: string;
  }) => Promise<void>;
  logout: () => Promise<void>;
  deleteAccount: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [status, setStatus] = useState<Status>("loading");
  const [user, setUser] = useState<User | null>(null);
  const queryClient = useQueryClient();

  const clear = useCallback(() => {
    setAccessToken(null);
    setUser(null);
    setStatus("anon");
    queryClient.clear();
  }, [queryClient]);

  const loadUser = useCallback(async () => {
    const me = await api<User>("/api/users/me");
    setUser(me);
    setStatus("authed");
  }, []);

  useEffect(() => {
    setSessionLostHandler(clear);
    // the refresh cookie survives reloads, so try to restore the session
    refreshSession().then((ok) => {
      if (!ok) return setStatus("anon");
      loadUser().catch(() => setStatus("anon"));
    });
    return () => setSessionLostHandler(null);
  }, [clear, loadUser]);

  const login = useCallback(
    async (email: string, password: string) => {
      const data = await api<{ access: string }>("/api/auth/login", {
        method: "POST",
        json: { email, password },
      });
      setAccessToken(data.access);
      await loadUser();
    },
    [loadUser],
  );

  const signup = useCallback<AuthContextValue["signup"]>(
    async (input) => {
      await api("/api/auth/signup", { method: "POST", json: input });
      await login(input.email, input.password);
    },
    [login],
  );

  const logout = useCallback(async () => {
    try {
      await api("/api/auth/logout", { method: "POST" });
    } finally {
      clear();
    }
  }, [clear]);

  const deleteAccount = useCallback(async () => {
    await api("/api/users/me", { method: "DELETE" });
    clear();
  }, [clear]);

  return (
    <AuthContext.Provider
      value={{ status, user, login, signup, logout, deleteAccount }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
