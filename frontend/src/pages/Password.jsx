import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import Button from "../components/Button.jsx";
import Card from "../components/Card.jsx";
import EyebrowLabel from "../components/EyebrowLabel.jsx";
import FormField from "../components/FormField.jsx";
import { api } from "../lib/api.js";
import { ROLE_HOME, useAuth } from "../lib/auth.jsx";
import cx from "../lib/cx.js";
import styles from "./Login.module.css";

function Frame({ title, lead, children }) {
  return (
    <section className={styles.page}>
      <div className={cx("container", styles.inner)}>
        <div className={styles.copy}>
          <EyebrowLabel>Your HomeLink account</EyebrowLabel>
          <h1 className="h-hero">{title}</h1>
          <p className={styles.lead}>{lead}</p>
          <p className={styles.small}>
            Remembered it?{" "}
            <Link to="/login" className="link-accent">
              Log in
            </Link>
          </p>
        </div>
        <div className={styles.side}>{children}</div>
      </div>
    </section>
  );
}

export function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  const [busy, setBusy] = useState(false);

  async function onSubmit(event) {
    event.preventDefault();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError("Enter a valid email address.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const result = await api("/api/auth/password/forgot", { method: "POST", body: { email: email.trim() } });
      setDone(result.message);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Frame
      title={
        <>
          Reset your <span className="accent">password.</span>
        </>
      }
      lead="Enter the email you signed up with. We'll send a link that works for one hour."
    >
      <Card as="form" accent="top" shadow onSubmit={onSubmit} noValidate className={styles.card}>
        {done ? (
          <div role="status">
            <p className={styles.doneTitle}>Check your email</p>
            <p className={styles.doneBody}>{done} It can take a minute or two, and it may land in junk mail.</p>
          </div>
        ) : (
          <>
            <div className={styles.fields}>
              <FormField
                label="Email"
                type="email"
                value={email}
                onChange={(value) => {
                  setEmail(value);
                  setError("");
                }}
                error={error}
                autoComplete="email"
              />
            </div>
            <Button type="submit" block size="lg" loading={busy} className={styles.submit}>
              Send reset link
            </Button>
          </>
        )}
      </Card>
    </Frame>
  );
}

export function ResetPassword() {
  const { resetPassword } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  // Read the token once, then take it out of the address bar and browser history.
  const [token] = useState(() => params.get("token") || "");
  const [form, setForm] = useState({ password: "", confirm: "" });
  const [errors, setErrors] = useState({});
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (params.get("token")) window.history.replaceState(null, "", window.location.pathname);
  }, [params]);

  const set = (name) => (value) => {
    setForm((prev) => ({ ...prev, [name]: value }));
    setErrors((prev) => ({ ...prev, [name]: undefined }));
  };

  async function onSubmit(event) {
    event.preventDefault();
    const found = {};
    if (form.password.length < 8) found.password = "Use at least 8 characters.";
    if (form.confirm !== form.password) found.confirm = "The two passwords don't match.";
    setErrors(found);
    setMessage("");
    if (Object.keys(found).length) return;
    setBusy(true);
    try {
      const user = await resetPassword(token, form.password);
      navigate(ROLE_HOME[user.role] || "/", { replace: true });
    } catch (err) {
      setMessage(err.message);
      setBusy(false);
    }
  }

  return (
    <Frame
      title={
        <>
          Choose a new <span className="accent">password.</span>
        </>
      }
      lead="Saving it signs you out everywhere else, in case someone else had your old one."
    >
      <Card as="form" accent="top" shadow onSubmit={onSubmit} noValidate className={styles.card}>
        {!token ? (
          <div role="alert">
            <p className={styles.doneTitle}>This link is incomplete</p>
            <p className={styles.doneBody}>
              Open the link from your email again, or{" "}
              <Link to="/forgot-password" className="link-accent">
                ask for a new one
              </Link>
              .
            </p>
          </div>
        ) : (
          <>
            <div className={styles.fields}>
              <FormField
                label="New password"
                type="password"
                value={form.password}
                onChange={set("password")}
                error={errors.password}
                autoComplete="new-password"
                hint="At least 8 characters."
              />
              <FormField
                label="Type it again"
                type="password"
                value={form.confirm}
                onChange={set("confirm")}
                error={errors.confirm}
                autoComplete="new-password"
              />
            </div>
            {message && (
              <p className={styles.error} role="alert">
                {message}{" "}
                {/expired|used/i.test(message) && (
                  <Link to="/forgot-password" className="link-accent">
                    Get a new link
                  </Link>
                )}
              </p>
            )}
            <Button type="submit" block size="lg" loading={busy} className={styles.submit}>
              Save new password
            </Button>
          </>
        )}
      </Card>
    </Frame>
  );
}
