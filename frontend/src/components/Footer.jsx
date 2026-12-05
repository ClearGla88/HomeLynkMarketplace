import { Link } from "react-router-dom";
import cx from "../lib/cx.js";
import Logo from "./Logo.jsx";
import styles from "./Footer.module.css";

const LINKS = [
  ["Home", "/"],
  ["Budget planner", "/budget"],
  ["Financing", "/financing"],
  ["Project managers", "/project-managers"],
  ["Sub-trade bids", "/sub-trade-bids"],
  ["Suppliers", "/suppliers"],
  ["Submit a project", "/app/homeowner/new"],
  ["Contact", "/contact"],
  ["Privacy policy", "/privacy"],
  ["Terms", "/terms"],
  ["Log in", "/login"],
];

export default function Footer() {
  return (
    <footer className={styles.footer}>
      <div className={cx("container", styles.inner)}>
        <div className={styles.brand}>
          <Logo />
          <p className={styles.copy}>© {new Date().getFullYear()} HomeLynk · Barrie, Ontario</p>
          <p className={styles.small}>Your project. Your choice.</p>
        </div>
        <nav aria-label="Footer" className={styles.links}>
          {LINKS.map(([label, to]) => (
            <Link viewTransition key={to} to={to} className={styles.link}>
              {label}
            </Link>
          ))}
        </nav>
      </div>
    </footer>
  );
}
