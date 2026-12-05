import { ArrowRight, Check, Info } from "lucide-react";
import { Link } from "react-router-dom";
import cx from "../lib/cx.js";
import { compactMoney, money, number, plural } from "../lib/format.js";
import Button from "./Button.jsx";
import styles from "./EstimateCard.module.css";

function BudgetBar({ low, high, budget }) {
  const max = Math.max(high * 1.15, (budget || 0) * 1.1, 1);
  const pct = (value) => `${Math.min(100, Math.max(0, (value / max) * 100))}%`;
  return (
    <div className={styles.bar} aria-hidden="true">
      <div className={styles.track}>
        <span className={styles.fill} style={{ left: pct(low), width: `calc(${pct(high)} - ${pct(low)})` }} />
        {budget != null && (
          <span className={styles.marker} style={{ left: pct(budget) }}>
            <span className={styles.markerLabel}>Your budget</span>
          </span>
        )}
      </div>
      <div className={styles.ticks}>
        <span>$0</span>
        <span>{compactMoney(max)}</span>
      </div>
    </div>
  );
}

/**
 * Dark estimate card for the budget planner.
 * `estimate` is the POST /api/estimate response.
 */
export default function EstimateCard({ estimate, loading, error, ctaTo, className }) {
  if (!estimate) {
    return (
      <div className={cx(styles.card, className)} aria-busy={loading}>
        <p className={styles.eyebrow}>Estimated total</p>
        {error ? (
          <p className={styles.error}>{error}</p>
        ) : (
          <div className={styles.skeleton}>
            <span />
            <span />
            <span />
          </div>
        )}
      </div>
    );
  }

  const {
    low,
    high,
    project_label: label,
    budget,
    budget_status: status,
    shortfall,
    breakdown,
    monthly,
    financed_amount: financed,
    rate,
    years,
    contingency_pct: contingency,
    include_hst: hst,
    subtotal_low: constructionLow,
    subtotal_high: constructionHigh,
    pm_fee_low: feeLow,
    pm_fee_high: feeHigh,
    pm_minimum_project: minimumProject,
  } = estimate;

  const extrasNote = [contingency > 0 && `${contingency}% contingency`, hst && "HST"].filter(Boolean).join(" and ");

  return (
    <div className={cx(styles.card, loading && styles.updating, className)} aria-live="polite">
      <p className={styles.eyebrow}>Estimated total · {label}</p>
      <p className={styles.range}>
        {money(low)}
        <span className={styles.dash}>–</span>
        {money(high)}
      </p>
      <p className={styles.sub}>Installed{extrasNote ? `, with ${extrasNote}` : ""}</p>
      <p className={styles.sub}>Illustrative planning figures; not yet verified against current local quotes.</p>

      <BudgetBar low={low} high={high} budget={budget} />

      {status === "short" && (
        <div className={cx(styles.alert, styles.alertShort)}>
          <p className={styles.alertTitle}>Short by about {money(Math.round(shortfall / 1000) * 1000)}</p>
          <p>Try a lower finish level or smaller size, split the work into phases, or look at financing the difference below.</p>
        </div>
      )}
      {status === "tight" && (
        <div className={cx(styles.alert, styles.alertOk)}>
          <p className={styles.alertTitle}>Tight: your budget covers the low end</p>
          <p>Keep the scope tight, or plan to finance part of it if quotes come in high.</p>
        </div>
      )}
      {status === "covered" && (
        <div className={cx(styles.alert, styles.alertGood)}>
          <p className={styles.alertTitle}>
            <Check size={16} strokeWidth={3} aria-hidden="true" /> Your budget covers this range
          </p>
          <p>You have room for surprises. Get at least three written quotes before you commit.</p>
        </div>
      )}

      <dl className={styles.rows}>
        {breakdown.map((line) => (
          <div key={line.label} className={styles.row}>
            <dt>{line.label}</dt>
            <dd>
              {compactMoney(line.low)}–{compactMoney(line.high)}
            </dd>
          </div>
        ))}
        <div className={cx(styles.row, styles.total)}>
          <dt>Plan for</dt>
          <dd>
            {compactMoney(low)}–{compactMoney(high)}
          </dd>
        </div>
      </dl>

      {monthly > 0 && (
        <div className={styles.finance}>
          <p className={styles.eyebrow}>{budget != null ? "If you finance the gap" : "If you finance it all"}</p>
          <p className={styles.monthly}>
            about {money(monthly)}
            <span>/month</span>
          </p>
          <p className={styles.financeNote}>
            Borrowing {money(financed)}
            {budget != null ? " (middle of the range minus your budget)" : " (middle of the range)"} at {number(rate)}% for{" "}
            {plural(years, "year")}.
          </p>
          <Link to="/financing" className={styles.financeLink}>
            See financing options <ArrowRight size={14} aria-hidden="true" />
          </Link>
        </div>
      )}

      <Button to={ctaTo} block arrow className={styles.cta}>
        Get matched for this project
      </Button>
      <p className={styles.fine}>Free for homeowners. Only the contractors you choose get your details.</p>

      <div className={styles.pm}>
        <Info size={15} aria-hidden="true" />
        <p>
          Want an expert on your side?{" "}
          <Link to="/project-managers" className={styles.pmLink}>
            Hire a HomeLynk project manager
          </Link>
          .{" "}
          {constructionHigh < minimumProject
            ? `Project management starts at ${money(minimumProject)} of construction cost.`
            : constructionLow < minimumProject
              ? `Project management starts at ${money(minimumProject)} of construction cost. Ask for a fee estimate if your project qualifies.`
              : `Estimated fee for this project: ${money(feeLow)}–${money(feeHigh)} plus HST.`}
        </p>
      </div>
    </div>
  );
}
