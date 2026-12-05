import { useState } from "react";
import Button from "../../components/Button.jsx";
import FormField from "../../components/FormField.jsx";
import MarketingConsent from "../../components/MarketingConsent.jsx";
import { api } from "../../lib/api.js";
import { useAuth } from "../../lib/auth.jsx";
import styles from "./Dashboard.module.css";
import { Notice } from "./parts.jsx";

const WHAT_WE_SEND = {
  homeowner: "Contractors who say they're interested in your project, and updates on your posts.",
  contractor: "New homeowner leads, bids on your packages, jobs you win, and receipts for payments.",
  supplier: "Account notices. Product results stay on this dashboard.",
  pm: "New consultation requests.",
  admin: "Staff notices.",
};

/**
 * Email and text-message preferences. Password resets and receipts are always emailed.
 * Pass showPhone to let the user add or change the number texts go to.
 */
export default function NotificationSettings({ showPhone = false }) {
  const { user, setUser } = useAuth();
  const [form, setForm] = useState({
    notify_email: user.notify_email,
    notify_sms: user.notify_sms,
    marketing_opt_in: user.marketing_opt_in,
    phone: user.phone || "",
  });
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null);

  const set = (name) => (value) => setForm((prev) => ({ ...prev, [name]: value }));
  const phone = showPhone ? form.phone.trim() : user.phone || "";

  async function save(event) {
    event.preventDefault();
    if (form.notify_sms && !phone) {
      setNotice({ tone: "error", text: "Add a mobile number to get text messages." });
      return;
    }
    setBusy(true);
    setNotice(null);
    try {
      const body = {
        notify_email: form.notify_email,
        notify_sms: form.notify_sms,
        marketing_opt_in: form.marketing_opt_in,
      };
      if (showPhone) body.phone = phone || null;
      setUser(await api("/api/auth/me", { method: "PATCH", body }));
      setNotice({ tone: "success", text: "Notification settings saved." });
    } catch (err) {
      setNotice({ tone: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={styles.section}>
      <h2 className={styles.sectionTitle}>Notifications</h2>
      <form className={styles.formCard} onSubmit={save} noValidate>
        <p className={styles.formNote} style={{ marginBottom: 18 }}>
          What we send: {WHAT_WE_SEND[user.role] || WHAT_WE_SEND.homeowner}
        </p>
        <div className={styles.formGrid}>
          <FormField
            type="checkbox"
            label={`Email me at ${user.email}`}
            value={form.notify_email}
            onChange={set("notify_email")}
            span={2}
          />
          <FormField
            type="checkbox"
            label={phone ? `Text me at ${phone}` : "Text me (add a mobile number)"}
            value={form.notify_sms}
            onChange={set("notify_sms")}
            span={2}
          />
          <MarketingConsent
            value={form.marketing_opt_in}
            onChange={set("marketing_opt_in")}
          />
          {showPhone && (
            <FormField
              label="Mobile number"
              type="tel"
              autoComplete="tel"
              placeholder="705-555-0123"
              value={form.phone}
              onChange={set("phone")}
            />
          )}
        </div>
        {notice && (
          <Notice tone={notice.tone} className={styles.formNotice}>
            {notice.text}
          </Notice>
        )}
        <div className={styles.formActions}>
          <Button type="submit" loading={busy}>
            Save notification settings
          </Button>
          <span className={styles.formNote}>
            Password resets and payment receipts are always emailed. Other emails include an unsubscribe link.
          </span>
        </div>
      </form>
    </div>
  );
}
