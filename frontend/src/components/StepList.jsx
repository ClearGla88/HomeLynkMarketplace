import cx from "../lib/cx.js";
import styles from "./StepList.module.css";

/**
 * Numbered steps (01, 02, 03) in the accent colour.
 * layout: "stack" (number beside text) | "columns" (number above, side by side)
 */
export default function StepList({ steps, layout = "stack", className }) {
  return (
    <ol className={cx(styles.list, styles[layout], className)}>
      {steps.map((step, index) => (
        <li key={step.title} className={styles.item}>
          <span className={styles.number} aria-hidden="true">
            {String(index + 1).padStart(2, "0")}
          </span>
          <div>
            <h3 className={styles.title}>{step.title}</h3>
            <p className={styles.body}>{step.body}</p>
          </div>
        </li>
      ))}
    </ol>
  );
}
