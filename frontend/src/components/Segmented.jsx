import cx from "../lib/cx.js";
import styles from "./Segmented.module.css";

/** Single-choice segmented control (radio group) with arrow-key support. */
export default function Segmented({ options, value, onChange, label, size = "md", className }) {
  function onKeyDown(event) {
    const index = options.findIndex((o) => o.value === value);
    if (event.key === "ArrowRight" || event.key === "ArrowDown") {
      event.preventDefault();
      onChange(options[(index + 1) % options.length].value);
    } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
      event.preventDefault();
      onChange(options[(index - 1 + options.length) % options.length].value);
    }
  }

  return (
    <div className={cx(styles.track, styles[size], className)} role="radiogroup" aria-label={label} onKeyDown={onKeyDown}>
      {options.map((option) => {
        const active = option.value === value;
        return (
          <button
            key={option.value}
            type="button"
            role="radio"
            aria-checked={active}
            tabIndex={active ? 0 : -1}
            className={cx(styles.option, active && styles.active)}
            onClick={() => onChange(option.value)}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}
