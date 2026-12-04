import { ArrowRight } from "lucide-react";
import { Link } from "react-router-dom";
import cx from "../lib/cx.js";
import styles from "./Button.module.css";

/**
 * variant: primary | outline-light | outline-dark | outline-accent | ghost | dark
 * size: sm | md | lg
 */
export default function Button({
  to,
  href,
  variant = "primary",
  size = "md",
  arrow = false,
  block = false,
  loading = false,
  className,
  children,
  ...rest
}) {
  const classes = cx(styles.btn, styles[variant], styles[size], block && styles.block, loading && styles.loading, className);
  const content = (
    <>
      {loading && <span className={cx("spinner", styles.spin)} aria-hidden="true" />}
      <span>{children}</span>
      {arrow && <ArrowRight className={styles.arrow} size={size === "sm" ? 14 : 17} strokeWidth={2.4} aria-hidden="true" />}
    </>
  );
  if (to) {
    return (
      <Link to={to} viewTransition data-magnetic="" className={classes} {...rest}>
        {content}
      </Link>
    );
  }
  if (href) {
    return (
      <a href={href} className={classes} {...rest}>
        {content}
      </a>
    );
  }
  return (
    <button type="button" {...rest} className={classes} disabled={loading || rest.disabled}>
      {content}
    </button>
  );
}
