import { Menu, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { ROLE_HOME, useAuth } from "../lib/auth.jsx";
import cx from "../lib/cx.js";
import { useScrolled } from "../lib/hooks.js";
import Logo from "./Logo.jsx";
import styles from "./Nav.module.css";

const LINKS = [
  { label: "Homeowners", to: "/", isActive: (l) => l.pathname === "/" && l.hash !== "#contractors" },
  // Aric's spec: on phones the bar shows only "Contractors" and the orange button.
  { label: "Contractors", to: "/#contractors", phone: true, isActive: (l) => l.pathname === "/" && l.hash === "#contractors" },
  { label: "Budget", to: "/budget" },
  { label: "Financing", to: "/financing" },
  { label: "Project managers", to: "/project-managers" },
  { label: "Sub-trade bids", to: "/sub-trade-bids" },
  { label: "Suppliers", to: "/suppliers" },
];

function activeFor(link, location) {
  return link.isActive ? link.isActive(location) : location.pathname.startsWith(link.to);
}

export default function Nav({ cta, solid = false }) {
  const location = useLocation();
  const { user } = useAuth();
  const scrolled = useScrolled(12);
  const [open, setOpen] = useState(false);

  useEffect(() => setOpen(false), [location.pathname, location.hash]);

  useEffect(() => {
    document.body.style.overflow = open ? "hidden" : "";
    const onKey = (event) => event.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = "";
      window.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const account = user ? { label: "Dashboard", to: ROLE_HOME[user.role] || "/" } : { label: "Log in", to: "/login" };

  return (
    <header className={cx(styles.nav, (solid || scrolled || open) && styles.solid)}>
      <div className={cx("container", styles.inner)}>
        <Logo className={styles.logo} />
        <nav className={styles.links} aria-label="Main">
          {LINKS.map((link) => {
            const active = activeFor(link, location);
            return (
              <Link viewTransition
                key={link.label}
                to={link.to}
                className={cx(styles.link, active && styles.active, link.phone && styles.keep)}
                aria-current={active ? "page" : undefined}
              >
                {link.label}
              </Link>
            );
          })}
          <Link viewTransition to={account.to} className={cx(styles.link, location.pathname === account.to && styles.active)}>
            {account.label}
          </Link>
          <Link viewTransition to={cta.to} className={cx(styles.cta, styles.keep)}>
            {cta.short ? (
              <>
                <span className={styles.ctaFull}>{cta.label}</span>
                <span className={styles.ctaShort}>{cta.short}</span>
              </>
            ) : (
              cta.label
            )}
          </Link>
        </nav>
        <button
          type="button"
          className={styles.burger}
          aria-expanded={open}
          aria-controls="mobile-menu"
          onClick={() => setOpen((value) => !value)}
        >
          {open ? <X size={22} aria-hidden="true" /> : <Menu size={22} aria-hidden="true" />}
          <span className="visually-hidden">{open ? "Close menu" : "Open menu"}</span>
        </button>
      </div>

      <div id="mobile-menu" className={cx(styles.drawer, open && styles.drawerOpen)} hidden={!open}>
        <nav aria-label="Mobile" className={styles.drawerLinks}>
          {LINKS.map((link) => (
            <Link viewTransition key={link.label} to={link.to} className={cx(styles.drawerLink, activeFor(link, location) && styles.active)}>
              {link.label}
            </Link>
          ))}
          <Link viewTransition to={account.to} className={styles.drawerLink}>
            {account.label}
          </Link>
        </nav>
        <Link viewTransition to={cta.to} className={styles.drawerCta}>
          {cta.label}
        </Link>
      </div>
    </header>
  );
}
