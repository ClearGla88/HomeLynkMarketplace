import cx from "../lib/cx.js";
import Card from "./Card.jsx";
import styles from "./Calculator.module.css";

/**
 * Calculator layout.
 *  variant="split": white inputs card on the left, dark result card (red top line) on the right.
 *  variant="card":  one white card with inputs, line items, then the big figure.
 */
export default function Calculator({
  variant = "split",
  inputs,
  eyebrow,
  figure,
  unit,
  caption,
  rows = [],
  footnote,
  action,
  error,
  loading = false,
  className,
}) {
  const rowList = rows.length > 0 && (
    <dl className={styles.rows}>
      {rows.map((row) => (
        <div key={row.label} className={styles.row}>
          <dt>{row.label}</dt>
          <dd>{row.value}</dd>
        </div>
      ))}
    </dl>
  );
  const big = (
    <>
      {eyebrow && <p className={styles.eyebrow}>{eyebrow}</p>}
      <p className={styles.figure}>
        {figure}
        {unit && <span className={styles.unit}>{unit}</span>}
      </p>
      {caption && <p className={styles.caption}>{caption}</p>}
    </>
  );

  if (variant === "card") {
    return (
      <Card accent="top" shadow className={cx(styles.single, loading && styles.loading, className)}>
        <div className={styles.inputs}>{inputs}</div>
        {rowList}
        <div className={styles.singleResult} aria-live="polite">
          {big}
        </div>
        {error && <p className={styles.error}>{error}</p>}
        {action && <div className={styles.action}>{action}</div>}
        {footnote && <p className={styles.footnote}>{footnote}</p>}
      </Card>
    );
  }

  return (
    <div className={cx(styles.split, className)}>
      <Card className={styles.inputsCard}>
        <div className={styles.inputs}>{inputs}</div>
      </Card>
      <div className={cx(styles.result, loading && styles.loading)} aria-live="polite">
        {big}
        {rowList}
        {error && <p className={styles.error}>{error}</p>}
        {action && <div className={styles.action}>{action}</div>}
        {footnote && <p className={styles.footnote}>{footnote}</p>}
      </div>
    </div>
  );
}
