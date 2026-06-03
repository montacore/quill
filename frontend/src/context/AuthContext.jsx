import React, { createContext, useContext, useEffect, useState, useCallback } from "react";
import { api } from "@/lib/api";

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const r = await api.get("/auth/me");
      setUser(r.data);
      return r.data;
    } catch {
      setUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    // Skip auth fetch on public-only viewer routes (no logged-in user expected there).
    const path = typeof window !== "undefined" ? window.location.pathname : "";
    const isPublicViewerRoute =
      path.startsWith("/pay/") || path.startsWith("/public/invoice/") || path.startsWith("/tax-pack");
    if (isPublicViewerRoute) {
      setLoading(false);
      return;
    }
    refresh();
  }, [refresh]);

  const login = () => {
    const redirect = `${window.location.origin}/auth/profile`;
    window.location.href = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(redirect)}`;
  };

  const exchangeSession = async (sessionId) => {
    const r = await api.post("/auth/session", { session_id: sessionId });
    if (r.data?.session_token) {
      localStorage.setItem("cp_session_token", r.data.session_token);
    }
    setUser(r.data.user);
    return r.data.user;
  };

  const logout = async () => {
    try { await api.post("/auth/logout"); } catch {}
    localStorage.removeItem("cp_session_token");
    setUser(null);
    window.location.href = "/";
  };

  return (
    <AuthContext.Provider value={{ user, loading, refresh, login, logout, exchangeSession, setUser }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
};
