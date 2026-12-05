import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import Button from "../../components/Button.jsx";
import { api } from "../../lib/api.js";
import { useAuth } from "../../lib/auth.jsx";
import { cents, money, shortDate } from "../../lib/format.js";
import { useApi } from "../../lib/hooks.js";
import cx from "../../lib/cx.js";
import styles from "./Dashboard.module.css";
import { Loading, Notice, StatusPill } from "./parts.jsx";

const PAYMENT_STATUS = {
  pending: ["muted", "Waiting for payment"],
  paid: ["success", "Paid"],
  failed: ["accent", "Failed"],
  expired: ["muted", "Cancelled"],
  refunded: ["dark", "Refunded"],
};

export function PaymentStatus({ status }) {
  const [tone, label] = PAYMENT_STATUS[status] || ["muted", status];
  return <StatusPill tone={tone}>{label}</StatusPill>;
}

const ENTRY_LABEL = { topup: "Top-up", bid_fee: "Bid fee", lead_fee: "Homeowner lead fee", refund: "Refund", adjustment: "Adjustment" };

/** Bid credit, Pro Bidder subscription, and payment history for a contractor. */
export default function BillingPanel() {
  const { refresh } = useAuth();
  const location = useLocation();
  const billing = useApi("/api/billing");
  const [busy, setBusy] = useState(null);
  const [notice, setNotice] = useState(
    new URLSearchParams(location.search).get("checkout") === "cancelled"
      ? { tone: "info", text: "Checkout cancelled. Nothing was charged." }
      : null,
  );

  // Keep the header (plan, balance) in step with what billing reports.
  const data = billing.data;
  useEffect(() => {
    if (data) refresh().catch(() => {});
  }, [data, refresh]);

  async function checkout(key, path, body) {
    setBusy(key);
    setNotice(null);
    try {
      const result = await api(path, { method: "POST", body });
      window.location.assign(result.checkout_url || result.url);
    } catch (err) {
      setNotice({ tone: "error", text: err.message });
      setBusy(null);
    }
  }

  async function cancel() {
    const text =
      data.provider === "stripe"
        ? "Cancel Pro Bidder? You keep it until the end of the period you've paid for."
        : "Cancel Pro Bidder? In demo mode this switches you to pay per bid right away.";
    if (!window.confirm(text)) return;
    setBusy("cancel");
    setNotice(null);
    try {
      billing.setData(await api("/api/billing/cancel", { method: "POST" }));
      setNotice({ tone: "success", text: "Pro Bidder cancelled." });
    } catch (err) {
      setNotice({ tone: "error", text: err.message });
    } finally {
      setBusy(null);
    }
  }

  if (billing.loading && !data) return <Loading label="Loading billing…" />;
  if (billing.error) return <Notice tone="error">{billing.error.message}</Notice>;
  if (!data) return null;

  const pro = data.plan === "pro";
  const demo = data.provider === "demo";

  return (
    <>
      {demo && (
        <Notice tone="info" className={styles.formNotice}>
          Demo payments: checkout runs on a HomeLynk test page and no card is charged. Set up Stripe to take real payments.
        </Notice>
      )}
      {notice && (
        <Notice tone={notice.tone} className={styles.formNotice}>
          {notice.text}
        </Notice>
      )}

      <div className={styles.planGrid}>
        <div className={cx(styles.plan, !pro && styles.planActive)}>
          <p className={styles.planName}>Pay per bid</p>
          <p className={styles.planPrice}>$10–$95</p>
          <p className={styles.planBody}>
            Per bid, based on the package's contract value. Paid from your bid credit. No monthly commitment.
          </p>
          <div className={styles.planAction}>{!pro && <StatusPill tone="accent">Current plan</StatusPill>}</div>
        </div>
        <div className={cx(styles.plan, pro && styles.planActive)}>
          <p className={styles.planName}>Pro Bidder</p>
          <p className={styles.planPrice}>
            {money(data.pro_prices.month)}
            <span className={styles.planPer}>/month</span>
          </p>
          <p className={styles.planBody}>
            Unlimited bids up to $25,000, half price on bigger jobs. Or {money(data.pro_prices.year)} a year (two months free).
          </p>
          <div className={cx(styles.planAction, styles.planButtons)}>
            {pro ? (
              <>
                <StatusPill tone="accent">
                  {data.plan_ends_at ? `Ends ${shortDate(data.plan_ends_at)}` : "Current plan"}
                </StatusPill>
                {!data.plan_ends_at && (
                  <Button size="sm" variant="ghost" loading={busy === "cancel"} onClick={cancel}>
                    Cancel Pro Bidder
                  </Button>
                )}
              </>
            ) : (
              <>
                <Button size="sm" loading={busy === "month"} onClick={() => checkout("month", "/api/billing/subscribe", { interval: "month" })}>
                  Go Pro monthly
                </Button>
                <Button size="sm" variant="ghost" loading={busy === "year"} onClick={() => checkout("year", "/api/billing/subscribe", { interval: "year" })}>
                  Yearly, {money(data.pro_prices.year)}
                </Button>
              </>
            )}
          </div>
        </div>
      </div>

      <div className={styles.section}>
        <h2 className={styles.sectionTitle}>Bid credit</h2>
        <div className={cx(styles.card, styles.creditCard)}>
          <div>
            <p className={styles.creditLabel}>Balance</p>
            <p className={styles.creditBalance}>{money(data.credit_balance)}</p>
            <p className={styles.formNote}>
              Bid fees come out of this balance. Fees on packages pulled as low-balled come back here automatically.
            </p>
          </div>
          <div className={styles.creditActions}>
            <p className={styles.creditLabel}>Top up</p>
            <div className={styles.planButtons}>
              {data.credit_packs.map((amount) => (
                <Button
                  key={amount}
                  size="sm"
                  variant={amount === 100 ? "primary" : "ghost"}
                  loading={busy === `topup-${amount}`}
                  onClick={() => checkout(`topup-${amount}`, "/api/billing/topup", { amount })}
                >
                  {money(amount)}
                </Button>
              ))}
            </div>
          </div>
        </div>
        {data.can_manage_billing && (
          <p className={styles.formNote} style={{ marginTop: 12 }}>
            Update your card or download invoices in the{" "}
            <button
              type="button"
              className={styles.textButton}
              disabled={busy === "portal"}
              onClick={async () => {
                setBusy("portal");
                try {
                  const { url } = await api("/api/billing/portal", { method: "POST" });
                  window.location.assign(url);
                } catch (err) {
                  setNotice({ tone: "error", text: err.message });
                  setBusy(null);
                }
              }}
            >
              Stripe billing portal
            </button>
            .
          </p>
        )}
        <p className={styles.formNote} style={{ marginTop: 8 }}>
          Prices in Canadian dollars{demo ? "" : ", plus HST where it applies"}.
        </p>
      </div>

      <div className={styles.section}>
        <h2 className={styles.sectionTitle}>Credit history</h2>
        {data.entries.length === 0 ? (
          <p className={styles.formNote}>No credit activity yet.</p>
        ) : (
          <div className={styles.tableWrap}>
            <table className={cx(styles.table, styles.wideTable)}>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>What</th>
                  <th>Note</th>
                  <th className={styles.num}>Amount</th>
                  <th className={styles.num}>Balance</th>
                </tr>
              </thead>
              <tbody>
                {data.entries.map((entry) => (
                  <tr key={entry.id}>
                    <td>{shortDate(entry.created_at)}</td>
                    <td>{ENTRY_LABEL[entry.kind] || entry.kind}</td>
                    <td className={styles.wrapCell}>{entry.note}</td>
                    <td className={cx(styles.num, entry.amount < 0 ? styles.debit : styles.creditUp)}>
                      {entry.amount > 0 ? "+" : "−"}
                      {money(Math.abs(entry.amount))}
                    </td>
                    <td className={styles.num}>{money(entry.balance_after)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className={styles.section}>
        <h2 className={styles.sectionTitle}>Payments</h2>
        {data.payments.length === 0 ? (
          <p className={styles.formNote}>No payments yet.</p>
        ) : (
          <div className={styles.tableWrap}>
            <table className={cx(styles.table, styles.wideTable)}>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Description</th>
                  <th>Status</th>
                  <th className={styles.num}>Total</th>
                </tr>
              </thead>
              <tbody>
                {data.payments.map((payment) => (
                  <tr key={payment.id}>
                    <td>{shortDate(payment.created_at)}</td>
                    <td className={styles.wrapCell}>{payment.description}</td>
                    <td>
                      <PaymentStatus status={payment.status} />
                    </td>
                    <td className={styles.num}>{cents(payment.amount_cents + payment.tax_cents, payment.currency)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}
