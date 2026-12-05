import { ShieldCheck } from "lucide-react";
import Button from "../components/Button.jsx";
import Card from "../components/Card.jsx";
import CheckList from "../components/CheckList.jsx";
import Chips from "../components/Chips.jsx";
import EyebrowLabel from "../components/EyebrowLabel.jsx";
import Hero from "../components/Hero.jsx";
import LeadForm from "../components/LeadForm.jsx";
import Photo from "../components/Photo.jsx";
import PricingCard from "../components/PricingCard.jsx";
import SectionHeader from "../components/SectionHeader.jsx";
import StepList from "../components/StepList.jsx";
import cx from "../lib/cx.js";
import { money } from "../lib/format.js";
import { useApi } from "../lib/hooks.js";
import { TRADES } from "../lib/options.js";
import styles from "./SubTradeBids.module.css";

// Shown if the API is unreachable; the live values come from GET /api/bids/pricing (backend/pricing.py).
const FALLBACK_PRICING = {
  pay_per_bid: [
    { label: "Under $5,000", fee: 10 },
    { label: "$5,000–$25,000", fee: 25 },
    { label: "$25,000–$100,000", fee: 49 },
    { label: "Over $100,000", fee: 95 },
  ],
  pro: { monthly: 79, yearly: 790, free_up_to: 25_000, mid_fee: 25, top_fee: 48 },
};

const STEPS = [
  {
    title: "Contractor posts the package",
    body: "Trade, scope, drawings, site location, dates and the price range they expect to pay for that trade.",
  },
  {
    title: "We check the price range",
    body: "Ranges are screened against preliminary thresholds for the trade and, when provided, its size. A range that looks too low is held for review.",
  },
  {
    title: "Verified subs pay to bid",
    body: "Sub-trades see the scope and range, then bid with a per-bid fee based on the job's value, or through their Pro Bidder plan.",
  },
  {
    title: "Contractor awards the job",
    body: "Compare bids side by side with each sub's current verification badges.",
  },
];

const FAIR_PRICE = [
  {
    tag: "Before posting",
    title: "Ranges checked against planning thresholds",
    body: "Ranges are screened using preliminary trade and size thresholds that still need to be verified against current local pricing.",
  },
  {
    tag: "If it's off",
    title: "Sent back to the contractor",
    body: "A range that's well below market is held, and we work with the contractor to fix it before it goes live.",
  },
  {
    tag: "After posting",
    title: "Subs can flag a package",
    body: "If the scope doesn't match the range, subs can flag it. The package is held for review, and eligible bid fees come back as credits if the issue is confirmed.",
  },
  {
    tag: "Over time",
    title: "Contractors earn a track record",
    body: "Contractors whose ranges match what they actually award build a better standing on HomeLynk.",
  },
];

const TRADE_CARDS = [
  { slot: "trade-electrical", title: "Electrical", sub: "Licensed electrical contractors" },
  { slot: "trade-plumbing", title: "Plumbing", sub: "Licensed plumbers, rough-in to finish" },
  { slot: "trade-framing", title: "Framing & carpentry", sub: "Framing, trim and finish carpentry" },
];

const FOR_GCS = [
  { title: "WSIB clearance on file", body: "A badge is shown when a clearance has been reviewed and is current." },
  { title: "Insurance with expiry dates", body: "Liability certificate tracked. The badge comes off if coverage lapses." },
  {
    title: "Licences where the trade needs them",
    body: "Reviewed licences show a badge while current. Verify the licence required for the work before hiring.",
  },
  { title: "Only serious bids", body: "Subs pay to bid, so the bids you get come from people who want the job." },
];

const FOR_SUBS = [
  {
    title: "See the range before you pay",
    body: "Scope, location, dates and the checked price range are visible before you spend anything to bid.",
  },
  {
    title: "Your paperwork works for you",
    body: "Insurance, WSIB and licences show on your profile, so you stand out from crews who cut corners.",
  },
  { title: "Build a reputation that travels", body: "Your experience and current verification badges appear on your profile." },
  {
    title: "Fewer bidders, better odds",
    body: "Paid bidding keeps out the crowd who bid on everything and show up to nothing.",
  },
];

const FREQUENCY = ["A few times a month", "Weekly", "Several times a week", "Just checking it out"];
const PACKAGE_SIZES = ["Under $5,000", "$5,000–$25,000", "$25,000–$100,000", "Over $100,000"];

function earlyAccessFields(tab) {
  const posting = tab === "post";
  return [
    { name: "name", label: "Your name", required: true, autoComplete: "name" },
    { name: "company", label: "Company", required: true, autoComplete: "organization" },
    { name: "email", label: "Email", type: "email", required: true, autoComplete: "email" },
    { name: "phone", label: "Phone", type: "tel", required: true, autoComplete: "tel" },
    {
      name: "trades",
      label: posting ? "Trades you hire" : "Trades you do",
      type: "checkboxes",
      options: TRADES.map((t) => t.label),
      required: true,
      requiredMessage: "Pick at least one trade.",
      span: 2,
    },
    { name: "area", label: "Where you work", placeholder: "e.g. Barrie, Innisfil, Orillia" },
    {
      name: "frequency",
      label: posting ? "How often do you post work?" : "How often do you bid?",
      type: "select",
      options: FREQUENCY,
    },
    { name: "package_size", label: "Typical trade package size", type: "select", options: PACKAGE_SIZES, span: 2 },
  ];
}

export default function SubTradeBids() {
  const pricing = useApi("/api/bids/pricing");
  const table = pricing.data || FALLBACK_PRICING;
  const pro = table.pro;

  return (
    <>
      <Hero
        photo="trades-hero"
        photoAlt="Framing crew working on a new roof"
        eyebrow="For general contractors & sub-trades"
        title={
          <>
            Post a trade package. <span className="accent">Get serious bids from verified subs.</span>
          </>
        }
        lead="General contractors post the scope, dates and a realistic price range for free. Business- and insurance-verified sub-trades pay per bid or join Pro Bidder. Licence and WSIB badges are shown when reviewed and current."
        actions={
          <>
            <Button to="/app/contractor/post" arrow size="lg">
              Post trade packages
            </Button>
            <Button to="/app/contractor" variant="outline-light" size="lg">
              Bid on jobs
            </Button>
          </>
        }
      />

      <section className="section section--paper">
        <div className="container">
          <SectionHeader
            eyebrow="How sub-trade bidding works"
            title="Real jobs, real ranges, real bids."
            lead="No more texting five guys from an old list and hoping one shows up with insurance."
          />
          <StepList steps={STEPS} layout="columns" />
        </div>
      </section>

      <section className="section section--dark" id="pricing">
        <div className="container">
          <SectionHeader
            eyebrow="Pricing for sub-trades"
            title="Pay per bid, or go Pro."
            lead="Posting trade packages is free for general contractors. Sub-trades pay to bid, so every bid comes from someone who wants the job."
          />
          <div className={styles.plans}>
            <PricingCard
              eyebrow="Pay as you go"
              title="Pay per bid"
              description="The fee is based on the estimated contract value for your trade."
              footnote="No monthly commitment. Best if you bid a few times a month."
            >
              <table className={styles.table}>
                <thead>
                  <tr>
                    <th scope="col">Estimated contract value</th>
                    <th scope="col">Fee per bid</th>
                  </tr>
                </thead>
                <tbody>
                  {table.pay_per_bid.map((tier) => (
                    <tr key={tier.label}>
                      <td>{tier.label}</td>
                      <td>{money(tier.fee)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </PricingCard>
            <PricingCard
              featured
              eyebrow="Best value for active bidders"
              title="Pro Bidder"
              price={money(pro.monthly)}
              period="/month"
              priceNote={
                <>
                  Or <strong>{money(pro.yearly)}/year</strong> (two months free).
                </>
              }
              features={[
                {
                  title: `Unlimited bids up to ${money(pro.free_up_to)}`,
                  body: `Bid on every package up to ${money(pro.free_up_to)} at no extra cost.`,
                },
                {
                  title: "Half price on bigger jobs",
                  body: `${money(pro.mid_fee)} per bid for $25,000–$100,000, and ${money(pro.top_fee)} per bid over $100,000.`,
                },
                { title: "Cancel any time", body: "Monthly plans have no long-term contract." },
              ]}
              cta={
                <Button to="/sub-trade-bids#early-access" arrow>
                  Get early access
                </Button>
              }
            />
          </div>
          <p className={styles.protected}>
            <ShieldCheck size={18} aria-hidden="true" />
            <span>
              Protected by our fair-price check: if a package turns out to be low-balled, your bid fee comes back as a
              credit. Prices in Canadian dollars, plus HST.
            </span>
          </p>
        </div>
      </section>

      <section className="section section--paper">
        <div className="container">
          <SectionHeader
            eyebrow="Fair-price check"
            title="No low-ball packages."
            lead="A sub shouldn't pay to bid on a job that was never priced honestly. Here's how we keep ranges real."
          />
          <div className={styles.fair}>
            {FAIR_PRICE.map((item) => (
              <Card key={item.tag} className={styles.fairCard}>
                <p className={styles.fairTag}>{item.tag}</p>
                <h3 className={styles.fairTitle}>{item.title}</h3>
                <p className={styles.fairBody}>{item.body}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      <section className="section section--white">
        <div className="container">
          <SectionHeader eyebrow="Trades on the network" title="The trades you call every week." />
          <div className={styles.trades}>
            {TRADE_CARDS.map((trade) => (
              <div key={trade.slot} className={styles.trade}>
                <Photo slot={trade.slot} alt="" className={styles.tradePhoto} />
                <span className={styles.tradeShade} aria-hidden="true" />
                <span className={styles.tradeText}>
                  <span className={styles.tradeTitle}>{trade.title}</span>
                  <span className={styles.tradeSub}>{trade.sub}</span>
                </span>
              </div>
            ))}
          </div>
          <Chips
            className={styles.also}
            size="sm"
            label="Also:"
            items={["HVAC & gas", "Drywall & taping", "Tile", "Flooring", "Painting", "Roofing", "Concrete & foundations", "Excavation", "Insulation"]}
          />
        </div>
      </section>

      <section className="section section--dark">
        <div className="container">
          <SectionHeader eyebrow="Why it works" title="Built for both sides of the bid." />
          <div className={styles.sides}>
            <Card tone="dark" className={styles.side}>
              <p className={styles.sideTag}>For general contractors</p>
              <h3 className={styles.sideTitle}>Know who's on your site.</h3>
              <CheckList items={FOR_GCS} />
              <Button to="/app/contractor/post" arrow className={styles.sideCta}>
                Post trade packages
              </Button>
            </Card>
            <Card tone="dark" className={styles.side}>
              <p className={styles.sideTag}>For sub-trades</p>
              <h3 className={styles.sideTitle}>Bid on jobs worth bidding on.</h3>
              <CheckList items={FOR_SUBS} />
              <Button to="/app/contractor" arrow className={styles.sideCta}>
                Start bidding
              </Button>
            </Card>
          </div>
          <p className={styles.wsib}>
            In Ontario, hiring a sub-trade without a valid WSIB clearance can leave you responsible for their unpaid
            premiums. Check a sub-trade's current clearance before hiring; a WSIB badge appears when it has been reviewed
            and is current.
          </p>
        </div>
      </section>

      <section className="section section--paper" id="early-access">
        <div className={cx("container", styles.early)}>
          <div className={styles.earlyCopy}>
            <EyebrowLabel>Early access</EyebrowLabel>
            <h2 className="h-section">Get early access to bidding.</h2>
            <p className="lead">
              We're opening bidding in Barrie and Simcoe County first. Tell us what you post or what you bid on, and we'll
              be in touch before launch.
            </p>
          </div>
          <LeadForm
            kind="bidding_early_access"
            source="sub-trade-bids"
            tabs={[
              { value: "post", label: "I post trade packages" },
              { value: "bid", label: "I bid on jobs" },
            ]}
            fields={earlyAccessFields}
            submitLabel="Get early access to bidding"
            consentLabel="Yes, HomeLynk can email me about sub-trade bidding. I can unsubscribe at any time."
            successTitle="You're on the list."
          />
        </div>
      </section>
    </>
  );
}
