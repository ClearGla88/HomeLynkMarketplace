import { lazy, Suspense } from "react";
import { createBrowserRouter, createRoutesFromElements, RouterProvider, Outlet, Navigate, Route } from "react-router-dom";
import PublicLayout from "./components/layouts/PublicLayout.jsx";
import RequireAuth from "./components/RequireAuth.jsx";
import ScrollToHash from "./components/ScrollToHash.jsx";
import { AuthProvider, ROLE_HOME, useAuth } from "./lib/auth.jsx";
import Budget from "./pages/Budget.jsx";
import Financing from "./pages/Financing.jsx";
import Home from "./pages/Home.jsx";
import { BillingReturn, DemoCheckout } from "./pages/Checkout.jsx";
import Login from "./pages/Login.jsx";
import { Contact, Privacy, Terms } from "./pages/Legal.jsx";
import NotFound from "./pages/NotFound.jsx";
import { ForgotPassword, ResetPassword } from "./pages/Password.jsx";
import ProjectManagers from "./pages/ProjectManagers.jsx";
import SubTradeBids from "./pages/SubTradeBids.jsx";
import Suppliers from "./pages/Suppliers.jsx";

const HomeownerDashboard = lazy(() => import("./pages/app/HomeownerDashboard.jsx"));
const ContractorDashboard = lazy(() => import("./pages/app/ContractorDashboard.jsx"));
const SupplierDashboard = lazy(() => import("./pages/app/SupplierDashboard.jsx"));
const PmDashboard = lazy(() => import("./pages/app/PmDashboard.jsx"));
const AdminDashboard = lazy(() => import("./pages/app/AdminDashboard.jsx"));
const ROUTER_BASENAME = import.meta.env.BASE_URL === "/" ? "/" : import.meta.env.BASE_URL.replace(/\/$/, "");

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

function Root() {
  return <AuthProvider><ScrollToHash /><Suspense fallback={<Loading />}><Outlet /></Suspense></AuthProvider>;
}

const router = createBrowserRouter(createRoutesFromElements(
  <Route element={<Root />}>
            <Route element={<PublicLayout />}>
              <Route path="/" element={<Home />} />
              <Route path="/budget" element={<Budget />} />
              <Route path="/financing" element={<Financing />} />
              <Route path="/project-managers" element={<ProjectManagers />} />
              <Route path="/sub-trade-bids" element={<SubTradeBids />} />
              <Route path="/suppliers" element={<Suppliers />} />
              <Route path="/login" element={<Login />} />
              <Route path="/privacy" element={<Privacy />} />
              <Route path="/terms" element={<Terms />} />
              <Route path="/contact" element={<Contact />} />
              <Route path="/forgot-password" element={<ForgotPassword />} />
              <Route path="/reset-password" element={<ResetPassword />} />
              <Route
                path="/billing/checkout"
                element={
                  <RequireAuth role="contractor">
                    <DemoCheckout />
                  </RequireAuth>
                }
              />
              <Route
                path="/billing/return"
                element={
                  <RequireAuth role="contractor">
                    <BillingReturn />
                  </RequireAuth>
                }
              />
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
              path="/app/admin/*"
              element={
                <RequireAuth role="admin">
                  <AdminDashboard />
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
          </Route>
), { basename: ROUTER_BASENAME });

export default function App() {
  return <RouterProvider router={router} />;
}
