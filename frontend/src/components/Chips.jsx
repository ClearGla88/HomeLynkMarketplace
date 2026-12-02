import cx from "../lib/cx.js";
import styles from "./Chips.module.css";

/**
 * A row of pill chips. When `onSelect` is given the chips act as toggle buttons.
 * items: [{ value, label, count }] or strings.
 */
export default function Chips({ items, label, value, onSelect, tone = "light", size = "md", className }) {
  const normalized = items.map((item) => (typeof item === "string" ? { value: item, label: item } : item));
  return (
    <div className={cx(styles.row, styles[tone], styles[size], className)}>
      {label && <span className={styles.label}>{label}</span>}
      {normalized.map((item) =>
        onSelect ? (
          <button
            key={item.value}
            type="button"
            className={cx(styles.chip, styles.button, value === item.value && styles.active)}
            aria-pressed={value === item.value}
            onClick={() => onSelect(item.value)}
          >
            {item.label}
            {item.count !== undefined && <span className={styles.count}>{item.count}</span>}
          </button>
        ) : (
          <span key={item.value} className={styles.chip}>
            {item.label}
          </span>
        ),
      )}
    </div>
  );
}
