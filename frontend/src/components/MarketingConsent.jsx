import { Link } from "react-router-dom";
import { useApi } from "../lib/hooks.js";
import FormField from "./FormField.jsx";

export function MarketingContact({ address }) {
  return (
    <p style={{ color: "var(--muted)", fontSize: "0.8rem", marginTop: 8 }}>
      HomeLynk, {address}. <Link to="/contact" className="link-accent">Contact us</Link>.
    </p>
  );
}

export default function MarketingConsent({ value, onChange, label = "Email me HomeLynk news, offers and updates. I can unsubscribe at any time." }) {
  const { data } = useApi("/api/auth/marketing");
  const address = data?.mailing_address;
  if (!address && !value) return null;

  return (
    <div style={{ gridColumn: "1 / -1" }}>
      <FormField type="checkbox" label={label} value={value} onChange={onChange} />
      {address ? <MarketingContact address={address} /> : (
        <p style={{ color: "var(--muted)", fontSize: "0.8rem", marginTop: 8 }}>Email updates are unavailable. You can turn them off here.</p>
      )}
    </div>
  );
}
