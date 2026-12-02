import { ArrowRight, Calculator as CalculatorIcon, LayoutDashboard, Users } from "lucide-react";
import Button from "../components/Button.jsx";
import Card from "../components/Card.jsx";
import Chips from "../components/Chips.jsx";
import EyebrowLabel from "../components/EyebrowLabel.jsx";
import Hero from "../components/Hero.jsx";
import LeadForm from "../components/LeadForm.jsx";
import Photo from "../components/Photo.jsx";
import SectionHeader from "../components/SectionHeader.jsx";
import cx from "../lib/cx.js";
import { SUPPLIER_CATEGORIES } from "../lib/options.js";
import styles from "./Suppliers.module.css";

const PLACEMENTS = [
  {
    icon: LayoutDashboard,
    tag: "Budget planner",
    title: "Featured supplier",
    body: "When a homeowner prices a kitchen, they see cabinet and countertop partners. Pricing a deck shows lumber and composite partners.",
  },
  {
    icon: Users,
    tag: "Contractor network",
    title: "Preferred supplier",
    body: "A listing and trade offer for the verified contractors and sub-trades on HomeLink, the people buying materials every week.",
  },
  {
    icon: CalculatorIcon,
    tag: "Monthly payment estimate",
    title: "Financing partner",
    body: "Home improvement lenders appear next to the payment estimate, when a homeowner is working out how to cover the gap.",
  },
];

const MOCK_PRODUCTS = [
  { slot: "product-cabinets", name: "Your kitchen showroom", offer: "Free in-home design visit for HomeLink homeowners" },
  { slot: "product-countertops", name: "Your tile shop", offer: "Backsplash and floor tile, measured and installed" },
  { slot: "product-appliances", name: "Your appliance & lighting store", offer: "Package pricing when you buy the set" },
];

const RULES = [
  { title: "Always labelled", body: "Every paid placement is marked as sponsored." },
  {
    title: "Never touches matching",
    body: "Paying for a placement never changes which contractors a homeowner is matched with, or how they rank.",
  },
  { title: "Only where it fits", body: "You appear for the project types you actually serve." },
  { title: "Limited spots", body: "A small number of partners per category, so each one gets noticed." },
];

const inquiryFields = [
  { name: "company", label: "Company", required: true, autoComplete: "organization" },
  { name: "name", label: "Your name", required: true, autoComplete: "name" },
  { name: "email", label: "Email", type: "email", required: true, autoComplete: "email" },
  { name: "phone", label: "Phone", type: "tel", autoComplete: "tel", optional: true },
  { name: "sells", label: "What you sell", type: "select", options: SUPPLIER_CATEGORIES, required: true },
  { name: "locations", label: "Locations", placeholder: "e.g. Barrie showroom, delivers across Simcoe County" },
  {
    name: "interested_in",
    label: "Interested in",
    type: "checkboxes",
    options: ["Budget planner placement", "Contractor network listing", "Financing partner spot", "Founding partner package"],
    span: 2,
  },
  { name: "notes", label: "Anything else?", type: "textarea", optional: true, rows: 3, span: 2 },
];

export default function Suppliers() {
  return (
    <>
      <Hero
        photo="suppliers-hero"
        photoAlt="Stacked lumber at a building supply yard"
        eyebrow="For suppliers & lenders"
        title={
          <>
            Reach homeowners <span className="accent">while they're setting the budget.</span>
          </>
        }
        lead="HomeLink homeowners plan their project with our budget planner before they hire anyone. Put your showroom, products or financing in front of them at that moment, and in front of the verified contractors and sub-trades who buy materials every week."
        actions={
          <Button to="/suppliers#partner" arrow size="lg">
            Partner with HomeLink
          </Button>
        }
      />

      <section className="section section--paper">
        <div className="container">
          <SectionHeader
            eyebrow="Where you'll appear"
            title="Placements tied to real projects."
            lead="You show up where a buying decision is being made, matched to the type of project."
          />
          <div className={styles.placements}>
            {PLACEMENTS.map(({ icon: Icon, tag, title, body }) => (
              <Card key={title} className={styles.placement}>
                <span className={styles.placementIcon} aria-hidden="true">
                  <Icon size={20} strokeWidth={1.8} />
                </span>
                <p className={styles.placementTag}>{tag}</p>
                <h3 className={styles.placementTitle}>{title}</h3>
                <p className={styles.placementBody}>{body}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      <section className="section section--white">
        <div className={cx("container", styles.next)}>
          <div>
            <EyebrowLabel>What homeowners see</EyebrowLabel>
            <h2 className="h-section">Right next to their estimate.</h2>
            <p className={cx("lead", styles.nextLead)}>
              Your offer sits beside the homeowner's own numbers, for the exact project they're pricing. It's always marked
              as sponsored, so it reads as a helpful suggestion, not a trick.
            </p>
            <Button to="/budget?type=kitchen" variant="outline-dark" arrow className={styles.nextCta}>
              Try the budget planner
            </Button>
          </div>
          <div className={styles.mock} aria-label="Example of a sponsored placement in the budget planner">
            <p className={styles.mockEyebrow}>Estimated total · Kitchen</p>
            <p className={styles.mockRange}>
              $34,000<span className="accent">–</span>$66,000
            </p>
            <div className={styles.mockBar}>
              <p className={styles.mockLabel}>Suppliers for your kitchen</p>
              <span className="pill pill--dark">Sponsored</span>
            </div>
            <ul className={styles.mockList}>
              {MOCK_PRODUCTS.map((product) => (
                <li key={product.name} className={styles.mockItem}>
                  <Photo slot={product.slot} alt="" className={styles.mockThumb} />
                  <div>
                    <p className={styles.mockName}>{product.name}</p>
                    <p className={styles.mockOffer}>{product.offer}</p>
                    <span className={styles.mockLink}>
                      View offer <ArrowRight size={12} aria-hidden="true" />
                    </span>
                  </div>
                </li>
              ))}
            </ul>
            <p className={styles.mockFoot}>Example placement</p>
          </div>
        </div>
      </section>

      <section className="section section--dark">
        <div className="container">
          <SectionHeader
            eyebrow="Our rules"
            title="Advertising that doesn't cost us trust."
            lead="HomeLink only works if homeowners trust it. These rules protect that, and they protect the value of your placement."
          />
          <div className={styles.rules}>
            {RULES.map((rule) => (
              <div key={rule.title} className={styles.rule}>
                <h3 className={styles.ruleTitle}>{rule.title}</h3>
                <p className={styles.ruleBody}>{rule.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="section section--paper section--tight">
        <div className="container">
          <SectionHeader eyebrow="Categories" title="Who we're partnering with first." className={styles.partnersHeader} />
          <Chips items={SUPPLIER_CATEGORIES} size="lg" />
        </div>
      </section>

      <section className="section section--white" id="partner">
        <div className={cx("container", styles.partner)}>
          <div className={styles.partnerCopy}>
            <EyebrowLabel>Founding partners</EyebrowLabel>
            <h2 className="h-section">Talk to us about a placement.</h2>
            <p className="lead">
              We're signing a small group of founding supplier partners in Barrie and Simcoe County before launch. Tell us
              about your business and we'll get back to you.
            </p>
          </div>
          <LeadForm
            kind="supplier_inquiry"
            source="suppliers"
            fields={inquiryFields}
            submitLabel="Send inquiry"
            consentLabel="Yes, HomeLink can email me about supplier partnerships. I can unsubscribe at any time."
            successTitle="Inquiry sent."
          />
        </div>
      </section>
    </>
  );
}
