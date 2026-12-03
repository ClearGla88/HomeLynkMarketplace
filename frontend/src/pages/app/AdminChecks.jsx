import { useState } from "react";
import { Link } from "react-router-dom";
import Button from "../../components/Button.jsx";
import FormField from "../../components/FormField.jsx";
import { api } from "../../lib/api.js";
import { useApi } from "../../lib/hooks.js";
import styles from "./Dashboard.module.css";
import { Loading, Notice, PageHeader, StatusPill } from "./parts.jsx";

/**
 * Admin, Launch checks: one real email, one real text, a Stripe setup check and one
 * S3 upload, run on this server against the live services (backend/ops/checks.py).
 */

const BACKEND_LABEL = { smtp: "SMTP", twilio: "Twilio", stripe: "Stripe", s3: "S3" };

const RESULT = {
  pass: ["success", "Pass"],
  fail: ["accent", "Fail"],
  skipped: ["muted", "Skipped"],
};

const TARGET = {
  email: { label: "Send the test email to", type: "email", inputMode: "email", autoComplete: "email" },
  sms: { label: "Send the test text to", type: "tel", inputMode: "tel", autoComplete: "tel", placeholder: "705-555-0123" },
};

function factLabel(key) {
  const text = key.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function factValue(value) {
  if (value === true) return "yes";
  if (value === false) return "no";
  if (value === null || value === undefined || value === "") return "—";
  if (Array.isArray(value)) return value.join(", ");
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function ranAt(iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString("en-CA", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit", second: "2-digit" });
}

function CheckOutcome({ result }) {
  const [tone, label] = RESULT[result.status] || ["muted", result.status];
  const facts = Object.entries(result.data || {});
  return (
    <div className={styles.checkResult}>
      <div className={styles.checkResultHead}>
        <StatusPill tone={tone}>{label}</StatusPill>
        <span className={styles.fee}>
          Ran <time dateTime={result.ran_at}>{ranAt(result.ran_at)}</time>
        </span>
      </div>
      <p className={styles.checkDetail}>{result.detail}</p>
      {facts.length > 0 && (
        <details className={styles.checkFacts}>
          <summary>Details</summary>
          <dl>
            {facts.map(([key, value]) => (
              <div key={key} className={styles.checkFact}>
                <dt>{factLabel(key)}</dt>
                <dd>{factValue(value)}</dd>
              </div>
            ))}
          </dl>
        </details>
      )}
    </div>
  );
}

function CheckCard({ check }) {
  const [to, setTo] = useState(check.default_target || "");
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const target = TARGET[check.name];
  const backend = BACKEND_LABEL[check.backend] || check.backend;
  const titleId = `check-${check.name}`;

  async function run(event) {
    event.preventDefault();
    setRunning(true);
    setError("");
    try {
      const body = check.needs_target ? { to: to.trim() || null } : {};
      setResult(await api(`/api/admin/checks/${check.name}`, { method: "POST", body }));
    } catch (err) {
      setError(err.message);
    } finally {
      setRunning(false);
    }
  }

  return (
    <article className={styles.card} aria-labelledby={titleId}>
      <div className={styles.adminUserHead}>
        <h2 id={titleId} className={styles.cardTitle}>
          {check.label}
        </h2>
        <StatusPill tone={check.configured ? "success" : "muted"}>
          {check.configured ? `Set up: ${backend}` : `Not set up: ${backend}`}
        </StatusPill>
      </div>
      <p className={styles.desc}>{check.description}</p>

      <form className={styles.checkRun} onSubmit={run} noValidate>
        {target && (
          <FormField
            label={target.label}
            type={target.type}
            inputMode={target.inputMode}
            autoComplete={target.autoComplete}
            placeholder={target.placeholder}
            value={to}
            onChange={setTo}
            className={styles.checkTarget}
          />
        )}
        <Button
          type="submit"
          size="sm"
          loading={running}
          aria-label={running ? `Running the ${check.label} check` : `Run check: ${check.label}`}
        >
          {running ? "Running…" : "Run check"}
        </Button>
      </form>

      <div aria-live="polite">
        {error && (
          <Notice tone="error" className={styles.formNotice}>
            {error}
          </Notice>
        )}
        {result && <CheckOutcome result={result} />}
      </div>
    </article>
  );
}

function TestPurchase() {
  return (
    <section className={styles.section} aria-labelledby="stripe-test-purchase">
      <h2 id="stripe-test-purchase" className={styles.sectionTitle}>
        Stripe test purchase
      </h2>
      <div className={styles.card}>
        <p className={styles.desc}>
          With test keys (sk_test_), run one checkout end to end. Stripe&apos;s test card never charges anyone, and it
          doesn&apos;t work with live keys.
        </p>
        <ol className={styles.checkSteps}>
          <li>Sign in as a contractor, in a private window or another browser.</li>
          <li>
            Top up $50 of bid credit and pay with Stripe&apos;s test card{" "}
            <span className={styles.mono}>4242 4242 4242 4242</span>, any future expiry date and any CVC.
          </li>
          <li>Confirm the $50 credit appears on the contractor&apos;s Plan &amp; profile page.</li>
          <li>Start Pro Bidder monthly with the same card and confirm the plan shows Pro.</li>
          <li>Cancel Pro Bidder. With Stripe it stays on until the end of the paid month.</li>
          <li>
            Back here, open <Link to="/app/admin/payments">Payments</Link> and check that both payments show as Paid.
          </li>
          <li>
            In the Stripe dashboard, open the webhook endpoint and check that its recent deliveries succeeded. That
            proves the signing secret matches.
          </li>
        </ol>
      </div>
    </section>
  );
}

export default function AdminChecks() {
  const checks = useApi("/api/admin/checks");
  const data = checks.data;
  return (
    <>
      <PageHeader
        eyebrow="Admin"
        title="Launch checks"
        sub="Run these before launch, and again after you change a key. Each check uses the real service."
      />
      {checks.loading && !data && <Loading />}
      {checks.error && <Notice tone="error">{checks.error.message}</Notice>}
      {data && (
        <>
          {data.warnings.length > 0 && (
            <Notice tone="error">
              <strong>Fix these settings before launch:</strong>
              <ul className={styles.checkWarnings}>
                {data.warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
            </Notice>
          )}
          <p className={styles.checkSite}>
            Site address (HOMELYNK_PUBLIC_URL): <span className={styles.mono}>{data.public_url}</span>
          </p>
          <div className={styles.list}>
            {data.checks.map((check) => (
              <CheckCard key={check.name} check={check} />
            ))}
          </div>
          <TestPurchase />
        </>
      )}
    </>
  );
}
