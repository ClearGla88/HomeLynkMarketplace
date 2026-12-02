import cx from "../lib/cx.js";
import styles from "./Card.module.css";

/**
 * tone: light (white) | dark (dark grey) | paper
 * accent: top | left | border  (red accent line for featured cards)
 */
export default function Card({ as: Tag = "div", tone = "light", accent, padded = true, shadow = false, className, children, ...rest }) {
  return (
    <Tag
      className={cx(
        styles.card,
        styles[tone],
        accent && styles[`accent-${accent}`],
        padded && styles.padded,
        shadow && styles.shadow,
        className,
      )}
      {...rest}
    >
      {children}
    </Tag>
  );
}
