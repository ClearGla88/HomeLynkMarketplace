import { CheckCircle2 } from "lucide-react";
import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api.js";
import cx from "../lib/cx.js";
import { useApi } from "../lib/hooks.js";
import Button from "./Button.jsx";
import Card from "./Card.jsx";
import FormField from "./FormField.jsx";
import MarketingConsent, { MarketingContact } from "./MarketingConsent.jsx";
import Segmented from "./Segmented.jsx";
import styles from "./LeadForm.module.css";

const TOP_LEVEL = new Set(["name", "email", "phone", "town"]);
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function resolve(valueOrFn, tab) {
  return typeof valueOrFn === "function" ? valueOrFn(tab) : valueOrFn;
}

/**
 * A config-driven form that posts to POST /api/leads.
 * `fields`, `submitLabel` and `consentLabel` may be functions of the active tab.
 * name/email/phone/town go to top-level lead columns; everything else goes into `details`.
 */
export default function LeadForm({
  kind,
  fields,
  tabs,
  initialTab,
  submitLabel = "Submit",
  consentLabel,
  marketingLabel,
  successTitle = "Thanks, we've got it.",
  source,
  className,
}) {
  const [tab, setTab] = useState(initialTab || tabs?.[0]?.value);
  const [values, setValues] = useState({});
  const [consent, setConsent] = useState(false);
  const [marketing, setMarketing] = useState(false);
  const [website, setWebsite] = useState("");
  const [errors, setErrors] = useState({});
  const [status, setStatus] = useState({ state: "idle", message: "" });
  const formRef = useRef(null);
  const emailSignup = kind === "early_access" || kind === "bidding_early_access";
  const marketingInfo = useApi(emailSignup ? "/api/auth/marketing" : null);

  const activeFields = resolve(fields, tab);

  const update = (name) => (value) => {
    setValues((prev) => ({ ...prev, [name]: value }));
    setErrors((prev) => ({ ...prev, [name]: undefined }));
  };

  function validate() {
    const found = {};
    for (const field of activeFields) {
      const value = values[field.name];
      const empty = value === undefined || value === null || value === "" || (Array.isArray(value) && !value.length);
      if (field.required && empty) found[field.name] = field.requiredMessage || "This field is required.";
      else if (field.type === "email" && value && !EMAIL_RE.test(String(value).trim())) {
        found[field.name] = "Enter a valid email address.";
      }
    }
    if (!consent) found.consent = "Please tick the box so we can contact you.";
    return found;
  }

  async function onSubmit(event) {
    event.preventDefault();
    const found = validate();
    setErrors(found);
    if (Object.keys(found).length) {
      requestAnimationFrame(() => formRef.current?.querySelector("[aria-invalid='true']")?.focus());
      return;
    }
    const activeNames = new Set(activeFields.map((f) => f.name));
    const details = {};
    for (const [key, value] of Object.entries(values)) {
      if (activeNames.has(key) && !TOP_LEVEL.has(key) && value !== "" && value !== undefined) details[key] = value;
    }
    if (tab) details.audience = tab;
    if (source) details.source = source;

    setStatus({ state: "sending", message: "" });
    try {
      const result = await api("/api/leads", {
        method: "POST",
        body: {
          kind,
          name: (values.name || "").trim(),
          email: (values.email || "").trim(),
          phone: values.phone?.trim() || null,
          town: values.town || null,
          details,
          consent,
          marketing_opt_in: marketing,
          website: website || null,
        },
      });
      setStatus({ state: "done", message: result.message });
    } catch (error) {
      setStatus({ state: "error", message: error.message });
    }
  }

  function reset() {
    setValues({});
    setConsent(false);
    setMarketing(false);
    setErrors({});
    setStatus({ state: "idle", message: "" });
  }

  if (status.state === "done") {
    return (
      <Card accent="top" shadow className={cx(styles.form, styles.done, className)}>
        <div role="status" className={styles.success}>
          <CheckCircle2 className={styles.successIcon} size={40} strokeWidth={1.6} aria-hidden="true" />
          <h3 className={styles.successTitle}>{successTitle}</h3>
          <p className={styles.successBody}>{status.message}</p>
          <Button variant="ghost" size="sm" onClick={reset}>
            Send another
          </Button>
        </div>
      </Card>
    );
  }

  return (
    <Card as="form" accent="top" shadow className={cx(styles.form, className)} onSubmit={onSubmit} noValidate>
      <div ref={formRef}>
        {tabs && (
          <Segmented
            className={styles.tabs}
            label="Who are you?"
            options={tabs}
            value={tab}
            onChange={(next) => {
              setTab(next);
              setErrors({});
            }}
          />
        )}
        <div className={styles.grid}>
          {activeFields.map(({ requiredMessage, ...field }) => (
            <FormField
              key={`${tab}-${field.name}`}
              {...field}
              value={values[field.name]}
              onChange={update(field.name)}
              error={errors[field.name]}
            />
          ))}
        </div>

        <div className={styles.honeypot} aria-hidden="true">
          <label>
            Leave this empty
            <input tabIndex={-1} autoComplete="off" value={website} onChange={(e) => setWebsite(e.target.value)} />
          </label>
        </div>

        <div className={styles.consents}>
          <FormField
            type="checkbox"
            label={resolve(consentLabel, tab)}
            value={consent}
            onChange={(checked) => {
              setConsent(checked);
              setErrors((prev) => ({ ...prev, consent: undefined }));
            }}
            error={errors.consent}
          />
          {emailSignup && marketingInfo.data?.mailing_address && <MarketingContact address={marketingInfo.data.mailing_address} />}
          {emailSignup && !marketingInfo.loading && !marketingInfo.data?.mailing_address && (
            <p className={styles.privacy}>Email sign-ups are temporarily unavailable. Please try again later.</p>
          )}
          {marketingLabel && <MarketingConsent label={marketingLabel} value={marketing} onChange={setMarketing} />}
        </div>
        <p className={styles.privacy}>
          See our <Link to="/privacy">privacy policy</Link> for how we use your information.
        </p>

        {status.state === "error" && (
          <p className={styles.formError} role="alert">
            {status.message}
          </p>
        )}

        <Button type="submit" block size="lg" loading={status.state === "sending"} disabled={emailSignup && !marketingInfo.data?.mailing_address} className={styles.submit}>
          {resolve(submitLabel, tab)}
        </Button>
      </div>
    </Card>
  );
}
