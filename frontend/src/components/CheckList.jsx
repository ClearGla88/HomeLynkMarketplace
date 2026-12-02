import { Check } from "lucide-react";
import cx from "../lib/cx.js";
import styles from "./CheckList.module.css";

/** Red check marks with a bold title and optional muted description. */
export default function CheckList({ items, divided = false, compact = false, className }) {
  return (
    <ul className={cx(styles.list, divided && styles.divided, compact && styles.compact, className)}>
      {items.map((item) => {
        const entry = typeof item === "string" ? { title: item } : item;
        return (
          <li key={entry.title} className={styles.item}>
            <Check className={styles.icon} size={18} strokeWidth={3} aria-hidden="true" />
            <div>
              <p className={cx(styles.title, !entry.body && styles.plain)}>{entry.title}</p>
              {entry.body && <p className={styles.body}>{entry.body}</p>}
            </div>
          </li>
        );
      })}
    </ul>
  );
}
