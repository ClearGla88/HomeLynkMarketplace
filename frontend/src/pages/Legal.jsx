import { Link } from "react-router-dom";
import LeadForm from "../components/LeadForm.jsx";
import styles from "./Legal.module.css";

function Page({ title, children }) {
  return (
    <section className={styles.page}>
      <div className="container">
        <div className={styles.content}>
          <h1 className="h-section">{title}</h1>
          <p className={styles.updated}>Last updated December 5, 2026</p>
          {children}
        </div>
      </div>
    </section>
  );
}

export function Privacy() {
  return (
    <Page title="Privacy policy">
      <p>HomeLynk helps homeowners, contractors, suppliers and project managers connect. This policy explains how we handle information you provide through the service.</p>
      <h2>Information we collect</h2>
      <p>We collect account and contact details, project and bid information, messages, supplier listings, notification preferences and payment records. Contractors may also provide verification documents. Payment providers process payment details; do not send banking or card details through our forms.</p>
      <h2>How we use and share it</h2>
      <p>We use information to operate accounts, match projects, review qualifications, process requests and payments, prevent abuse and respond to support requests. A homeowner&apos;s contact details are shared with contractors they choose. We share financing requests with a lender only with your permission. Service providers help us host, store and deliver the service.</p>
      <p>Information may be processed or stored outside Canada and may be accessible to authorities under the laws of those jurisdictions. We retain information as needed to provide the service, resolve disputes and meet legal obligations, and use safeguards appropriate to its sensitivity.</p>
      <h2>Email and your choices</h2>
      <p>Marketing emails are optional. You can unsubscribe using the link in an email or change your account settings. Service messages such as requested password resets and payment receipts may still be sent. Cookies are used for sign-in and security.</p>
      <h2>Questions and requests</h2>
      <p>To ask about access, correction, deletion or a privacy concern, use our <Link to="/contact">contact form</Link>. You may also contact the Office of the Privacy Commissioner of Canada.</p>
    </Page>
  );
}

export function Terms() {
  return (
    <Page title="Terms of use">
      <p>By using HomeLynk, you agree to use the service lawfully and provide accurate information. Keep your account credentials secure and tell us if you suspect unauthorized use.</p>
      <h2>Marketplace</h2>
      <p>HomeLynk helps users connect; it does not guarantee a match, bid, quote, contractor&apos;s work or project outcome. Review credentials, scope, insurance, contracts and references before hiring. Only contractors selected by the homeowner receive that homeowner&apos;s contact details.</p>
      <h2>Estimates, financing and fees</h2>
      <p>Budget and payment figures are planning estimates, not quotes or financial advice. HomeLynk is not a lender; lenders set their own rates, eligibility and terms. Project-management fees, bid fees and subscription terms are shown on the relevant pages before purchase, plus applicable taxes.</p>
      <h2>Responsible use</h2>
      <p>Do not post misleading, unlawful or abusive content, misuse another person&apos;s information, or interfere with the service. We may hold a trade package for review, remove content or restrict an account when necessary to protect users or comply with law.</p>
      <h2>Questions</h2>
      <p>For help or questions about these terms, use our <Link to="/contact">contact form</Link>. Our <Link to="/privacy">privacy policy</Link> describes how we handle personal information.</p>
    </Page>
  );
}

export function Contact() {
  return (
    <Page title="Contact HomeLynk">
      <p>Send us a question or a privacy request. Please don&apos;t include payment details or sensitive documents in this form.</p>
      <LeadForm
        kind="contact"
        source="contact"
        fields={[
          { name: "name", label: "Name", required: true, autoComplete: "name" },
          { name: "email", label: "Email", type: "email", required: true, autoComplete: "email" },
          { name: "notes", label: "How can we help?", type: "textarea", required: true, span: 2 },
        ]}
        submitLabel="Send request"
        consentLabel="I agree that HomeLynk may use my information to respond to this request."
      />
    </Page>
  );
}
