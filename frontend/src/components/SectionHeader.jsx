import cx from "../lib/cx.js";
import EyebrowLabel from "./EyebrowLabel.jsx";
import styles from "./SectionHeader.module.css";

/**
 * Eyebrow + display heading + optional lead, with an optional element on the right.
 * size: "section" (large) | "sub" (smaller display heading)
 */
export default function SectionHeader({
  eyebrow,
  title,
  lead,
  aside,
  as: Tag = "h2",
  size = "section",
  width = "narrow",
  className,
}) {
  return (
    <div className={cx(styles.header, aside && styles.withAside, className)}>
      <div className={cx(styles.text, styles[width])}>
        {eyebrow && <EyebrowLabel>{eyebrow}</EyebrowLabel>}
        <Tag className={size === "sub" ? "h-sub" : "h-section"}>{title}</Tag>
        {lead && <p className={cx("lead", styles.lead)}>{lead}</p>}
      </div>
      {aside && <div className={styles.aside}>{aside}</div>}
    </div>
  );
}
