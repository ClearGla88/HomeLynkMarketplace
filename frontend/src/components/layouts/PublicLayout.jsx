import { Outlet, useLocation } from "react-router-dom";
import { useEffect, useRef } from "react";
import { mountMotion } from "../../lib/motion.js";
import "../../styles/motion.css";
import Footer from "../Footer.jsx";
import Nav from "../Nav.jsx";

const NAV_CTA = {
  "/": { label: "Get matched", to: "/#get-matched" },
  "/budget": { label: "Get matched", to: "/#get-matched" },
  "/financing": { label: "Get connected", to: "/financing#connect" },
  // `short` is shown on phones, where the full label doesn't fit next to the logo and "Contractors".
  "/project-managers": { label: "Request a consultation", short: "Consultation", to: "/project-managers#consult" },
  "/sub-trade-bids": { label: "Get early access", to: "/sub-trade-bids#early-access" },
  "/suppliers": { label: "Partner with us", to: "/suppliers#partner" },
};

export default function PublicLayout() {
  const { pathname } = useLocation();
  const main = useRef(null);
  useEffect(() => mountMotion(main.current), [pathname]);
  return (
    <>
      <a href="#main" className="skip-link">
        Skip to content
      </a>
      <Nav cta={NAV_CTA[pathname] || NAV_CTA["/"]} solid={["/privacy", "/terms", "/contact"].includes(pathname)} />
      <main id="main" ref={main} tabIndex={-1}>
        <Outlet />
      </main>
      <Footer />
    </>
  );
}
