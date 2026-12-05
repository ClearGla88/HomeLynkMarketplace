import { Flag, Mail, Phone } from "lucide-react";
import { useMemo, useState } from "react";
import { Link, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import Button from "../../components/Button.jsx";
import FormField from "../../components/FormField.jsx";
import AppShell from "../../components/layouts/AppShell.jsx";
import { api } from "../../lib/api.js";
import { useAuth } from "../../lib/auth.jsx";
import { money, moneyRange, number, parseAmount, plural, timeAgo } from "../../lib/format.js";
import { useApi } from "../../lib/hooks.js";
import { PROJECT_TYPES, TOWNS, TRADES } from "../../lib/options.js";
import styles from "./Dashboard.module.css";
import BillingPanel from "./Billing.jsx";
import NotificationSettings from "./NotificationSettings.jsx";
import { BadgeList, EmptyState, Loading, Notice, PageHeader, StatusPill, contractorMeta } from "./parts.jsx";

const BID_STATUS = {
  submitted: ["accent", "Submitted"],
  awarded: ["success", "Awarded"],
  declined: ["muted", "Not selected"],
};

const PACKAGE_STATUS = {
  open: ["success", "Live on the board"],
  held: ["accent", "Held for review"],
  awarded: ["dark", "Awarded"],
  closed: ["muted", "Closed"],
};

function feeText(fee) {
  return fee === 0 ? "Included in Pro Bidder" : `Bid fee: ${money(fee)}`;
}

/* ------------------------------------------------------------------ Find work */

function JobCard({ initial, onChanged }) {
  const { user, refresh } = useAuth();
  const verified = user.badges.includes("business") && user.badges.includes("insurance");
  const [project, setProject] = useState(initial);
  const [needsCredit, setNeedsCredit] = useState(false);
  const [open, setOpen] = useState(false);
  const [amount, setAmount] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");

  async function submitBid(event) {
    event.preventDefault();
    const value = parseAmount(amount);
    if (!value || value <= 0) {
      setError("Enter your bid amount.");
      return;
    }
    setBusy(true);
    setError("");
    setNeedsCredit(false);
    try {
      const bid = await api("/api/bids", { method: "POST", body: { project_id: project.id, amount: Math.round(value), message } });
      setProject((p) => ({ ...p, my_bid: bid, bid_count: p.bid_count + 1 }));
      setOpen(false);
      setNote(
        `Bid sent. ${bid.fee ? `${money(bid.fee)} bid fee taken from your bid credit.` : "No fee on your Pro Bidder plan."}`,
      );
      refresh().catch(() => {});
      onChanged();
    } catch (err) {
      setError(err.message);
      setNeedsCredit(err.status === 402);
    } finally {
      setBusy(false);
    }
  }

  async function withdraw() {
    if (!window.confirm("Withdraw this bid? The fee isn't refunded immediately, but will be credited if a reported price issue is confirmed.")) return;
    setBusy(true);
    setError("");
    try {
      await api(`/api/bids/${project.my_bid.id}`, { method: "DELETE" });
      setProject((p) => ({ ...p, my_bid: null, bid_count: Math.max(0, p.bid_count - 1) }));
      setNote("Bid withdrawn.");
      onChanged();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function flag() {
    if (!window.confirm("Flag this package? Do it when the scope doesn't match the price range.")) return;
    setError("");
    try {
      const updated = await api(`/api/projects/${project.id}/flag`, { method: "POST" });
      setProject(updated);
      setNote("Thanks. The package is held for review. Eligible bid fees are credited if the price issue is confirmed.");
      onChanged();
    } catch (err) {
      setError(err.message);
    }
  }

  const meta = [
    project.town,
    project.size_sqft ? `${number(project.size_sqft)} sq ft` : null,
    `Posted by ${project.owner.company || project.owner.name}${project.owner.is_sample ? " (sample)" : ""}`,
    project.bid_count ? `${plural(project.bid_count, "bid")} so far` : "No bids yet",
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <article className={styles.card}>
      <div className={styles.job}>
        <div>
          <span className={styles.tradeChip}>{project.trade_label}</span>
          <h2 className={styles.cardTitle}>{project.title}</h2>
          <p className={styles.meta}>{meta}</p>
          {project.description && <p className={styles.desc}>{project.description}</p>}
        </div>
        <div className={styles.jobSide}>
          <p className={styles.amount}>{moneyRange(project.price_low, project.price_high)}</p>
          {project.price_check === "passed" && project.status === "open" ? (
            <StatusPill tone="success">Price checked</StatusPill>
          ) : (
            <StatusPill tone="muted">Under review</StatusPill>
          )}
          {project.timeline && <p className={styles.timeline}>{project.timeline}</p>}
        </div>
      </div>

      {note && <Notice tone="success" className={styles.section}>{note}</Notice>}
      {error && (
        <Notice tone="error" className={styles.section}>
          {error}
          {needsCredit && (
            <>
              {" "}
              <Link to="/app/contractor/plan" className="link-accent">
                Add bid credit
              </Link>
            </>
          )}
        </Notice>
      )}

      {project.my_bid ? (
        <div className={styles.myBid}>
          <StatusPill tone={BID_STATUS[project.my_bid.status]?.[0]}>{BID_STATUS[project.my_bid.status]?.[1]}</StatusPill>
          <span>
            Your bid: <strong>{money(project.my_bid.amount)}</strong>
          </span>
          <span className={styles.fee}>{project.my_bid.fee ? `Fee paid: ${money(project.my_bid.fee)}` : "No fee"}</span>
          {project.my_bid.status === "submitted" && (
            <button type="button" className={styles.textButton} onClick={withdraw} disabled={busy}>
              Withdraw
            </button>
          )}
        </div>
      ) : open ? (
        <form className={styles.bidForm} onSubmit={submitBid} noValidate>
          <FormField label="Your bid" prefix="$" inputMode="numeric" value={amount} onChange={setAmount} placeholder="10,000" />
          <FormField
            label="Message to the contractor"
            optional
            value={message}
            onChange={setMessage}
            placeholder="Start date, crew size, what's included"
          />
          <div className={styles.formActions}>
            <Button type="submit" size="sm" loading={busy}>
              Submit bid
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <span className={styles.fee}>
              {project.bid_fee ? (
                <>
                  <strong>{money(project.bid_fee)}</strong> bid fee, taken from your bid credit when you submit. It comes
                  back if a flagged price issue is confirmed.
                </>
              ) : (
                "No bid fee on your Pro Bidder plan for this package."
              )}
            </span>
          </div>
        </form>
      ) : (
        project.status === "open" && (
          <div className={styles.jobActions}>
            <Button size="sm" onClick={() => setOpen(true)} disabled={!verified}>
              Place bid
            </Button>
            <span className={styles.fee}>
              {verified ? feeText(project.bid_fee) : "Current business and insurance verification is required to bid."}
            </span>
          </div>
        )
      )}

      <footer className={styles.cardFoot}>
        <span>Posted {timeAgo(project.created_at)}</span>
        {project.status === "open" && (
          <button type="button" className={styles.textButton} onClick={flag} disabled={project.my_flagged}>
            <Flag size={12} aria-hidden="true" /> {project.my_flagged ? "You flagged this package" : "Scope doesn't match the range? Flag it"}
          </button>
        )}
      </footer>
    </article>
  );
}

function FindWork({ board, onChanged }) {
  const { user } = useAuth();
  const [trade, setTrade] = useState("");
  const items = useMemo(() => (board.data || []).filter((p) => !trade || p.trade === trade), [board.data, trade]);

  return (
    <>
      <PageHeader
        eyebrow="Bid board"
        title="Find work"
        sub="Trade packages posted by other contractors. Every range has passed our fair-price check."
        action={
          <Link to="/app/contractor/plan" className={styles.fee}>
            Plan: <strong>{user.plan === "pro" ? "Pro Bidder" : "Pay per bid"}</strong> · Bid credit:{" "}
            <strong>{money(user.credit_balance)}</strong>
          </Link>
        }
      />
      <div className={styles.toolbar}>
        <FormField
          label="Trade"
          type="select"
          options={TRADES}
          value={trade}
          onChange={setTrade}
          placeholder="All trades"
          className={styles.toolbarField}
        />
        <span className={styles.fee}>{plural(items.length, "package")}</span>
      </div>
      {board.loading && !board.data && <Loading label="Loading packages…" />}
      {board.error && <Notice tone="error">{board.error.message}</Notice>}
      {board.data && items.length === 0 && (
        <EmptyState title="No open packages right now" body="New trade packages show up here as soon as they pass the fair-price check." />
      )}
      <div className={styles.list}>
        {items.map((project) => (
          <JobCard key={project.id} initial={project} onChanged={onChanged} />
        ))}
      </div>
    </>
  );
}

/* --------------------------------------------------------------- Post package */

function PostPackage({ onPosted }) {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    trade: "",
    title: "",
    town: TOWNS.some((t) => t.value === user.town) ? user.town : "",
    area: "",
    size_sqft: "",
    timeline: "",
    price_low: "",
    price_high: "",
    description: "",
  });
  const [errors, setErrors] = useState({});
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const set = (name) => (value) => {
    setForm((prev) => ({ ...prev, [name]: value }));
    setErrors((prev) => ({ ...prev, [name]: undefined }));
  };

  async function onSubmit(event) {
    event.preventDefault();
    const low = parseAmount(form.price_low);
    const high = parseAmount(form.price_high);
    const found = {};
    if (!form.trade) found.trade = "Choose the trade.";
    if (!form.title.trim()) found.title = "Give the package a short title.";
    if (!form.town) found.town = "Choose the town.";
    if (!low) found.price_low = "Enter the low end.";
    if (!high) found.price_high = "Enter the high end.";
    if (low && high && high < low) found.price_high = "The high end must be at least the low end.";
    if (form.size_sqft && !(Number(form.size_sqft) > 0)) found.size_sqft = "Enter a number.";
    setErrors(found);
    if (Object.keys(found).length) return;

    setBusy(true);
    setMessage("");
    try {
      const created = await api("/api/projects", {
        method: "POST",
        body: {
          kind: "trade_package",
          trade: form.trade,
          title: form.title.trim(),
          town: form.area.trim() ? `${form.town} (${form.area.trim()})` : form.town,
          size_sqft: form.size_sqft ? Math.round(Number(form.size_sqft)) : null,
          timeline: form.timeline.trim() || null,
          price_low: Math.round(low),
          price_high: Math.round(high),
          description: form.description.trim(),
        },
      });
      onPosted();
      navigate("/app/contractor/packages", {
        state: {
          flash:
            created.status === "open"
              ? { tone: "success", text: `“${created.title}” passed the fair-price check and is live on the bid board.` }
              : { tone: "error", text: `“${created.title}” is held for review. ${created.price_check_note}` },
        },
      });
    } catch (err) {
      setMessage(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="Free for general contractors"
        title="Post a trade package"
        sub="Post the scope, dates and a realistic price range. We screen it against preliminary price thresholds before verified subs can bid."
      />
      <form className={styles.formCard} onSubmit={onSubmit} noValidate>
        <div className={styles.formGrid}>
          <FormField label="Trade" type="select" options={TRADES} value={form.trade} onChange={set("trade")} error={errors.trade} />
          <FormField
            label="Title"
            placeholder="e.g. Basement rough-in and finish"
            value={form.title}
            onChange={set("title")}
            error={errors.title}
          />
          <FormField label="Town" type="select" options={TOWNS} value={form.town} onChange={set("town")} error={errors.town} />
          <FormField label="Area or neighbourhood" optional placeholder="e.g. Painswick" value={form.area} onChange={set("area")} />
          <FormField
            label="Size (sq ft)"
            optional
            type="number"
            min={1}
            value={form.size_sqft}
            onChange={set("size_sqft")}
            error={errors.size_sqft}
            hint="Used for the fair-price check."
          />
          <FormField label="When does it start?" optional placeholder="e.g. Starts mid-January" value={form.timeline} onChange={set("timeline")} />
          <FormField label="Price range: low" prefix="$" inputMode="numeric" value={form.price_low} onChange={set("price_low")} error={errors.price_low} />
          <FormField label="Price range: high" prefix="$" inputMode="numeric" value={form.price_high} onChange={set("price_high")} error={errors.price_high} />
          <FormField
            label="Scope"
            type="textarea"
            span={2}
            placeholder="What's included, drawings, materials supplied, site access, permits"
            value={form.description}
            onChange={set("description")}
          />
        </div>
        {message && <Notice tone="error" className={styles.section}>{message}</Notice>}
        <div className={styles.formActions}>
          <Button type="submit" loading={busy} arrow>
            Post package
          </Button>
          <span className={styles.formNote}>Posting is free. Subs pay to bid.</span>
        </div>
      </form>
    </>
  );
}

/* ---------------------------------------------------------------- My packages */

function PackageBids({ project, onAwarded }) {
  const bids = useApi(`/api/bids?project_id=${project.id}`);
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState("");

  async function award(bid) {
    if (!window.confirm(`Award this package to ${bid.bidder.company || bid.bidder.name} for ${money(bid.amount)}?`)) return;
    setBusy(bid.id);
    setError("");
    try {
      await api(`/api/bids/${bid.id}/award`, { method: "POST" });
      bids.reload();
      onAwarded();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(null);
    }
  }

  if (bids.loading && !bids.data) return <Loading label="Loading bids…" />;
  if (bids.error) return <Notice tone="error">{bids.error.message}</Notice>;
  if (!bids.data?.length) return <p className={styles.meta}>No bids yet.</p>;

  return (
    <>
      {error && <Notice tone="error">{error}</Notice>}
      <div className={styles.rows}>
        {bids.data.map((bid) => (
          <div key={bid.id} className={styles.row}>
            <div>
              <p className={styles.rowTitle}>{bid.bidder.company || bid.bidder.name}</p>
              <p className={styles.rowMeta}>{contractorMeta(bid.bidder)}</p>
              <BadgeList badges={bid.bidder.badges} />
              {bid.message && <p className={styles.desc}>“{bid.message}”</p>}
              {bid.status === "awarded" && (bid.bidder.phone || bid.bidder.email) && (
                <p className={styles.contact}>
                  {bid.bidder.phone && (
                    <a href={`tel:${bid.bidder.phone}`}>
                      <Phone size={14} aria-hidden="true" /> {bid.bidder.phone}
                    </a>
                  )}
                  {bid.bidder.email && (
                    <a href={`mailto:${bid.bidder.email}`}>
                      <Mail size={14} aria-hidden="true" /> {bid.bidder.email}
                    </a>
                  )}
                </p>
              )}
            </div>
            <p className={styles.rowAmount}>{money(bid.amount)}</p>
            <div className={styles.rowActions}>
              {bid.status === "submitted" && project.status === "open" ? (
                <Button size="sm" loading={busy === bid.id} onClick={() => award(bid)}>
                  Award
                </Button>
              ) : (
                <StatusPill tone={BID_STATUS[bid.status]?.[0]}>{BID_STATUS[bid.status]?.[1]}</StatusPill>
              )}
            </div>
          </div>
        ))}
      </div>
    </>
  );
}

function PackageCard({ project, onChanged }) {
  const [showBids, setShowBids] = useState(project.bid_count > 0 && project.status !== "closed");
  const [low, setLow] = useState(String(project.price_low ?? ""));
  const [high, setHigh] = useState(String(project.price_high ?? ""));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [tone, label] = PACKAGE_STATUS[project.status] || ["muted", project.status];

  async function patch(body) {
    setBusy(true);
    setError("");
    try {
      await api(`/api/projects/${project.id}`, { method: "PATCH", body });
      onChanged();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <article className={styles.card}>
      <div className={styles.job}>
        <div>
          <span className={styles.tradeChip}>{project.trade_label}</span>
          <h2 className={styles.cardTitle}>{project.title}</h2>
          <p className={styles.meta}>
            {[project.town, project.size_sqft ? `${number(project.size_sqft)} sq ft` : null, project.timeline, plural(project.bid_count, "bid")]
              .filter(Boolean)
              .join(" · ")}
          </p>
        </div>
        <div className={styles.jobSide}>
          <p className={styles.amount}>{moneyRange(project.price_low, project.price_high)}</p>
          <StatusPill tone={tone}>{label}</StatusPill>
        </div>
      </div>

      {error && (
        <Notice tone="error" className={styles.section}>
          {error}
          {needsCredit && (
            <>
              {" "}
              <Link to="/app/contractor/plan" className="link-accent">
                Add bid credit
              </Link>
            </>
          )}
        </Notice>
      )}

      {project.status === "held" && (
        <div className={styles.section}>
          <Notice tone="error">{project.price_check_note}</Notice>
          <div className={styles.bidForm}>
            <FormField label="New low" prefix="$" inputMode="numeric" value={low} onChange={setLow} />
            <FormField label="New high" prefix="$" inputMode="numeric" value={high} onChange={setHigh} />
            <div className={styles.formActions}>
              <Button
                size="sm"
                loading={busy}
                onClick={() => patch({ price_low: Math.round(parseAmount(low) || 0), price_high: Math.round(parseAmount(high) || 0) })}
              >
                Update range and re-check
              </Button>
            </div>
          </div>
        </div>
      )}

      {project.bid_count > 0 && (
        <div className={styles.section}>
          <button type="button" className={styles.textButton} onClick={() => setShowBids((v) => !v)}>
            {showBids ? "Hide bids" : `View ${plural(project.bid_count, "bid")}`}
          </button>
          {showBids && <PackageBids project={project} onAwarded={onChanged} />}
        </div>
      )}

      <footer className={styles.cardFoot}>
        <span>Posted {timeAgo(project.created_at)}</span>
        {project.status === "open" && (
          <button type="button" className={styles.textButton} onClick={() => patch({ status: "closed" })} disabled={busy}>
            Close package
          </button>
        )}
        {project.status === "closed" && (
          <button type="button" className={styles.textButton} onClick={() => patch({ status: "open" })} disabled={busy}>
            Re-open package
          </button>
        )}
      </footer>
    </article>
  );
}

function MyPackages({ mine }) {
  const location = useLocation();
  const flash = location.state?.flash;
  const packages = (mine.data || []).filter((p) => p.kind === "trade_package");

  return (
    <>
      <PageHeader
        title="My packages"
        sub="Trade packages you've posted. Compare bids side by side and award the job."
        action={
          <Button to="/app/contractor/post" size="sm" arrow>
            Post a package
          </Button>
        }
      />
      {flash && <Notice tone={flash.tone}>{flash.text}</Notice>}
      {mine.loading && !mine.data && <Loading />}
      {mine.error && <Notice tone="error">{mine.error.message}</Notice>}
      {mine.data && packages.length === 0 && (
        <EmptyState
          title="No packages yet"
          body="Post your first trade package. It's free, and only verified subs can bid."
          action={
            <Button to="/app/contractor/post" arrow>
              Post a package
            </Button>
          }
        />
      )}
      <div className={styles.list}>
        {packages.map((project) => (
          <PackageCard key={`${project.id}-${project.status}-${project.price_low}`} project={project} onChanged={mine.reload} />
        ))}
      </div>
    </>
  );
}

/* -------------------------------------------------------------------- My bids */

function MyBids() {
  const bids = useApi("/api/bids");
  return (
    <>
      <PageHeader title="My bids" sub="Every bid you've placed, and where it stands." />
      {bids.loading && !bids.data && <Loading />}
      {bids.error && <Notice tone="error">{bids.error.message}</Notice>}
      {bids.data?.length === 0 && (
        <EmptyState
          title="No bids yet"
          body="Find a package on the bid board and place your first bid."
          action={
            <Button to="/app/contractor" arrow>
              Find work
            </Button>
          }
        />
      )}
      {bids.data?.length > 0 && (
        <div className={styles.rows}>
          {bids.data.map((bid) => (
            <div key={bid.id} className={styles.row}>
              <div>
                <p className={styles.rowTitle}>{bid.project.title}</p>
                <p className={styles.rowMeta}>
                  {bid.project.trade_label} · {bid.project.town} · Posted by {bid.project.owner_company}
                  {bid.project.owner_is_sample ? " (sample)" : ""} · Range {moneyRange(bid.project.price_low, bid.project.price_high)}
                </p>
              </div>
              <div>
                <p className={styles.rowAmount}>{money(bid.amount)}</p>
                <p className={styles.rowMeta}>{bid.fee ? `Fee ${money(bid.fee)}` : "No fee"}</p>
              </div>
              <div className={styles.rowActions}>
                <StatusPill tone={BID_STATUS[bid.status]?.[0]}>{BID_STATUS[bid.status]?.[1]}</StatusPill>
              </div>
            </div>
          ))}
        </div>
      )}
    </>
  );
}

/* ------------------------------------------------------------ Homeowner leads */

function LeadCard({ initial, onChanged }) {
  const { refresh } = useAuth();
  const [project, setProject] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function interested() {
    setBusy(true);
    setError("");
    try {
      const updated = await api(`/api/projects/${project.id}/match/interest`, {
        method: "POST",
        body: { expected_fee: project.homeowner_lead_fee },
      });
      setProject(updated);
      onChanged();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function payForLead() {
    setBusy(true);
    setError("");
    try {
      setProject(await api(`/api/projects/${project.id}/match/pay`, { method: "POST" }));
      await refresh();
      onChanged();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const contact = project.homeowner_contact;
  const needsCredit = /add credit/i.test(error);
  const leadFee = project.homeowner_lead_fee;
  return (
    <article className={styles.card}>
      <div className={styles.cardHead}>
        <div>
          <span className={styles.tradeChip}>{project.project_label}</span>
          <h2 className={styles.cardTitle}>{project.title}</h2>
          <p className={styles.meta}>
            {[
              project.town,
              project.budget_low != null || project.budget_high != null ? `Budget ${moneyRange(project.budget_low, project.budget_high)}` : null,
              project.timeline,
            ]
              .filter(Boolean)
              .join(" · ")}
          </p>
          {project.description && <p className={styles.desc}>{project.description}</p>}
        </div>
        {project.my_match_status === "chosen" ? (
          <StatusPill tone="success">You've been chosen</StatusPill>
        ) : project.my_match_status === "interested" ? (
          <StatusPill tone="muted">Interest sent</StatusPill>
        ) : (
          <StatusPill tone="accent">New lead</StatusPill>
        )}
      </div>

      {error && (
        <Notice tone="error" className={styles.section}>
          {error}
          {needsCredit && (
            <>
              {" "}
              <Link to="/app/contractor/plan" className="link-accent">
                Add bid credit
              </Link>
            </>
          )}
        </Notice>
      )}

      {project.my_match_status === "invited" && (
        <div className={styles.jobActions}>
          <Button size="sm" onClick={interested} loading={busy} disabled={leadFee == null}>
            I'm interested
          </Button>
          <span className={styles.fee}>
            {leadFee == null
              ? "Lead pricing is not available yet."
              : leadFee > 0
                ? `Showing interest is free. If chosen, the ${money(leadFee)} lead fee is paid from your credit.`
                : "Showing interest is free. There is currently no lead fee."}
          </span>
        </div>
      )}
      {project.my_match_status === "interested" && (
        <p className={styles.myBid}>
          The homeowner can see your profile now. If they choose you, {leadFee > 0 ? `the ${money(leadFee)} fee is due before` : ""} their contact details appear here.
        </p>
      )}
      {project.my_match_status === "chosen" && !contact && leadFee > 0 && (
        <div className={styles.jobActions}>
          <Button size="sm" onClick={payForLead} loading={busy}>Pay {money(leadFee)} to see contact details</Button>
          <Link to="/app/contractor/plan" className="link-accent">Add credit</Link>
        </div>
      )}
      {contact && (
        <div className={styles.section}>
          <Notice tone="success">
            <strong>{contact.name}</strong> chose you. Reach out within a day.
            <span className={styles.contact}>
              {contact.phone && (
                <a href={`tel:${contact.phone}`}>
                  <Phone size={14} aria-hidden="true" /> {contact.phone}
                </a>
              )}
              <a href={`mailto:${contact.email}`}>
                <Mail size={14} aria-hidden="true" /> {contact.email}
              </a>
            </span>
          </Notice>
        </div>
      )}
      <footer className={styles.cardFoot}>
        <span>Posted {timeAgo(project.created_at)}</span>
        <span>
          {project.interested_count} interested · {project.chosen_count} of 3 chosen
        </span>
      </footer>
    </article>
  );
}

function Leads({ leads, onChanged }) {
  const { user } = useAuth();
  return (
    <>
      <PageHeader
        title="Homeowner leads"
        sub="Projects matched to your work and service area. Showing interest is free, and every lead goes to three contractors at most."
      />
      {user.trade !== "general" && (
        <Notice tone="info">
          Homeowner leads go to general contractors and renovators. Your account is set up for{" "}
          {TRADES.find((t) => t.value === user.trade)?.label || "a trade"}; you'll find your work on the bid board.
        </Notice>
      )}
      {leads.loading && !leads.data && <Loading />}
      {leads.error && <Notice tone="error">{leads.error.message}</Notice>}
      {leads.data?.length === 0 && (
        <EmptyState
          title="No leads right now"
          body="When a homeowner in your service area posts the kind of work you do, it shows up here."
          action={
            <Button to="/app/contractor/plan" variant="ghost">
              Check your service profile
            </Button>
          }
        />
      )}
      <div className={styles.list}>
        {(leads.data || []).map((project) => (
          <LeadCard key={project.id} initial={project} onChanged={onChanged} />
        ))}
      </div>
    </>
  );
}

/* ------------------------------------------------------------- Plan & profile */

function PlanProfile() {
  const { user, setUser } = useAuth();
  const [form, setForm] = useState({
    company: user.company || "",
    phone: user.phone || "",
    town: user.town || "",
    years_in_business: user.years_in_business ?? "",
    reply_time: user.reply_time || "",
    specialties: user.specialties || [],
    service_area: (user.service_area || []).join(", "),
  });
  const [busy, setBusy] = useState(null);
  const [notice, setNotice] = useState(null);

  const set = (name) => (value) => setForm((prev) => ({ ...prev, [name]: value }));

  async function save(body, key, text) {
    setBusy(key);
    setNotice(null);
    try {
      const updated = await api("/api/auth/me", { method: "PATCH", body });
      setUser(updated);
      setNotice({ tone: "success", text });
    } catch (err) {
      setNotice({ tone: "error", text: err.message });
    } finally {
      setBusy(null);
    }
  }

  function saveProfile(event) {
    event.preventDefault();
    const years = form.years_in_business === "" ? null : Number(form.years_in_business);
    save(
      {
        company: form.company,
        phone: form.phone,
        town: form.town,
        years_in_business: Number.isFinite(years) ? years : null,
        reply_time: form.reply_time,
        specialties: form.specialties,
        service_area: form.service_area
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
      },
      "profile",
      "Profile saved.",
    );
  }

  return (
    <>
      <PageHeader title="Plan & profile" sub="Your bidding plan, bid credit, and the profile homeowners and general contractors see." />
      <BillingPanel />

      <div className={styles.section}>
        <h2 className={styles.sectionTitle}>Profile</h2>
        <form className={styles.formCard} onSubmit={saveProfile} noValidate>
          <div className={styles.formGrid}>
            <FormField label="Company" value={form.company} onChange={set("company")} />
            <FormField label="Phone" type="tel" value={form.phone} onChange={set("phone")} />
            <FormField label="Based in" type="select" options={TOWNS} value={form.town} onChange={set("town")} />
            <FormField label="Years in business" type="number" min={0} value={form.years_in_business} onChange={set("years_in_business")} />
            <FormField label="Typical reply time" placeholder="e.g. ~2 hrs" value={form.reply_time} onChange={set("reply_time")} />
            <FormField
              label="Service area"
              placeholder="Barrie, Innisfil, Springwater"
              value={form.service_area}
              onChange={set("service_area")}
              hint="Towns, separated by commas."
            />
            {user.trade === "general" && (
              <FormField
                label="Project types you take on"
                type="checkboxes"
                options={PROJECT_TYPES}
                value={form.specialties}
                onChange={set("specialties")}
                span={2}
              />
            )}
          </div>
          {notice && (
            <Notice tone={notice.tone} className={styles.formNotice}>
              {notice.text}
            </Notice>
          )}
          <div className={styles.formActions}>
            <Button type="submit" loading={busy === "profile"}>
              Save profile
            </Button>
            <span className={styles.formNote}>
              Verification badges are added by HomeLynk after we check your documents.
            </span>
          </div>
        </form>
      </div>

      <div className={styles.section}>
        <h2 className={styles.sectionTitle}>Verification</h2>
        <div className={styles.formCard}>
          {(user.badges || []).length ? (
            <BadgeList badges={user.badges} />
          ) : (
            <p className={styles.formNote}>No badges yet.</p>
          )}
          <p className={styles.formNote} style={{ marginTop: 12 }}>
            To get verified, reply to your HomeLynk welcome email with your certificate of insurance, WSIB clearance and any trade licence.
            {user.insurance_expires_on && ` Insurance on file until ${user.insurance_expires_on}.`}
            {user.wsib_expires_on && ` WSIB clearance on file until ${user.wsib_expires_on}.`}
            {user.licence_expires_on && ` Licence on file until ${user.licence_expires_on}.`} Document badges are hidden
            when the recorded expiry date has passed.
          </p>
        </div>
      </div>

      <NotificationSettings />
    </>
  );
}

/* --------------------------------------------------------------------- Shell */

export default function ContractorDashboard() {
  const board = useApi("/api/projects?scope=board");
  const leads = useApi("/api/projects?scope=leads");
  const mine = useApi("/api/projects?scope=mine");

  const openJobs = (board.data || []).filter((p) => !p.my_bid).length;
  const newLeads = (leads.data || []).filter((p) => p.my_match_status === "invited").length;

  const tabs = [
    { to: "/app/contractor", label: "Find work", count: openJobs, end: true },
    { to: "/app/contractor/post", label: "Post a package" },
    { to: "/app/contractor/packages", label: "My packages" },
    { to: "/app/contractor/bids", label: "My bids" },
    { to: "/app/contractor/leads", label: "Homeowner leads", count: newLeads },
    { to: "/app/contractor/plan", label: "Plan & profile" },
  ];

  return (
    <AppShell tabs={tabs}>
      <Routes>
        <Route index element={<FindWork board={board} onChanged={board.reload} />} />
        <Route path="post" element={<PostPackage onPosted={mine.reload} />} />
        <Route path="packages" element={<MyPackages mine={mine} />} />
        <Route path="bids" element={<MyBids />} />
        <Route path="leads" element={<Leads leads={leads} onChanged={leads.reload} />} />
        <Route path="plan" element={<PlanProfile />} />
        <Route path="*" element={<Navigate to="/app/contractor" replace />} />
      </Routes>
    </AppShell>
  );
}
