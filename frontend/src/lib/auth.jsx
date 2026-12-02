import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, getToken, setToken } from "./api.js";

const AuthContext = createContext(null);

export const ROLE_HOME = {
  homeowner: "/app/homeowner",
  contractor: "/app/contractor",
  supplier: "/app/supplier",
  pm: "/app/pm",
};

export const ROLE_LABEL = {
  homeowner: "Homeowner",
  contractor: "Contractor",
  supplier: "Supplier",
  pm: "Project manager",
};

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [status, setStatus] = useState(() => (getToken() ? "loading" : "anonymous"));

  useEffect(() => {
    if (!getToken()) return undefined;
    let cancelled = false;
    api("/api/auth/me")
      .then((me) => {
        if (cancelled) return;
        setUser(me);
        setStatus("authenticated");
      })
      .catch(() => {
        if (cancelled) return;
        setToken(null);
        setUser(null);
        setStatus("anonymous");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const onUnauthorized = () => {
      setToken(null);
      setUser(null);
      setStatus("anonymous");
    };
    window.addEventListener("homelynk:unauthorized", onUnauthorized);
    return () => window.removeEventListener("homelynk:unauthorized", onUnauthorized);
  }, []);

  const finish = useCallback((result) => {
    setToken(result.access_token);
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

  /**
   * Clear the session. With `redirectTo`, do a full page navigation instead of a state update,
   * so a protected page's route guard doesn't bounce the user to /login on the way out.
   */
  const logout = useCallback((redirectTo) => {
    setToken(null);
    if (redirectTo) {
      window.location.assign(redirectTo);
      return;
    }
    setUser(null);
    setStatus("anonymous");
  }, []);

  const refresh = useCallback(async () => {
    const me = await api("/api/auth/me");
    setUser(me);
    return me;
  }, []);

  const value = useMemo(
    () => ({ user, status, login, signup, logout, refresh, setUser }),
    [user, status, login, signup, logout, refresh],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside <AuthProvider>");
  return context;
}
