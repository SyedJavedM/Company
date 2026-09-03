import React, { createContext, useContext, useEffect, useState } from "react";
import { http } from "@/lib/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Mount-once bootstrap; `http` is a stable module import.
    // CRITICAL: If returning from OAuth callback, skip the /me check.
    // AuthCallback will exchange the session_id and establish the session first.
    if (window.location.hash?.includes('session_id=')) {
      setLoading(false);
      return;
    }
    http.get("/auth/me")
      .then((r) => setUser(r.data))
      .catch(() => { /* anonymous visitor — no active session */ })
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const login = async (email, password) => {
    const r = await http.post("/auth/login", { email, password });
    setUser(r.data.user);
    return r.data.user;
  };

  const register = async (payload) => {
    const r = await http.post("/auth/register", payload);
    setUser(r.data.user);
    return r.data.user;
  };

  const applyUser = (u) => setUser(u);

  const logout = async () => {
    try {
      await http.post("/auth/logout");
    } catch (err) {
      console.warn("Logout request failed:", err?.response?.status || err.message);
    }
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, applyUser, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
