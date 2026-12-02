import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import PublicLayout from "./components/layouts/PublicLayout.jsx";
import RequireAuth from "./components/RequireAuth.jsx";
import ScrollToHash from "./components/ScrollToHash.jsx";
import { AuthProvider, ROLE_HOME, useAuth } from "./lib/auth.jsx";
import Budget from "./pages/Budget.jsx";
import Financing from "./pages/Financing.jsx";
import Home from "./pages/Home.jsx";
import Login from "./pages/Login.jsx";
import NotFound from "./pages/NotFound.jsx";
import ProjectManagers from "./pages/ProjectManagers.jsx";
import SubTradeBids from "./pages/SubTradeBids.jsx";
import Suppliers from "./pages/Suppliers.jsx";

const HomeownerDashboard = lazy(() => import("./pages/app/HomeownerDashboard.jsx"));
const ContractorDashboard = lazy(() => import("./pages/app/ContractorDashboard.jsx"));
const SupplierDashboard = lazy(() => import("./pages/app/SupplierDashboard.jsx"));
const PmDashboard = lazy(() => import("./pages/app/PmDashboard.jsx"));

function AppHome() {
  const { user, status } = useAuth();
  if (status === "loading") return null;
  return <Navigate to={user ? ROLE_HOME[user.role] || "/" : "/login"} replace />;
}

function Loading() {
  return (
    <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", background: "var(--paper)" }}>
      <span className="spinner" style={{ color: "var(--accent)" }} aria-label="Loading" />
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <AuthProvider>
        <ScrollToHash />
        <Suspense fallback={<Loading />}>
          <Routes>
            <Route element={<PublicLayout />}>
              <Route path="/" element={<Home />} />
              <Route path="/budget" element={<Budget />} />
              <Route path="/financing" element={<Financing />} />
              <Route path="/project-managers" element={<ProjectManagers />} />
              <Route path="/sub-trade-bids" element={<SubTradeBids />} />
              <Route path="/suppliers" element={<Suppliers />} />
              <Route path="/login" element={<Login />} />
              <Route path="*" element={<NotFound />} />
            </Route>
            <Route path="/contractors" element={<Navigate to={{ pathname: "/", hash: "#contractors" }} replace />} />
            <Route path="/app" element={<AppHome />} />
            <Route
              path="/app/homeowner/*"
              element={
                <RequireAuth role="homeowner">
                  <HomeownerDashboard />
                </RequireAuth>
              }
            />
            <Route
              path="/app/contractor/*"
              element={
                <RequireAuth role="contractor">
                  <ContractorDashboard />
                </RequireAuth>
              }
            />
            <Route
              path="/app/supplier/*"
              element={
                <RequireAuth role="supplier">
                  <SupplierDashboard />
                </RequireAuth>
              }
            />
            <Route
              path="/app/pm/*"
              element={
                <RequireAuth role="pm">
                  <PmDashboard />
                </RequireAuth>
              }
            />
          </Routes>
        </Suspense>
      </AuthProvider>
    </BrowserRouter>
  );
}
