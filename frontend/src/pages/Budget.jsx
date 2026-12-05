import { AirVent, ArrowRight, Bath, CookingPot, DoorOpen, Fence, House, Info, Lock, Sofa, SquarePlus } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useLocation, useSearchParams } from "react-router-dom";
import Button from "../components/Button.jsx";
import Card from "../components/Card.jsx";
import EstimateCard from "../components/EstimateCard.jsx";
import EyebrowLabel from "../components/EyebrowLabel.jsx";
import FormField from "../components/FormField.jsx";
import Hero from "../components/Hero.jsx";
import SectionHeader from "../components/SectionHeader.jsx";
import Segmented from "../components/Segmented.jsx";
import { api, assetUrl } from "../lib/api.js";
import { useAuth } from "../lib/auth.jsx";
import cx from "../lib/cx.js";
import { money, parseAmount } from "../lib/format.js";
import { useApi, useLiveCalc } from "../lib/hooks.js";
import { SPONSOR_SLOTS } from "../lib/options.js";
import styles from "./Budget.module.css";

const ICONS = {
  kitchen: CookingPot,
  bathroom: Bath,
  basement: Sofa,
  roofing: House,
  deck: Fence,
  windows_doors: DoorOpen,
  furnace_ac: AirVent,
  addition: SquarePlus,
};

const TERMS = [1, 2, 3, 5, 7, 10, 15, 20, 25].map((y) => ({ value: String(y), label: `${y} year${y === 1 ? "" : "s"}` }));

const DEFAULT_CUSHION_PCT = 15;

const HIDDEN_COSTS = [
  {
    title: "Permits",
    body: "Finished basements with a bedroom or bathroom, structural changes, most plumbing work and many decks need a building permit. Ask the City or your township what your project needs.",
  },
  {
    title: "Drawings and engineering",
    body: "Additions, removed walls and raised decks often need drawings, and sometimes an engineer's stamp, before a permit is issued.",
  },
  {
    title: "Surprises behind the walls",
    body: "Old wiring, rot, mould or plumbing that won't pass inspection show up once walls and floors are opened. That's what the contingency is for.",
  },
  {
    title: "Living around the work",
    body: "A kitchen renovation can mean weeks of takeout and a temporary kitchen. Big jobs can mean moving out for a while.",
  },
  {
    title: "Things you'll buy yourself",
    body: "Appliances, light fixtures, faucets and window coverings are often not in a contractor's price. Ask what's included.",
  },
  {
    title: "Rebates",
    body: "Heat pumps, insulation and windows sometimes qualify for government or utility rebates. Check current programs before you sign anything.",
  },
];

function StepHeader({ number, title, sub }) {
  return (
    <div className={styles.stepHeader}>
      <span className={styles.stepNumber}>{number}</span>
      <div>
        <h2 className={styles.stepTitle}>{title}</h2>
        {sub && <p className={styles.stepSub}>{sub}</p>}
      </div>
    </div>
  );
}

function SupplierCard({ product, slot }) {
  if (product) {
    const openOffer = async () => {
      try {
        await api(`/api/products/${product.id}/click`, { method: "POST" });
      } catch {
        /* counting the click is best-effort */
      }
    };
    return (
      <Card className={styles.supplier}>
        <div className={styles.supplierHead}>
          {product.logo_url ? (
            <img src={assetUrl(product.logo_url)} alt="" loading="lazy" decoding="async" width="40" height="40" className={styles.supplierLogo} />
          ) : (
            <span className={styles.supplierMark}>{product.supplier.initials}</span>
          )}
          <div>
            <p className={styles.supplierCategory}>{product.category}</p>
            <p className={styles.supplierName}>{product.name}</p>
          </div>
        </div>
        {product.offer && <p className={styles.supplierOffer}>{product.offer}</p>}
        <p className={styles.supplierBody}>
          {product.supplier.company}
          {product.supplier.is_sample ? " (sample)" : ""}
        </p>
        {product.link_url ? (
          <a href={product.link_url} target="_blank" rel="noopener noreferrer sponsored" className={styles.supplierLink} onClick={openOffer}>
            View offer <ArrowRight size={14} aria-hidden="true" />
          </a>
        ) : (
          <span className={styles.supplierLinkMuted}>Offer details coming soon</span>
        )}
      </Card>
    );
  }
  const [category, offer] = slot;
  return (
    <Card className={styles.supplier}>
      <div className={styles.supplierHead}>
        <span className={cx(styles.supplierMark, styles.supplierMarkEmpty)}>{category.slice(0, 2).toUpperCase()}</span>
        <div>
          <p className={styles.supplierCategory}>{category}</p>
          <p className={styles.supplierName}>Your business here</p>
        </div>
      </div>
      <p className={styles.supplierOffer}>{offer}</p>
      <p className={styles.supplierBody}>Example placement. A partner for this category would appear here.</p>
      <a href="/suppliers#partner" className={styles.supplierLink}>
        Learn more <ArrowRight size={14} aria-hidden="true" />
      </a>
    </Card>
  );
}

function HiddenCosts() {
  return (
    <section className="section section--white">
      <div className="container">
        <SectionHeader eyebrow="Plan for these" title="Costs that aren't in the price per square foot." width="wide" />
        <div className={styles.costs}>
          {HIDDEN_COSTS.map((cost) => (
            <div key={cost.title} className={styles.cost}>
              <h3 className={styles.costTitle}>{cost.title}</h3>
              <p className={styles.costBody}>{cost.body}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

/** What logged-out visitors see instead of the planner (Aric's spec: the planner is for members). */
function PlannerGate({ loading }) {
  const location = useLocation();
  const from = `${location.pathname}${location.search}`;
  return (
    <>
      <section className={cx("section section--paper", styles.plannerSection)} aria-label="Budget planner">
        <div className="container">
          <Card accent="top" shadow className={styles.gate} aria-busy={loading || undefined}>
            {loading ? (
              <span className={cx("spinner", styles.gateSpinner)} aria-label="Loading" />
            ) : (
              <>
                <span className={styles.gateIcon} aria-hidden="true">
                  <Lock size={22} strokeWidth={2} />
                </span>
                <h2 className={styles.gateTitle}>Log in to use the budget planner</h2>
                <p className={styles.gateBody}>
                  The planner is free with a HomeLynk account. Get your price range, see whether your budget covers it,
                  and work out a monthly payment.
                </p>
                <div className={styles.gateActions}>
                  <Button to="/login" state={{ mode: "signup", from }} arrow>
                    Create a free account
                  </Button>
                  <Button to="/login" state={{ from }} variant="outline-dark">
                    Log in
                  </Button>
                </div>
              </>
            )}
          </Card>
        </div>
      </section>
      <HiddenCosts />
    </>
  );
}

export default function Budget() {
  const { user, status } = useAuth();
  return (
    <>
      <Hero
        photo="budget-hero"
        photoAlt="Bright, newly renovated living space"
        eyebrow="Budget planner · Barrie & Simcoe County"
        title={
          <>
            Know your number <span className="accent">before you call anyone.</span>
          </>
        }
        lead="Get a realistic price range for your renovation, see whether your budget covers it, and work out a monthly payment. It takes about two minutes and it's free with a HomeLynk account."
      />
      {user ? <Planner /> : <PlannerGate loading={status === "loading"} />}
    </>
  );
}

function Planner() {
  const [params] = useSearchParams();
  const options = useApi("/api/estimate/options");
  const types = options.data?.project_types || [];
  const defaults = options.data?.defaults;

  const [type, setType] = useState(params.get("type") || "basement");
  const [size, setSize] = useState("");
  const [finish, setFinish] = useState("mid");
  const [extras, setExtras] = useState([]);
  const [contingency, setContingency] = useState(DEFAULT_CUSHION_PCT);
  const [hst, setHst] = useState(true);
  const [budget, setBudget] = useState("40,000");
  const [rate, setRate] = useState("7");
  const [years, setYears] = useState("10");

  const current = types.find((t) => t.key === type);

  // The server's default cushion wins over the fallback above, so the two can't drift apart.
  useEffect(() => {
    if (defaults?.contingency_pct != null) setContingency(defaults.contingency_pct);
  }, [defaults?.contingency_pct]);

  // Fall back to basement if the URL names an unknown type, and set the default size per type.
  useEffect(() => {
    if (!types.length) return;
    if (!current) {
      setType(defaults?.project_type || "basement");
      return;
    }
    setSize(String(current.default_size));
    setExtras([]);
  }, [types.length, type]); // eslint-disable-line react-hooks/exhaustive-deps

  const sizeNumber = Number(size);
  const sizeError =
    current && size !== "" && (!Number.isInteger(sizeNumber) || sizeNumber < 1 || sizeNumber > current.max_size)
      ? `Enter a whole number from 1 to ${current.max_size.toLocaleString("en-CA")}.`
      : null;
  const rateNumber = Number(rate);
  const rateError = rate === "" || Number.isNaN(rateNumber) || rateNumber < 0 || rateNumber > 30 ? "Enter a rate from 0 to 30." : null;
  const budgetNumber = parseAmount(budget);

  const ready = Boolean(current) && size !== "" && !sizeError && !rateError;
  const body = useMemo(
    () => ({
      project_type: type,
      sqft: sizeNumber || 1,
      finish,
      region: "barrie",
      extras,
      contingency_pct: contingency,
      include_hst: hst,
      budget: budgetNumber,
      rate: rateNumber || 0,
      years: Number(years),
    }),
    [type, sizeNumber, finish, extras, contingency, hst, budgetNumber, rateNumber, years],
  );
  const estimate = useLiveCalc("/api/estimate", body, { enabled: ready });

  const products = useApi(current ? `/api/products?project_type=${type}&limit=3&track=true` : null);
  const sponsorSlots = SPONSOR_SLOTS[type] || SPONSOR_SLOTS.basement;
  const realProducts = (products.data || []).slice(0, 3);
  const placeholders = sponsorSlots.slice(realProducts.length, 3);

  const ctaParams = new URLSearchParams({ type, size: String(sizeNumber || "") });
  if (estimate.data) ctaParams.set("budget", `${estimate.data.low}-${estimate.data.high}`);
  const label = current?.label.toLowerCase() || "project";

  return (
    <>
      <section className={cx("section section--paper", styles.plannerSection)} aria-label="Budget planner">
        <div className={cx("container", styles.planner)}>
          <div className={styles.steps}>
            <Card className={styles.step}>
              <StepHeader number="01" title="What are you planning?" />
              {options.error && (
                <p className={styles.error} role="alert">
                  {options.error.message}
                </p>
              )}
              <div className={styles.tiles} role="radiogroup" aria-label="Project type">
                {(types.length ? types : Array.from({ length: 8 }, (_, i) => ({ key: `s${i}`, label: "" }))).map((t) => {
                  const Icon = ICONS[t.key];
                  const active = t.key === type;
                  return (
                    <button
                      key={t.key}
                      type="button"
                      role="radio"
                      aria-checked={active}
                      disabled={!types.length}
                      className={cx(styles.tile, active && styles.tileActive)}
                      onClick={() => setType(t.key)}
                    >
                      {Icon && <Icon size={20} strokeWidth={1.8} aria-hidden="true" />}
                      <span>{t.label}</span>
                    </button>
                  );
                })}
              </div>
            </Card>

            <Card className={styles.step}>
              <StepHeader number="02" title="Tell us about it" sub={current?.summary} />
              <div className={styles.fields}>
                <FormField
                  label={current?.size_label || "Size (sq ft)"}
                  type="number"
                  inputMode="numeric"
                  min={1}
                  max={current?.max_size}
                  value={size}
                  onChange={setSize}
                  error={sizeError}
                  className={styles.sizeField}
                />
                <div className={styles.finish}>
                  <p className={styles.fieldLabel} id="finish-label">
                    Finish level
                  </p>
                  <Segmented
                    label="Finish level"
                    options={(options.data?.finishes || []).map((f) => ({ value: f.key, label: f.label }))}
                    value={finish}
                    onChange={setFinish}
                  />
                  {current?.finish_notes?.[finish] && <p className={styles.helper}>{current.finish_notes[finish]}</p>}
                </div>
                {current?.extras?.length > 0 && (
                  <FormField
                    type="checkboxes"
                    label="Add-ons"
                    optional
                    columns={1}
                    options={current.extras.map((e) => ({ value: e.key, label: e.label }))}
                    value={extras}
                    onChange={setExtras}
                  />
                )}
              </div>
            </Card>

            <Card className={styles.step}>
              <StepHeader number="03" title="Your budget" sub="What you can put toward this project from savings or cash." />
              <div className={styles.budgetGrid}>
                <FormField label="Cash budget" prefix="$" inputMode="numeric" value={budget} onChange={setBudget} placeholder="40,000" />
                <div className={styles.slider}>
                  <label htmlFor="contingency" className={styles.fieldLabel}>
                    Unexpected surprises: <strong>{contingency}%</strong>
                  </label>
                  <input
                    id="contingency"
                    type="range"
                    min={0}
                    max={30}
                    step={1}
                    value={contingency}
                    onChange={(e) => setContingency(Number(e.target.value))}
                    style={{ "--fill": `${(contingency / 30) * 100}%` }}
                    className={styles.range}
                  />
                  <p className={styles.helper}>
                    Renovators often set aside 10–20% for what they find once walls and floors are opened.
                  </p>
                </div>
              </div>
              <div className={styles.hst}>
                <FormField
                  type="checkbox"
                  label="Add 13% HST. Most quotes list tax separately, so plan for it."
                  value={hst}
                  onChange={setHst}
                />
              </div>
              <div className={styles.financeBlock}>
                <h3 className={styles.financeTitle}>If you finance the difference</h3>
                <p className={styles.helper}>
                  Fill in the rate and term your bank or lender offers you. This is a rough payment, not a quote.
                </p>
                <div className={styles.budgetGrid}>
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
                </div>
              </div>
            </Card>
          </div>

          <aside className={styles.aside} id="estimate">
            <EstimateCard
              estimate={estimate.data}
              loading={estimate.loading}
              error={estimate.error?.message}
              ctaTo={`/app/homeowner/new?${ctaParams.toString()}`}
            />
          </aside>
        </div>

        {estimate.data && (
          <a href="#estimate" className={styles.mobileBar}>
            <span className={styles.mobileBarLabel}>Estimated total · {current?.label}</span>
            <span className={styles.mobileBarRange}>
              {money(estimate.data.low)}–{money(estimate.data.high)}
            </span>
            <span className={styles.mobileBarLink}>See details ↓</span>
          </a>
        )}

        <div className={cx("container", styles.suppliers)}>
          <SectionHeader
            eyebrow="Plan with local suppliers"
            title={`Suppliers for your ${label}`}
            size="sub"
            width="wide"
            aside={<span className="pill">Sponsored</span>}
            className={styles.suppliersHeader}
          />
          <div className={styles.supplierGrid}>
            {realProducts.map((product) => (
              <SupplierCard key={product.id} product={product} />
            ))}
            {placeholders.map((slot) => (
              <SupplierCard key={slot[0]} slot={slot} />
            ))}
          </div>
        </div>
      </section>

      <HiddenCosts />

      <section className="section section--paper section--tight">
        <div className={cx("container", styles.sources)}>
          <EyebrowLabel>The fine print</EyebrowLabel>
          <h2 className={styles.sourcesTitle}>Where these numbers come from</h2>
          <p>
            Ranges are HomeLynk planning figures for installed work (labour and materials) in Barrie and Simcoe County,
            before contingency and HST. Every home is different, so treat them as a starting point for your budget, not a
            quote.
          </p>
          <ul className={styles.sourceList}>
            {(options.data?.rates_table || []).map((row) => {
              const unit = row.unit === "sq ft" ? "per sq ft" : "per window or door";
              return (
                <li key={row.project_type}>
                  <strong>{row.label}:</strong> about {money(row.rates.basic[0])}–{money(row.rates.basic[1])} {unit} for
                  basic, {money(row.rates.mid[0])}–{money(row.rates.mid[1])} mid-range and {money(row.rates.high[0])}–
                  {money(row.rates.high[1])} high-end.
                </li>
              );
            })}
            <li>
              <strong>Contingency</strong> defaults to {defaults?.contingency_pct ?? DEFAULT_CUSHION_PCT}% and{" "}
              <strong>HST</strong> is 13% in Ontario. Totals are rounded to
              the nearest $1,000.
            </li>
            <li>
              <strong>Monthly payments</strong> assume a fixed rate, compounded monthly, with equal payments over the term
              you choose.
            </li>
          </ul>
          <p className={styles.disclaimer}>
            <Info size={14} aria-hidden="true" /> This is a planning tool, not a quote or financial advice. Prices change; get
            written quotes before you commit.
          </p>
        </div>
      </section>
    </>
  );
}
