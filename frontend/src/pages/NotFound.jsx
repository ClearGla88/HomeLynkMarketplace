import Button from "../components/Button.jsx";
import EyebrowLabel from "../components/EyebrowLabel.jsx";

export default function NotFound() {
  return (
    <section className="section section--dark" style={{ minHeight: "80vh", display: "grid", alignItems: "center" }}>
      <div className="container" style={{ paddingTop: "var(--nav-h)" }}>
        <EyebrowLabel>Error 404</EyebrowLabel>
        <h1 className="h-hero" style={{ maxWidth: "10em" }}>
          This page isn't <span className="accent">on the plans.</span>
        </h1>
        <p className="lead" style={{ marginTop: 24 }}>
          The link may be old, or the page may have moved.
        </p>
        <div style={{ display: "flex", gap: 14, flexWrap: "wrap", marginTop: 32 }}>
          <Button to="/" arrow>
            Back to HomeLynk
          </Button>
          <Button to="/budget" variant="outline-light">
            Open the budget planner
          </Button>
        </div>
      </div>
    </section>
  );
}
