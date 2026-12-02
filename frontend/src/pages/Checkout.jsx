import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import Button from "../components/Button.jsx";
import Card from "../components/Card.jsx";
import EyebrowLabel from "../components/EyebrowLabel.jsx";
import { api } from "../lib/api.js";
import { useAuth } from "../lib/auth.jsx";
import cx from "../lib/cx.js";
import { cents } from "../lib/format.js";
import styles from "./Login.module.css";

const PLAN_PAGE = "/app/contractor/plan";

function usePayment(id) {
  const [state, setState] = useState({ payment: null, error: "" });
  useEffect(() => {
    if (!id) {
      setState({ payment: null, error: "This checkout link is missing its payment number." });
      return undefined;
    }
    let cancelled = false;
    let timer;
    let tries = 0;
    async function load() {
      try {
        const payment = await api(`/api/billing/payments/${id}`);
        if (cancelled) return;
        setState({ payment, error: "" });
        // Stripe confirms by webhook; keep asking for a short while if it hasn't landed yet.
        if (payment.status === "pending" && payment.provider === "stripe" && tries < 15) {
          tries += 1;
          timer = setTimeout(load, 2000);
        }
      } catch (err) {
        if (!cancelled) setState({ payment: null, error: err.message });
      }
    }
    load();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [id]);
  return [state, setState];
}

function Frame({ eyebrow, title, children }) {
  return (
    <section className={styles.page}>
      <div className={cx("container", styles.narrow)}>
        <EyebrowLabel>{eyebrow}</EyebrowLabel>
        <h1 className={cx("h-section", styles.narrowTitle)}>{title}</h1>
        {children}
      </div>
    </section>
  );
}

function Summary({ payment }) {
  return (
    <dl className={styles.summary}>
      <div>
        <dt>Item</dt>
        <dd>{payment.description}</dd>
      </div>
      <div>
        <dt>Total</dt>
        <dd>{cents(payment.amount_cents + payment.tax_cents, payment.currency)}</dd>
      </div>
    </dl>
  );
}

/** Stands in for Stripe Checkout when HOMELYNK_PAYMENTS=demo. Nothing is charged. */
export function DemoCheckout() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const id = params.get("payment");
  const [{ payment, error }, setState] = usePayment(id);
  const [busy, setBusy] = useState(null);

  async function act(action) {
    setBusy(action);
    try {
      await api(`/api/billing/demo/${id}/${action}`, { method: "POST" });
      navigate(action === "complete" ? `/billing/return?payment=${id}` : `${PLAN_PAGE}?checkout=cancelled`, { replace: true });
    } catch (err) {
      setState((s) => ({ ...s, error: err.message }));
      setBusy(null);
    }
  }

  return (
    <Frame eyebrow="Test checkout" title="Confirm your purchase">
      <Card accent="top" shadow className={styles.card}>
        {error && (
          <p className={styles.error} role="alert">
            {error}
          </p>
        )}
        {!payment && !error && <span className="spinner" aria-label="Loading" />}
        {payment && (
          <>
            <Summary payment={payment} />
            <p className={styles.doneBody}>
              Demo mode: this page stands in for the card form. No card is asked for and nothing is charged.
            </p>
            {payment.status === "pending" ? (
              <div className={styles.actions}>
                <Button loading={busy === "complete"} disabled={Boolean(busy)} onClick={() => act("complete")}>
                  Pay {cents(payment.amount_cents + payment.tax_cents, payment.currency)} (test)
                </Button>
                <Button variant="ghost" loading={busy === "cancel"} disabled={Boolean(busy)} onClick={() => act("cancel")}>
                  Cancel
                </Button>
              </div>
            ) : (
              <div className={styles.actions}>
                <Button to={PLAN_PAGE}>Back to Plan &amp; profile</Button>
              </div>
            )}
          </>
        )}
      </Card>
    </Frame>
  );
}

const RESULT = {
  paid: ["Payment received", "Thanks. It's on your account now and a receipt is on its way by email."],
  pending: ["Confirming your payment", "This usually takes a few seconds. You can leave this page; it finishes on its own."],
  failed: ["The payment didn't go through", "Nothing was added to your account. Try again with another card."],
  expired: ["Checkout cancelled", "Nothing was charged."],
  refunded: ["Payment refunded", "This payment was refunded."],
};

/** Where Stripe (or the demo checkout) sends the browser after paying. */
export function BillingReturn() {
  const { refresh } = useAuth();
  const [params] = useSearchParams();
  const [{ payment, error }] = usePayment(params.get("payment"));

  useEffect(() => {
    if (payment?.status === "paid") refresh().catch(() => {});
  }, [payment?.status, refresh]);

  const [title, body] = RESULT[payment?.status] || ["Checking your payment", ""];
  return (
    <Frame eyebrow="Billing" title={error ? "We couldn't find that payment" : title}>
      <Card accent="top" shadow className={styles.card}>
        {error ? (
          <p className={styles.error} role="alert">
            {error}
          </p>
        ) : !payment ? (
          <span className="spinner" aria-label="Loading" />
        ) : (
          <div role="status">
            <Summary payment={payment} />
            <p className={styles.doneBody}>{body}</p>
          </div>
        )}
        <div className={styles.actions}>
          <Button to={PLAN_PAGE}>Back to Plan &amp; profile</Button>
        </div>
      </Card>
    </Frame>
  );
}
