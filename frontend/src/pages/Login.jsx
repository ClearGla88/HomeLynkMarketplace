import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import Button from "../components/Button.jsx";
import Card from "../components/Card.jsx";
import EyebrowLabel from "../components/EyebrowLabel.jsx";
import FormField from "../components/FormField.jsx";
import MarketingConsent from "../components/MarketingConsent.jsx";
import Segmented from "../components/Segmented.jsx";
import { ROLE_HOME, useAuth } from "../lib/auth.jsx";
import cx from "../lib/cx.js";
import { CONTRACTOR_TRADES, TOWNS } from "../lib/options.js";
import styles from "./Login.module.css";

const SHOW_DEMO = import.meta.env.VITE_SHOW_DEMO !== "false";
const DEMO_PASSWORD = "homelynk-demo";
const DEMO_ACCOUNTS = [
  { role: "homeowner", label: "Homeowner", name: "Sam Taylor", email: "sam@homelynk.example" },
  { role: "contractor", label: "Contractor", name: "Jordan Reid", email: "jordan@homelynk.example" },
  { role: "supplier", label: "Supplier", name: "Alex Morgan", email: "alex@homelynk.example" },
  { role: "admin", label: "Admin", name: "Morgan Lee", email: "admin@homelynk.example" },
];

// Members-only pages outside the dashboards that any role returns to after logging in.
const MEMBER_PAGES = ["/budget"];

const ROLES = [
  { value: "homeowner", label: "Homeowner" },
  { value: "contractor", label: "Contractor" },
  { value: "supplier", label: "Supplier" },
];

export default function Login() {
  const { login, signup } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mode, setMode] = useState(location.state?.mode === "signup" ? "signup" : "login");
  const [form, setForm] = useState({ role: location.state?.role || "homeowner", trade: "general" });
  const [errors, setErrors] = useState({});
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const set = (name) => (value) => {
    setForm((prev) => ({ ...prev, [name]: value }));
    setErrors((prev) => ({ ...prev, [name]: undefined }));
  };

  function goHome(user) {
    const from = location.state?.from;
    const home = ROLE_HOME[user.role] || "/";
    const back = from && (from.startsWith(home) || MEMBER_PAGES.some((page) => from === page || from.startsWith(`${page}?`)));
    navigate(back ? from : home, { replace: true });
  }

  function validate() {
    const found = {};
    if (!form.email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) found.email = "Enter a valid email address.";
    if (!form.password) found.password = "Enter your password.";
    if (mode === "signup") {
      if (!form.name?.trim()) found.name = "Enter your name.";
      if (form.password && form.password.length < 8) found.password = "Use at least 8 characters.";
      if (form.role !== "homeowner" && !form.company?.trim()) found.company = "Enter your company name.";
    }
    return found;
  }

  async function onSubmit(event) {
    event.preventDefault();
    const found = validate();
    setErrors(found);
    setMessage("");
    if (Object.keys(found).length) return;
    setBusy(true);
    try {
      const user =
        mode === "login"
          ? await login(form.email.trim(), form.password)
          : await signup({
              email: form.email.trim(),
              password: form.password,
              name: form.name.trim(),
              role: form.role,
              company: form.role === "homeowner" ? null : form.company?.trim() || null,
              town: form.town || null,
              trade: form.role === "contractor" ? form.trade || "general" : null,
              marketing_opt_in: Boolean(form.marketing_opt_in),
            });
      goHome(user);
    } catch (error) {
      setMessage(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function demoLogin(account) {
    setBusy(true);
    setMessage("");
    try {
      goHome(await login(account.email, DEMO_PASSWORD));
    } catch (error) {
      setMessage(error.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className={styles.page}>
      <div className={cx("container", styles.inner)}>
        <div className={styles.copy}>
          <EyebrowLabel>Your HomeLynk account</EyebrowLabel>
          <h1 className="h-hero">
            {mode === "login" ? (
              <>
                Welcome <span className="accent">back.</span>
              </>
            ) : (
              <>
                Join <span className="accent">HomeLynk.</span>
              </>
            )}
          </h1>
          <p className={styles.lead}>
            Homeowners track their projects and choose who they talk to. Contractors find work and manage bids. Suppliers
            manage the products homeowners see in the budget planner.
          </p>
          <p className={styles.small}>Create a free account to use the budget planner.</p>
        </div>

        <div className={styles.side}>
          <Card as="form" accent="top" shadow onSubmit={onSubmit} noValidate className={styles.card}>
            <Segmented
              label="Log in or create an account"
              options={[
                { value: "login", label: "Log in" },
                { value: "signup", label: "Create account" },
              ]}
              value={mode}
              onChange={(next) => {
                setMode(next);
                setErrors({});
                setMessage("");
              }}
              className={styles.modes}
            />

            {mode === "signup" && (
              <div className={styles.role}>
                <p className={styles.roleLabel}>I am a</p>
                <Segmented label="Account type" size="sm" options={ROLES} value={form.role} onChange={set("role")} />
              </div>
            )}

            <div className={styles.fields}>
              {mode === "signup" && (
                <FormField label="Name" value={form.name} onChange={set("name")} error={errors.name} autoComplete="name" />
              )}
              {mode === "signup" && form.role !== "homeowner" && (
                <FormField
                  label="Company"
                  value={form.company}
                  onChange={set("company")}
                  error={errors.company}
                  autoComplete="organization"
                />
              )}
              <FormField
                label="Email"
                type="email"
                value={form.email}
                onChange={set("email")}
                error={errors.email}
                autoComplete="email"
              />
              <FormField
                label="Password"
                type="password"
                value={form.password}
                onChange={set("password")}
                error={errors.password}
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                hint={mode === "signup" ? "At least 8 characters." : undefined}
              />
              {mode === "login" && (
                <p className={styles.forgot}>
                  <Link to="/forgot-password" className="link-accent">
                    Forgot password?
                  </Link>
                </p>
              )}
              {mode === "signup" && <FormField label="Town" type="select" options={TOWNS} value={form.town} onChange={set("town")} />}
              {mode === "signup" && form.role === "contractor" && (
                <FormField
                  label="Your trade"
                  type="select"
                  options={CONTRACTOR_TRADES}
                  value={form.trade}
                  onChange={set("trade")}
                  placeholder={false}
                />
              )}
              {mode === "signup" && (
                <MarketingConsent
                  label="Yes, email me HomeLynk news, offers and updates. I can unsubscribe at any time."
                  value={form.marketing_opt_in}
                  onChange={set("marketing_opt_in")}
                />
              )}
            </div>

            {mode === "signup" && (
              <p className={styles.small}>
                By creating an account, you agree to our <Link to="/terms" className="link-accent">terms</Link> and
                acknowledge our <Link to="/privacy" className="link-accent">privacy policy</Link>.
              </p>
            )}
            {message && (
              <p className={styles.error} role="alert">
                {message}
              </p>
            )}
            <Button type="submit" block size="lg" loading={busy} className={styles.submit}>
              {mode === "login" ? "Log in" : "Create account"}
            </Button>
          </Card>

          {SHOW_DEMO && (
            <div className={styles.demo}>
              <p className={styles.demoTitle}>Try a demo account</p>
              <div className={styles.demoGrid}>
                {DEMO_ACCOUNTS.map((account) => (
                  <button
                    key={account.role}
                    type="button"
                    className={styles.demoButton}
                    onClick={() => demoLogin(account)}
                    disabled={busy}
                  >
                    <span className={styles.demoRole}>{account.label}</span>
                    <span className={styles.demoName}>{account.name}</span>
                  </button>
                ))}
              </div>
              <p className={styles.demoNote}>
                Sample data only. Demo password: <code>{DEMO_PASSWORD}</code>
              </p>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
