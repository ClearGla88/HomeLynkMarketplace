import { Link } from "react-router-dom";
import cx from "../lib/cx.js";
import styles from "./Logo.module.css";

export function LogoMark({ size = 26 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true" className={styles.mark}>
      <path d="M5 15 16 6l11 9v12H5z" fill="var(--accent)" />
      <path d="M5 15 16 6l11 9v12H5z" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinejoin="round" />
      <rect x="13" y="18.5" width="6" height="8.5" fill="#fff" />
    </svg>
  );
}

export default function Logo({ to = "/", className, tone = "light" }) {
  return (
    <Link to={to} className={cx(styles.logo, tone === "dark" && styles.dark, className)} aria-label="HomeLink home">
      <LogoMark />
      <span className={styles.word}>HomeLink</span>
    </Link>
  );
}
