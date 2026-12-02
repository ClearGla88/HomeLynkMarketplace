import { Navigate, useLocation } from "react-router-dom";
import { ROLE_HOME, useAuth } from "../lib/auth.jsx";

/** Gate a route behind login (and optionally a role). */
export default function RequireAuth({ role, children }) {
  const { user, status } = useAuth();
  const location = useLocation();

  if (status === "loading") {
    return (
      <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", color: "#fff" }}>
        <span className="spinner" aria-label="Loading" />
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace state={{ from: `${location.pathname}${location.search}`, role }} />;
  }
  if (role && user.role !== role) {
    return <Navigate to={ROLE_HOME[user.role] || "/"} replace />;
  }
  return children;
}
