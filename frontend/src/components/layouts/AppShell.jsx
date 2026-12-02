import { LogOut } from "lucide-react";
import { Link, NavLink } from "react-router-dom";
import { ROLE_LABEL, useAuth } from "../../lib/auth.jsx";
import cx from "../../lib/cx.js";
import Logo from "../Logo.jsx";
import styles from "./AppShell.module.css";

function personInitials(name = "") {
  return (
    name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((word) => word[0])
      .join("")
      .toUpperCase() || "?"
  );
}

function metaFor(user) {
  if (user.role === "homeowner") return [ROLE_LABEL.homeowner, user.town].filter(Boolean).join(" · ");
  if (user.role === "contractor") {
    return [user.company || ROLE_LABEL.contractor, user.plan === "pro" ? "Pro Bidder" : null].filter(Boolean).join(" · ");
  }
  return user.company || ROLE_LABEL[user.role];
}

/**
 * Logged-in layout: red announcement strip, dark app bar, tab bar.
 * tabs: [{ to, label, count, end }]
 */
export default function AppShell({ tabs = [], children }) {
  const { user, logout } = useAuth();

  return (
    <div className={styles.app}>
      <a href="#app-main" className="skip-link">
        Skip to content
      </a>
      <div className={styles.strip} role="note">
        <p>
          Early access preview. Businesses shown are samples for demonstration.{" "}
          <Link to="/" className={styles.stripLink}>
            Back to the site
          </Link>
        </p>
      </div>

      <header className={styles.bar}>
        <div className={cx("container", styles.barInner)}>
          <Logo />
          <div className={styles.right}>
            <Link to="/budget" className={cx(styles.pill, styles.hideSm)}>
              Budget planner
            </Link>
            <div className={styles.user}>
              <span className={styles.avatar} aria-hidden="true">
                {personInitials(user.name)}
              </span>
              <div className={styles.userText}>
                <p className={styles.userName}>{user.name}</p>
                <p className={styles.userMeta}>{metaFor(user)}</p>
              </div>
            </div>
            <button type="button" className={styles.pill} aria-label="Log out" onClick={() => logout("/")}>
              <LogOut size={14} aria-hidden="true" className={styles.showSm} />
              <span className={styles.hideSm} aria-hidden="true">
                Log out
              </span>
            </button>
          </div>
        </div>
      </header>

      {tabs.length > 0 && (
        <nav className={styles.subnav} aria-label="Dashboard sections">
          <div className={cx("container", styles.tabs)}>
            {tabs.map((tab) => (
              <NavLink
                key={tab.to}
                to={tab.to}
                end={tab.end}
                className={({ isActive }) => cx(styles.tab, isActive && styles.tabActive)}
              >
                {tab.label}
                {tab.count ? <span className={styles.count}>{tab.count}</span> : null}
              </NavLink>
            ))}
          </div>
        </nav>
      )}

      <main id="app-main" className={styles.main}>
        <div className="container">{children}</div>
      </main>
    </div>
  );
}
