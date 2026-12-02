import cx from "../lib/cx.js";
import styles from "./EyebrowLabel.module.css";

/** Small uppercase, letter-spaced label in the accent colour, with a short rule before it. */
export default function EyebrowLabel({ children, as: Tag = "p", rule = true, className }) {
  return (
    <Tag className={cx(styles.eyebrow, className)}>
      {rule && <span className={styles.rule} aria-hidden="true" />}
      {children}
    </Tag>
  );
}
