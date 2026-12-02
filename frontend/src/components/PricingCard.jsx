import cx from "../lib/cx.js";
import Card from "./Card.jsx";
import CheckList from "./CheckList.jsx";
import styles from "./PricingCard.module.css";

/** A plan card. `featured` adds the red border; `children` render between the price and the features. */
export default function PricingCard({
  eyebrow,
  title,
  price,
  period,
  priceNote,
  description,
  features,
  children,
  cta,
  footnote,
  featured = false,
  tone = "dark",
  className,
}) {
  return (
    <Card tone={tone} className={cx(styles.card, featured && styles.featured, className)}>
      {eyebrow && <p className={styles.eyebrow}>{eyebrow}</p>}
      <h3 className={styles.title}>{title}</h3>
      {price && (
        <p className={styles.price}>
          <span className={styles.amount}>{price}</span>
          {period && <span className={styles.period}>{period}</span>}
        </p>
      )}
      {priceNote && <p className={styles.priceNote}>{priceNote}</p>}
      {description && <p className={styles.description}>{description}</p>}
      {children}
      {features && <CheckList items={features} className={styles.features} />}
      {cta && <div className={styles.cta}>{cta}</div>}
      {footnote && <p className={styles.footnote}>{footnote}</p>}
    </Card>
  );
}
