import { useMemo, useState } from "react";
import Button from "../components/Button.jsx";
import Calculator from "../components/Calculator.jsx";
import Card from "../components/Card.jsx";
import EyebrowLabel from "../components/EyebrowLabel.jsx";
import FormField from "../components/FormField.jsx";
import Hero from "../components/Hero.jsx";
import LeadForm from "../components/LeadForm.jsx";
import SectionHeader from "../components/SectionHeader.jsx";
import cx from "../lib/cx.js";
import { money, number, parseAmount } from "../lib/format.js";
import { useLiveCalc } from "../lib/hooks.js";
import { PROJECT_TYPES, TOWNS } from "../lib/options.js";
import styles from "./Financing.module.css";

const TERMS = [1, 2, 3, 4, 5, 7, 10, 15, 20, 25].map((y) => ({ value: String(y), label: `${y} year${y === 1 ? "" : "s"}` }));

const OPTIONS = [
  {
    name: "Personal loan",
    summary: "An unsecured home improvement loan with a set amount, rate and term.",
    good: "Mid-sized projects and predictable payments.",
    watch: "Higher rates than borrowing against your home.",
  },
  {
    name: "Home equity line of credit",
    summary: "Borrow against the equity in your home and draw only what you need, when you need it.",
    good: "Larger or phased projects.",
    watch: "Rates are usually variable, and your home secures the debt.",
  },
  {
    name: "Mortgage refinance",
    summary: "Add the renovation cost to your mortgage, often when it's up for renewal.",
    good: "Big projects timed with a renewal.",
    watch: "Breaking a mortgage early can mean a prepayment penalty.",
  },
  {
    name: "Retailer or contractor financing",
    summary: "Payment plans offered with windows, furnaces, flooring and other big purchases.",
    good: "Single purchases, sometimes with promotional rates.",
    watch: "Rates that jump when a promotion ends. Read the terms.",
  },
];

const LENDERS = [
  { mark: "HL", category: "Home improvement loans", name: "Your lending partner", offer: "Pre-approval in minutes" },
  { mark: "CU", category: "Home equity & lines of credit", name: "Your credit union", offer: "Local advisors in Barrie" },
  { mark: "MB", category: "Refinancing", name: "Your mortgage broker", offer: "Compare lenders in one call" },
];

const AMOUNTS = ["Under $10,000", "$10,000–$25,000", "$25,000–$50,000", "$50,000–$100,000", "Over $100,000", "Not sure yet"];
const WHEN = ["Within a month", "1–3 months", "3–6 months", "Just researching"];

const connectFields = [
  { name: "name", label: "Name", required: true, autoComplete: "name" },
  { name: "email", label: "Email", type: "email", required: true, autoComplete: "email" },
  { name: "phone", label: "Phone", type: "tel", required: true, autoComplete: "tel" },
  { name: "town", label: "Town", type: "select", options: TOWNS, required: true },
  { name: "amount", label: "About how much?", type: "select", options: AMOUNTS, required: true },
  { name: "project", label: "Project", type: "select", options: PROJECT_TYPES },
  { name: "when", label: "When do you need it?", type: "select", options: WHEN, span: 2 },
];

export default function Financing() {
  const [amount, setAmount] = useState("40,000");
  const [rate, setRate] = useState("7");
  const [years, setYears] = useState("10");

  const amountNumber = parseAmount(amount);
  const rateNumber = Number(rate);
  const amountError = amountNumber === null || amountNumber <= 0 ? "Enter the amount you'd borrow." : null;
  const rateError = rate === "" || Number.isNaN(rateNumber) || rateNumber < 0 || rateNumber > 30 ? "Enter a rate from 0 to 30." : null;

  const body = useMemo(() => ({ amount: amountNumber || 1, rate: rateNumber || 0, years: Number(years) }), [amountNumber, rateNumber, years]);
  const calc = useLiveCalc("/api/financing/calc", body, { enabled: !amountError && !rateError });
  const result = calc.data;

  return (
    <>
      <Hero
        photo="financing-hero"
        photoAlt="A couple planning their renovation at the kitchen table"
        eyebrow="Renovation financing"
        title={
          <>
            Pay for your renovation <span className="accent">with a plan.</span>
          </>
        }
        lead="See what a monthly payment could look like, compare the common ways Ontario homeowners finance a renovation, and get connected with HomeLink's financing partners."
        actions={
          <>
            <Button to="/financing#connect" arrow size="lg">
              Get connected with a lender
            </Button>
            <Button to="/budget" variant="outline-light" size="lg">
              Estimate your project first
            </Button>
          </>
        }
      />

      <section className="section section--paper" id="calculator">
        <div className="container">
          <SectionHeader
            eyebrow="Payment calculator"
            title="What would it cost per month?"
            lead="Put in the amount you'd borrow and the rate a lender offers you."
          />
          <Calculator
            loading={calc.loading}
            inputs={
              <>
                <FormField
                  label="Amount to borrow"
                  prefix="$"
                  inputMode="numeric"
                  value={amount}
                  onChange={setAmount}
                  error={amountError}
                  span={2}
                />
                <FormField
                  label="Interest rate (%)"
                  type="number"
                  step="0.1"
                  min={0}
                  max={30}
                  inputMode="decimal"
                  value={rate}
                  onChange={setRate}
                  error={rateError}
                />
                <FormField label="Pay it off over" type="select" options={TERMS} value={years} onChange={setYears} placeholder={false} />
                <p className={styles.hint}>The 7% default is a starting point only. Use the rate from your lender.</p>
              </>
            }
            eyebrow="Estimated monthly payment"
            figure={result ? money(result.monthly) : "—"}
            unit="/month"
            rows={[
              { label: "Total you'll pay back", value: result ? money(result.total_cost) : "—" },
              { label: "Total interest", value: result ? money(result.total_interest) : "—" },
              { label: "Number of payments", value: result ? number(result.months) : "—" },
            ]}
            error={calc.error?.message}
            footnote="Fixed-rate estimate with equal monthly payments. Your lender's actual rate, fees, terms and approval decide the real number."
          />
        </div>
      </section>

      <section className="section section--white">
        <div className="container">
          <SectionHeader
            eyebrow="Your options"
            title="Four common ways to finance a renovation."
            lead="Each one suits a different situation. A lender or financial advisor can help you choose."
          />
          <div className={styles.compare}>
            {OPTIONS.map((option) => (
              <div key={option.name} className={styles.option}>
                <h3 className={styles.optionName}>
                  {option.name}
                </h3>
                <p className={styles.optionSummary}>
                  {option.summary}
                </p>
                <p className={styles.optionLine}>
                  <span className={styles.good}>Good for:</span> {option.good}
                </p>
                <p className={styles.optionLine}>
                  <span className={styles.watch}>Watch for:</span> {option.watch}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="section section--dark">
        <div className="container">
          <SectionHeader
            eyebrow="Our financing partners"
            title="Lenders who work with HomeLink."
            aside={<span className="pill pill--dark">Partner spots open</span>}
          />
          <div className={styles.lenders}>
            {LENDERS.map((lender) => (
              <Card key={lender.name} tone="dark" className={styles.lender}>
                <div className={styles.lenderHead}>
                  <span className={styles.lenderMark}>{lender.mark}</span>
                  <div>
                    <p className={styles.lenderCategory}>{lender.category}</p>
                    <p className={styles.lenderName}>{lender.name}</p>
                  </div>
                </div>
                <p className={styles.lenderOffer}>{lender.offer}</p>
                <p className={styles.lenderBody}>Example placement. A lender partner would appear here.</p>
                <span className={styles.example}>Example</span>
              </Card>
            ))}
          </div>
          <p className={styles.disclaimer}>
            HomeLink is not a lender and doesn't give financial advice. Partners pay to be listed here. Rates, terms and
            approval are set by each lender.
          </p>
        </div>
      </section>

      <section className="section section--paper" id="connect">
        <div className={cx("container", styles.connect)}>
          <div className={styles.connectCopy}>
            <EyebrowLabel>Get connected</EyebrowLabel>
            <h2 className="h-section">Talk to a financing partner.</h2>
            <p className="lead">
              Tell us roughly what you need. With your permission, we'll pass your contact details to a HomeLink financing
              partner who will get in touch.
            </p>
            <p className="lead">We don't ask for your income, credit score or banking details here.</p>
          </div>
          <LeadForm
            kind="financing"
            source="financing"
            fields={connectFields}
            submitLabel="Get connected"
            consentLabel="I agree that HomeLink may share my name, email, phone and town with a HomeLink financing partner so they can contact me."
            marketingLabel="Also email me HomeLink updates. I can unsubscribe at any time."
            successTitle="You're connected."
          />
        </div>
      </section>
    </>
  );
}
