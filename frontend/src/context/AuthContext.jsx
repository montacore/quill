import React, { createContext, useContext, useEffect, useState, useCallback } from "react";
import { api } from "@/lib/api";

// REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
const AuthContext = createContext(null);

// One-shot purge of the legacy localStorage token. Older builds of Quill
// stored the session_token in localStorage (XSS-readable). The token now
// lives in an httpOnly cookie only — strip the stale value the first time
// this module loads in an existing user's browser.
if (typeof window !== "undefined") {
  try {
    window.localStorage.removeItem("cp_session_token");
  } catch {
    /* ignore */
  }
}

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
    // CRITICAL: skip /auth/me when returning from OAuth — AuthCallback
    // will exchange the session_id and set the cookie first.
    if (typeof window !== "undefined" && window.location.hash?.includes("session_id=")) {
      setLoading(false);
      return;
    }
    refresh();
  }, [refresh]);

  const login = () => {
    // REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
    const redirect = `${window.location.origin}/auth/profile`;
    window.location.href = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(redirect)}`;
  };

  const exchangeSession = async (sessionId) => {
    // Backend sets the httpOnly cookie; we only need the user payload.
    const r = await api.post("/auth/session", { session_id: sessionId });
    setUser(r.data.user);
    return r.data.user;
  };

  const logout = async () => {
    try { await api.post("/auth/logout"); } catch { /* ignore */ }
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
