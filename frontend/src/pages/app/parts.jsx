import { CheckCircle2, CircleAlert, Info } from "lucide-react";
import EyebrowLabel from "../../components/EyebrowLabel.jsx";
import cx from "../../lib/cx.js";
import { BADGE_LABEL } from "../../lib/options.js";
import styles from "./Dashboard.module.css";

export function PageHeader({ eyebrow, title, sub, action }) {
  return (
    <div className={styles.pageHeader}>
      <div>
        {eyebrow && <EyebrowLabel className={styles.pageEyebrow}>{eyebrow}</EyebrowLabel>}
        <h1 className={styles.pageTitle}>{title}</h1>
        {sub && <p className={styles.pageSub}>{sub}</p>}
      </div>
      {action && <div className={styles.pageAction}>{action}</div>}
    </div>
  );
}

const NOTICE_ICONS = { success: CheckCircle2, error: CircleAlert, info: Info };

export function Notice({ tone = "info", children, className }) {
  const Icon = NOTICE_ICONS[tone];
  return (
    <div className={cx(styles.notice, styles[`notice-${tone}`], className)} role={tone === "error" ? "alert" : "status"}>
      <Icon size={18} aria-hidden="true" />
      <div>{children}</div>
    </div>
  );
}

export function EmptyState({ title, body, action }) {
  return (
    <div className={styles.empty}>
      <p className={styles.emptyTitle}>{title}</p>
      {body && <p className={styles.emptyBody}>{body}</p>}
      {action && <div className={styles.emptyAction}>{action}</div>}
    </div>
  );
}

/** tone: accent | success | muted | dark */
export function StatusPill({ tone = "accent", children }) {
  return <span className={cx(styles.status, styles[`status-${tone}`])}>{children}</span>;
}

export function BadgeList({ badges = [] }) {
  if (!badges.length) return null;
  return (
    <div className={styles.badges}>
      {badges.map((badge) => (
        <span key={badge} className={styles.badge}>
          {BADGE_LABEL[badge] || badge}
        </span>
      ))}
    </div>
  );
}

export function Dots({ filled, total = 3 }) {
  return (
    <span className={styles.dots} aria-hidden="true">
      {Array.from({ length: total }, (_, i) => (
        <span key={i} className={cx(styles.dot, i < filled && styles.dotOn)} />
      ))}
    </span>
  );
}

export function Loading({ label = "Loading…" }) {
  return (
    <div className={styles.loading} role="status">
      <span className="spinner" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}

export function contractorMeta(c) {
  return [
    c.years_in_business ? `${c.years_in_business} yrs` : null,
    c.case_studies ? `${c.case_studies} case studies` : null,
    c.reply_time ? `replies in ${c.reply_time}` : null,
  ]
    .filter(Boolean)
    .join(" · ");
}
