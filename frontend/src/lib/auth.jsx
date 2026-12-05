import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, setCsrfToken } from "./api.js";

const AuthContext = createContext(null);

export const ROLE_HOME = {
  homeowner: "/app/homeowner",
  contractor: "/app/contractor",
  supplier: "/app/supplier",
  pm: "/app/pm",
  admin: "/app/admin",
};

export const ROLE_LABEL = {
  homeowner: "Homeowner",
  contractor: "Contractor",
  supplier: "Supplier",
  pm: "Project manager",
  admin: "Admin",
};

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [status, setStatus] = useState("loading");

  useEffect(() => {
    let cancelled = false;
    // The session cookie is httpOnly, so ask the server who we are.
    api("/api/auth/session")
      .then(({ user: me }) => {
        if (cancelled) return;
        setUser(me);
        setStatus(me ? "authenticated" : "anonymous");
      })
      .catch(() => {
        if (cancelled) return;
        setUser(null);
        setStatus("unavailable");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const onUnauthorized = () => {
      setUser(null);
      setStatus("anonymous");
    };
    window.addEventListener("homelynk:unauthorized", onUnauthorized);
    return () => window.removeEventListener("homelynk:unauthorized", onUnauthorized);
  }, []);

  const finish = useCallback((result) => {
    setCsrfToken(result.csrf_token);
    setUser(result.user);
    setStatus("authenticated");
    return result.user;
  }, []);

  const login = useCallback(
    async (email, password) => finish(await api("/api/auth/login", { method: "POST", body: { email, password } })),
    [finish],
  );

  const signup = useCallback(
    async (payload) => finish(await api("/api/auth/signup", { method: "POST", body: payload })),
    [finish],
  );

  const resetPassword = useCallback(
    async (token, password) => finish(await api("/api/auth/password/reset", { method: "POST", body: { token, password } })),
    [finish],
  );

  /** Clear the session cookie, then reload so no signed-in state lingers in memory. */
  const logout = useCallback(async (redirectTo = "/") => {
    try {
      await api("/api/auth/logout", { method: "POST" });
    } catch {
      /* the cookie expires on its own; carry on */
    }
    setCsrfToken(null);
    window.location.assign(`${import.meta.env.BASE_URL.replace(/\/$/, "")}${redirectTo}`);
  }, []);

  const refresh = useCallback(async () => {
    const me = await api("/api/auth/me");
    setUser(me);
    return me;
  }, []);

  const value = useMemo(
    () => ({ user, status, login, signup, resetPassword, logout, refresh, setUser }),
    [user, status, login, signup, resetPassword, logout, refresh],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside <AuthProvider>");
  return context;
}
