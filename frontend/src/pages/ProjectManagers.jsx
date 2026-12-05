import { ArrowDown } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import Button from "../components/Button.jsx";
import Calculator from "../components/Calculator.jsx";
import Card from "../components/Card.jsx";
import CheckList from "../components/CheckList.jsx";
import EyebrowLabel from "../components/EyebrowLabel.jsx";
import FormField from "../components/FormField.jsx";
import Hero from "../components/Hero.jsx";
import LeadForm from "../components/LeadForm.jsx";
import SectionHeader from "../components/SectionHeader.jsx";
import cx from "../lib/cx.js";
import { money, parseAmount, percent } from "../lib/format.js";
import { useLiveCalc } from "../lib/hooks.js";
import { BUDGET_RANGES, PROJECT_TYPES, TOWNS } from "../lib/options.js";
import styles from "./ProjectManagers.module.css";

const INCLUDED = [
  {
    tag: "Scope & budget",
    title: "Site visit and written scope",
    body: "We walk the house with you, write down exactly what's being done and set a realistic budget before anyone quotes.",
  },
  {
    tag: "Vetting",
    title: "Contractor checks that go deeper",
    body: "Reference calls, visits to past jobs where possible, and licence, insurance and WSIB status confirmed directly.",
  },
  {
    tag: "Quotes",
    title: "Apples-to-apples comparison",
    body: "Every quote is priced against the same scope. We flag missing items and prices that look too low to be real.",
  },
  {
    tag: "Contract",
    title: "A checklist before you sign",
    body: "Payment schedule, timeline, permits, warranty and change orders in writing. For legal advice, we'll recommend you see a lawyer.",
  },
  {
    tag: "Oversight",
    title: "Site visits and progress reports",
    body: "Regular visits with photos and notes, so you know where the job stands even when you can't be there.",
  },
  {
    tag: "Payments",
    title: "Pay for finished work",
    body: "We check each stage before a payment goes out, including the 10% holdback under Ontario's Construction Act, and walk the final deficiency list with you.",
  },
];

const AUDIENCES = [
  { title: "Big projects", body: "Additions, full basements and whole-home renovations where mistakes are expensive." },
  { title: "First-time renovators", body: "You don't know what a good quote looks like yet. We do." },
  { title: "Cottage and rental owners", body: "You can't be on site, so someone you trust is." },
  { title: "Busy households", body: "You'd rather not spend your evenings chasing trades and schedules." },
];

const consultFields = [
  { name: "name", label: "Name", required: true, autoComplete: "name" },
  { name: "email", label: "Email", type: "email", required: true, autoComplete: "email" },
  { name: "phone", label: "Phone", type: "tel", required: true, autoComplete: "tel" },
  { name: "town", label: "Town", type: "select", options: TOWNS, required: true },
  { name: "project_type", label: "Project type", type: "select", options: PROJECT_TYPES, required: true },
  { name: "budget", label: "Rough budget", type: "select", options: BUDGET_RANGES.map((b) => ({ value: b.label, label: b.label })) },
  {
    name: "help_with",
    label: "What would you like help with?",
    type: "checkboxes",
    options: ["Scope & budget", "Contractor vetting", "Quote comparison", "Site oversight", "All of it"],
    span: 2,
  },
  {
    name: "notes",
    label: "Tell us more",
    type: "textarea",
    optional: true,
    span: 2,
    rows: 3,
    placeholder: "What are you planning, and when would you like to start?",
  },
];

export default function ProjectManagers() {
  const [cost, setCost] = useState("60,000");
  const costNumber = parseAmount(cost);
  const costError = costNumber === null ? "Enter your construction cost." : null;
  const body = useMemo(() => ({ cost: costNumber || 0 }), [costNumber]);
  const fee = useLiveCalc("/api/pm/fee", body, { enabled: !costError });
  const data = fee.data;

  return (
    <>
      <Hero
        photo="pm-hero"
        photoAlt="A project manager reviewing plans with a contractor on site"
        eyebrow="HomeLynk project management"
        title={
          <>
            Want extra peace of mind? <span className="accent">Put a pro on your side.</span>
          </>
        }
        lead="A HomeLynk project manager works for you, not the contractor. We help scope the job, vet contractors in depth, compare quotes line by line and watch over the work until it's done."
        actions={
          <>
            <Button to="/project-managers#consult" arrow size="lg">
              Request a consultation
            </Button>
            <Button to="/project-managers#pricing" variant="outline-light" size="lg">
              See pricing
            </Button>
          </>
        }
      />

      <section className="section section--paper">
        <div className="container">
          <SectionHeader eyebrow="Two ways to use HomeLynk" title="Do it yourself, or have us manage it." />
          <div className={styles.ways}>
            <Card className={styles.way}>
              <p className={styles.wayTag}>Standard · Free for homeowners</p>
              <h3 className={styles.wayTitle}>Matched with verified contractors</h3>
              <CheckList
                compact
                items={[
                  "We match you with business- and insurance-verified local contractors",
                  "You review their profiles and pick up to three",
                  "You get quotes, choose a contractor and manage the job",
                ]}
              />
              <Link to="/#get-matched" className={styles.wayLink}>
                Get matched for free
              </Link>
            </Card>
            <Card tone="dark" className={cx(styles.way, styles.wayManaged)}>
              <p className={styles.wayTag}>Managed · Paid service</p>
              <h3 className={styles.wayTitle}>A HomeLynk project manager handles it with you</h3>
              <CheckList
                compact
                items={[
                  "Everything in Standard, plus in-depth vetting",
                  "A written scope so every quote prices the same job",
                  "Line-by-line quote comparison and a recommendation",
                  "Site visits, progress reports and sign-off before payments",
                ]}
              />
              <p className={styles.wayPrice}>
                15% of the first $20,000 of your project, 10% on the rest.{" "}
                <Link to="/project-managers#pricing" className={styles.wayPriceLink}>
                  See pricing <ArrowDown size={14} aria-hidden="true" />
                </Link>
              </p>
            </Card>
          </div>
        </div>
      </section>

      <section className="section section--dark" id="pricing">
        <div className={cx("container", styles.pricing)}>
          <div>
            <SectionHeader
              eyebrow="Pricing"
              title="A simple percentage of your project."
              lead="One fee covers every pre-construction service and oversight through to the final walkthrough."
              className={styles.pricingHeader}
            />
            <dl className={styles.rates}>
              <div className={styles.rate}>
                <dt className={styles.rateFigure}>15%</dt>
                <dd className={styles.rateLabel}>of the first $20,000 of construction cost</dd>
              </div>
              <div className={styles.rate}>
                <dt className={styles.rateFigure}>10%</dt>
                <dd className={styles.rateLabel}>of everything above $20,000</dd>
              </div>
            </dl>
            <p className={styles.rateNote}>
              For projects from $5,000. The fee is based on the construction cost you approve before work starts, and it's
              charged in two brackets, so there's no jump at $20,000.
            </p>
            <div className={styles.included}>
              <p className={styles.includedTitle}>Included in the fee</p>
              <p className={styles.includedBody}>
                Site visit, written scope and budget, organizing design and permit drawings, permit application, in-depth
                contractor vetting, quote comparison, contract checklist, site visits and progress reports, payment sign-off
                and the final walkthrough.
              </p>
              <p className={styles.includedTitle}>Billed separately, at cost</p>
              <p className={styles.includedBody}>
                Permit drawings by a designer or architect, structural engineering when needed, and City or township permit
                fees. We arrange them and pass the cost through with no markup.
              </p>
            </div>
          </div>

          <Calculator
            variant="card"
            className={styles.calc}
            loading={fee.loading}
            inputs={
              <FormField
                label="Your construction cost"
                prefix="$"
                inputMode="numeric"
                value={cost}
                onChange={setCost}
                error={costError}
              />
            }
            rows={data && !data.eligible ? [] : [
              { label: "15% of the first $20,000", value: data ? money(data.first_bracket_fee) : "—" },
              {
                label: data ? `10% of the remaining ${money(data.rest_amount)}` : "10% of the remaining amount",
                value: data ? money(data.rest_fee) : "—",
              },
            ]}
            eyebrow="Project management fee"
            figure={data?.eligible ? money(data.fee) : "—"}
            caption={
              data
                ? data.eligible
                  ? `About ${percent(data.effective_rate)} of your construction cost`
                  : `Project management starts at ${money(data.minimum_project)} of construction.`
                : " "
            }
            error={fee.error?.message}
            action={
              <Button to="/project-managers#consult" arrow block>
                Request a consultation
              </Button>
            }
            footnote="Plus HST. Drawings, engineering and permit fees are extra, at cost."
          />
        </div>
      </section>

      <section className="section section--white">
        <div className="container">
          <SectionHeader
            eyebrow="What's included"
            title="From first visit to final walkthrough."
            lead="Pick the full service or just the parts you need."
          />
          <div className={styles.grid}>
            {INCLUDED.map((item) => (
              <div key={item.tag} className={styles.cell}>
                <p className={styles.cellTag}>{item.tag}</p>
                <h3 className={styles.cellTitle}>{item.title}</h3>
                <p className={styles.cellBody}>{item.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="section section--dark section--tight">
        <div className="container">
          <SectionHeader eyebrow="Who it's for" title="Worth it when the stakes are high." />
          <div className={styles.audiences}>
            {AUDIENCES.map((audience) => (
              <div key={audience.title} className={styles.audience}>
                <h3 className={styles.audienceTitle}>{audience.title}</h3>
                <p className={styles.audienceBody}>{audience.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="section section--paper" id="consult">
        <div className={cx("container", styles.consult)}>
          <div className={styles.consultCopy}>
            <EyebrowLabel>Request a consultation</EyebrowLabel>
            <h2 className="h-section">Tell us about your project.</h2>
            <p className="lead">
              We'll call you to talk through the job and send a quote for project management. There's no obligation.
            </p>
            <p className={styles.small}>
              Not sure of your budget yet?{" "}
              <Link to="/budget" className="link-accent">
                Try the budget planner first.
              </Link>
            </p>
          </div>
          <LeadForm
            kind="pm_consultation"
            source="project-managers"
            fields={consultFields}
            submitLabel="Request a consultation"
            consentLabel="Yes, HomeLynk can contact me about project management. I can unsubscribe at any time."
            successTitle="Request received."
          />
        </div>
      </section>
    </>
  );
}
