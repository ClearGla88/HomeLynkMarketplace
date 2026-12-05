import { ArrowRight, BadgeCheck, Building2, ShieldCheck, Star } from "lucide-react";
import { useState } from "react";
import { flushSync } from "react-dom";
import { Link, useSearchParams } from "react-router-dom";
import Button from "../components/Button.jsx";
import Card from "../components/Card.jsx";
import CheckList from "../components/CheckList.jsx";
import Chips from "../components/Chips.jsx";
import EyebrowLabel from "../components/EyebrowLabel.jsx";
import Hero from "../components/Hero.jsx";
import LeadForm from "../components/LeadForm.jsx";
import Photo from "../components/Photo.jsx";
import SectionHeader from "../components/SectionHeader.jsx";
import StepList from "../components/StepList.jsx";
import cx from "../lib/cx.js";
import { CONTRACTOR_TRADES, PROJECT_TYPES, TIMELINES, TOWNS } from "../lib/options.js";
import styles from "./Home.module.css";

const SAMPLE_CONTRACTORS = [
  { id: "cr", initials: "CR", name: "Competitive Renovations", meta: "14 yrs · 32 case studies", tags: ["Verified", "Insured"] },
  { id: "nb", initials: "NS", name: "North Shore Basements", meta: "8 yrs · basements and bathrooms", tags: ["Verified", "Insured"] },
  { id: "ac", initials: "AC", name: "Allandale Carpentry", meta: "6 yrs · 11 case studies", tags: ["Verified", "Insured"] },
];

function SampleMatchCard() {
  const [chosen, setChosen] = useState(["cr", "nb"]);
  const toggle = (id) => {
    const update = () => setChosen((current) => {
      if (current.includes(id)) return current.filter((c) => c !== id);
      return current.length >= 3 ? current : [...current, id];
    });
    // The selection stays usable without animation or browser API support.
    if (document.startViewTransition && matchMedia("(prefers-reduced-motion: no-preference)").matches) {
      document.startViewTransition(() => flushSync(update));
    } else update();
  };

  return (
    <div data-motion-glass="" className={styles.match} aria-label="Example of a matched project">
      <div className={styles.matchHead}>
        <div>
          <p className={styles.matchEyebrow}>Sample project</p>
          <p className={styles.matchTitle}>Basement finishing · Barrie</p>
        </div>
        <div className={styles.matchCount}>
          <span className={styles.dots} aria-hidden="true">
            {[0, 1, 2].map((i) => (
              <span key={i} className={cx(styles.dot, i < chosen.length && styles.dotOn)} />
            ))}
          </span>
          {chosen.length} of 3
        </div>
      </div>
      <ul className={styles.matchList}>
        {SAMPLE_CONTRACTORS.map((c) => {
          const isChosen = chosen.includes(c.id);
          return (
            <li key={c.id} className={cx(styles.matchRow, isChosen && styles.matchRowOn)}>
              <span className={styles.avatar} aria-hidden="true">
                {c.initials}
              </span>
              <div className={styles.matchInfo}>
                <p className={styles.matchName}>{c.name}</p>
                <p className={styles.matchMeta}>{c.meta}</p>
                <div className={styles.tags}>
                  {c.tags.map((tag) => (
                    <span key={tag} className={styles.tag}>
                      {tag}
                    </span>
                  ))}
                </div>
              </div>
              <button
                type="button"
                className={cx(styles.choose, isChosen && styles.chosen)}
                aria-pressed={isChosen}
                onClick={() => toggle(c.id)}
              >
                {isChosen ? "Chosen" : "Choose"}
              </button>
            </li>
          );
        })}
      </ul>
      <div className={styles.matchFoot}>
        <span>5 contractors interested</span>
        <span>Example project</span>
      </div>
    </div>
  );
}

const STATS = [
  ["100%", "of contractors checked for business registration and insurance"],
  ["$0", "for homeowners to post a project"],
  ["3", "matched contractors at most, so no flood of calls"],
  ["Local", "contractors who work in Barrie and Simcoe County"],
];

const STEPS = [
  {
    title: "Tell us about your project",
    body: "Describe the job, your budget range and timing, and add a few photos. We ask the follow-up questions a contractor would ask, so the right people understand the job.",
  },
  {
    title: "We match you with verified contractors",
    body: "We connect your project with qualified contractors who do that type of work in your area. You see their credentials, reviews, a short video and write-ups of past projects.",
  },
  {
    title: "Choose who you talk to",
    body: "Pick up to three. Only they get your name, number and address. Posting is always free.",
  },
];

const CATEGORIES = [
  { slot: "category-kitchens", title: "Kitchens", sub: "Full remodels, layouts, cabinetry", type: "kitchen" },
  { slot: "category-bathrooms", title: "Bathrooms", sub: "Ensuites, tile, tubs & showers", type: "bathroom" },
  { slot: "category-basements", title: "Basements", sub: "Rec rooms, suites, offices", type: "basement" },
  { slot: "category-decks", title: "Decks & outdoor", sub: "Decks, railings, outdoor living", type: "deck" },
];

const CONTRACTOR_POINTS = [
  {
    title: "Free to show interest",
    body: "See the scope, area, budget range and timeline first. Raising your hand costs nothing.",
  },
  {
    title: "Never more than three",
    body: "Every lead goes to three companies at most, and only because the homeowner chose them.",
  },
  {
    title: "No long-term contract",
    body: "No annual membership and no cancellation penalty to get started.",
  },
  {
    title: "Win on your work",
    body: "Your profile shows video and full project case studies, so craftsmanship beats speed-dialing.",
  },
];

const BADGES = [
  {
    icon: Building2,
    title: "Verified Business",
    body: "Registration confirmed against the Ontario Business Registry.",
  },
  {
    icon: ShieldCheck,
    title: "Verified Insurance",
    body: "A current liability certificate on file, with the expiry date tracked.",
  },
  {
    icon: BadgeCheck,
    title: "Verified Licence",
    body: "Trade licences checked where the work needs one, like ESA for electrical and TSSA for gas.",
  },
  {
    icon: Star,
    title: "Customer Reviewed",
    body: "Reviews only from homeowners who actually hired that contractor through HomeLynk.",
  },
];

const homeownerFields = [
  { name: "name", label: "Name", required: true, autoComplete: "name" },
  { name: "email", label: "Email", type: "email", required: true, autoComplete: "email" },
  { name: "town", label: "Town", type: "select", options: TOWNS, required: true },
  { name: "phone", label: "Phone", type: "tel", optional: true, autoComplete: "tel" },
  { name: "project_type", label: "Project type", type: "select", options: PROJECT_TYPES, required: true },
  { name: "start", label: "When are you hoping to start?", type: "select", options: TIMELINES },
  {
    name: "looking_for",
    label: "What are you looking for?",
    type: "textarea",
    optional: true,
    span: 2,
    rows: 3,
    placeholder: "e.g. Finish the basement with a bathroom and an office",
  },
];

const contractorFields = [
  { name: "name", label: "Name", required: true, autoComplete: "name" },
  { name: "email", label: "Email", type: "email", required: true, autoComplete: "email" },
  { name: "company", label: "Company", required: true, autoComplete: "organization" },
  { name: "phone", label: "Phone", type: "tel", required: true, autoComplete: "tel" },
  { name: "trade", label: "Your trade", type: "select", options: CONTRACTOR_TRADES, required: true },
  { name: "town", label: "Based in", type: "select", options: TOWNS, required: true },
  {
    name: "looking_for",
    label: "What kind of work do you want more of?",
    type: "textarea",
    optional: true,
    span: 2,
    rows: 3,
    placeholder: "e.g. Basement finishing and bathrooms in Barrie and Innisfil",
  },
];

export default function Home() {
  const [params] = useSearchParams();
  const audience = params.get("audience") === "contractor" ? "contractor" : "homeowner";

  return (
    <>
      <Hero
        photo="home-hero"
        photoAlt="Modern house exterior at dusk"
        eyebrow="Barrie & Simcoe County"
        title={
          <>
            {/* Line breaks from Aric's design, on wide screens only (global.css .br-wide). */}
            We connect <br className="br-wide" />
            you with <br className="br-wide" />
            the right <br className="br-wide" />
            contractor.{" "}
            <span className="accent">
              Verified before <br className="br-wide" />
              you ever meet.
            </span>
          </>
        }
        lead={
          <>
            Tell us about your renovation. We match you with licensed, insured local contractors who do exactly that kind
            of work. You see their past projects and reviews, then pick <strong>up to three</strong> to talk to.
          </>
        }
        actions={
          <>
            <Button to="/#get-matched" arrow size="lg">
              Get matched with a contractor
            </Button>
            <Button to="/?audience=contractor#get-matched" variant="outline-light" size="lg">
              Apply as a founding contractor
            </Button>
          </>
        }
        note="Opening first in Barrie, Innisfil, Springwater, Oro-Medonte and Essa."
        aside={<SampleMatchCard />}
      >
        <div className={styles.stats}>
          <dl className={cx("container", styles.statsGrid)}>
            {STATS.map(([figure, label]) => (
              <div key={figure} className={styles.stat}>
                <dt className={styles.statFigure}>{figure}</dt>
                <dd className={styles.statLabel}>{label}</dd>
              </div>
            ))}
          </dl>
        </div>
      </Hero>

      <section className="section section--paper" id="how-it-works">
        <div className={cx("container", styles.matched)}>
          <div className={styles.feature} data-motion-pin="">
            <span className={styles.featureFrame} aria-hidden="true" />
            <Photo slot="kitchen-feature" alt="Bright white kitchen with a marble island" className={styles.featurePhoto} />
            <span className={styles.featureTag}>Kitchen renovation</span>
          </div>
          <div className={styles.matchedCopy} data-native-reveal="">
            <EyebrowLabel>For homeowners</EyebrowLabel>
            <h2 className="h-section">Matched with contractors you can trust.</h2>
            <p className={cx("lead", styles.matchedLead)}>
              Every contractor on HomeLynk is checked before they can bid on your project: business registration,
              liability insurance, licences where the trade needs them, and real past work.
            </p>
            <StepList steps={STEPS} className={styles.steps} />
            <div className={styles.ctaRow}>
              <Button to="/#get-matched" arrow>
                Get matched with a contractor
              </Button>
            </div>
            <p className={styles.small}>
              Free for homeowners. Not sure what it costs?{" "}
              <Link to="/budget" className="link-accent">
                Try the budget planner
              </Link>
            </p>
            <Link to="/project-managers" className={styles.note}>
              <div>
                <p className={styles.noteTitle}>Want a second pair of eyes?</p>
                <p className={styles.noteBody}>
                  A HomeLynk project manager can vet contractors in depth, compare quotes and oversee the work for you.
                </p>
              </div>
              <ArrowRight size={18} className={styles.noteArrow} aria-hidden="true" />
            </Link>
          </div>
        </div>
      </section>

      <section className="section section--white">
        <div className="container">
          <SectionHeader
            eyebrow="What we're matching first"
            title="Big projects deserve the right hands."
            lead="We're starting with the renovations where choosing well matters most."
          />
          <div className={styles.categories} data-motion-stagger="">
            {CATEGORIES.map((category) => (
              <Link key={category.slot} to={`/budget?type=${category.type}`} className={styles.category}>
                <Photo slot={category.slot} alt="" className={styles.categoryPhoto} />
                <span className={styles.categoryShade} aria-hidden="true" />
                <span className={styles.categoryText}>
                  <span className={styles.categoryTitle}>{category.title}</span>
                  <span className={styles.categorySub}>{category.sub}</span>
                </span>
              </Link>
            ))}
          </div>
          <Chips className={styles.next} label="Next:" items={["Roofing", "Windows & doors", "Furnace & A/C", "Additions"]} size="sm" />
        </div>
      </section>

      <section className="section section--dark" id="contractors">
        <div className={cx("container", styles.pro)}>
          <div className={styles.proCopy}>
            <EyebrowLabel>For contractors</EyebrowLabel>
            <h2 className="h-section">Pay only when a homeowner picks you.</h2>
            <p className={cx("lead", styles.proLead)}>
              No shared leads chased by eight companies. No paying for people who never pick up.
            </p>
            <CheckList items={CONTRACTOR_POINTS} divided className={styles.proList} />
            <Button to="/?audience=contractor#get-matched" arrow className={styles.proCta}>
              Apply as a founding contractor
            </Button>
          </div>
          <div className={styles.proAside} data-native-reveal="">
            <Photo slot="contractor-hands" alt="A contractor's hands planing a board" className={styles.proPhoto} />
            <blockquote className={styles.quote}>
              <p className={styles.quoteText}>
                Built by a working Barrie contractor who got tired of paying for the same lead five other companies were
                chasing.
              </p>
              <p className={styles.quoteLink}>
                Need reliable sub-trades for your own jobs?{" "}
                <Link to="/sub-trade-bids" className="link-accent">
                  See the HomeLynk sub-trade network.
                </Link>
              </p>
              <p className={styles.quoteNote}>
                Founding contractors get hands-on help with their profile, including a short intro video and write-ups of
                their best projects.
              </p>
            </blockquote>
          </div>
        </div>
      </section>

      <section className="section section--paper" id="verified">
        <div className="container">
          <SectionHeader
            eyebrow="Verification"
            title="“Verified” should say what was checked."
            lead="Each badge stands for one specific check, and it comes off if the document lapses."
          />
          <div className={styles.badges} data-motion-stagger="">
            {BADGES.map(({ icon: Icon, title, body }) => (
              <Card key={title} className={styles.badge}>
                <span className={styles.badgeIcon} aria-hidden="true">
                  <Icon size={20} strokeWidth={1.8} />
                </span>
                <h3 className={styles.badgeTitle}>{title}</h3>
                <p className={styles.badgeBody}>{body}</p>
              </Card>
            ))}
          </div>
          <p className={styles.footnote}>WSIB clearance is shown too, where it applies.</p>
        </div>
      </section>

      <section className="section section--paper section--rule" id="get-matched">
        <div className={cx("container", styles.early)}>
          <div className={styles.earlyCopy}>
            <EyebrowLabel>Early access</EyebrowLabel>
            <h2 className="h-section">Be one of the first.</h2>
            <p className="lead">Homeowners get early access to post their project when HomeLynk opens in Barrie.</p>
            <p className="lead">
              Contractors apply to join a limited founding group. Founding contractors get help building their profile and
              have a say in how HomeLynk works.
            </p>
          </div>
          <LeadForm
            key={audience}
            kind="early_access"
            source="home"
            tabs={[
              { value: "homeowner", label: "I'm a homeowner" },
              { value: "contractor", label: "I'm a contractor" },
            ]}
            initialTab={audience}
            fields={(tab) => (tab === "contractor" ? contractorFields : homeownerFields)}
            submitLabel={(tab) => (tab === "contractor" ? "Apply as a founding contractor" : "Get matched")}
            consentLabel="Yes, HomeLynk can email me about the launch and early access. I can unsubscribe at any time."
            successTitle="You're on the list."
          />
        </div>
      </section>
    </>
  );
}
