import { Download, Mail, Phone } from "lucide-react";
import { useState } from "react";
import { Link, Navigate, Route, Routes, useSearchParams } from "react-router-dom";
import Button from "../../components/Button.jsx";
import FormField from "../../components/FormField.jsx";
import AppShell from "../../components/layouts/AppShell.jsx";
import { API_BASE, api } from "../../lib/api.js";
import { ROLE_LABEL, useAuth } from "../../lib/auth.jsx";
import cx from "../../lib/cx.js";
import { cents, money, moneyRange, number, plural, shortDate, timeAgo } from "../../lib/format.js";
import { useApi } from "../../lib/hooks.js";
import { BADGE_LABEL, PROJECT_TYPE_LABEL } from "../../lib/options.js";
import AdminChecks from "./AdminChecks.jsx";
import { PaymentStatus } from "./Billing.jsx";
import styles from "./Dashboard.module.css";
import { BadgeList, EmptyState, Loading, Notice, PageHeader, StatusPill } from "./parts.jsx";

const BADGE_OPTIONS = Object.entries(BADGE_LABEL).map(([value, label]) => ({ value, label }));
const ROLE_OPTIONS = Object.entries(ROLE_LABEL).map(([value, label]) => ({ value, label }));

const LEAD_KIND = {
  early_access: "Early access",
  financing: "Financing",
  pm_consultation: "PM consultation",
  bidding_early_access: "Bidding early access",
  supplier_inquiry: "Supplier inquiry",
  contact: "Contact request",
};
const LEAD_KIND_OPTIONS = Object.entries(LEAD_KIND).map(([value, label]) => ({ value, label }));

const PACKAGE_STATUS = {
  held: ["accent", "Held for review"],
  open: ["success", "Live"],
  awarded: ["dark", "Awarded"],
  closed: ["muted", "Closed"],
};

const MESSAGE_STATUS = {
  queued: ["muted", "Queued"],
  sent: ["success", "Sent"],
  failed: ["accent", "Failed"],
  skipped: ["muted", "Skipped"],
};

function Pill({ map, value }) {
  const [tone, label] = map[value] || ["muted", value];
  return <StatusPill tone={tone}>{label}</StatusPill>;
}

function DataState({ query, empty, children }) {
  if (query.loading && !query.data) return <Loading />;
  if (query.error) return <Notice tone="error">{query.error.message}</Notice>;
  if (query.data && query.data.length === 0) return <EmptyState title={empty} />;
  return query.data ? children : null;
}

/* ------------------------------------------------------------------ Overview */

function Stat({ value, label, to, linkText, warn }) {
  return (
    <div className={cx(styles.stat, warn && styles.statWarn)}>
      <p className={styles.statValue}>{value}</p>
      <p className={styles.statLabel}>{label}</p>
      {to && (
        <Link to={to} className={styles.statLink}>
          {linkText}
        </Link>
      )}
    </div>
  );
}

function Overview({ summary }) {
  return (
    <>
      <PageHeader eyebrow="Admin" title="Overview" sub="What needs a person today, and how the marketplace is doing." />
      {summary.loading && !summary.data && <Loading />}
      {summary.error && <Notice tone="error">{summary.error.message}</Notice>}
      {summary.data && (
        <>
          <h2 className={styles.sectionTitle}>Needs attention</h2>
          <div className={styles.stats}>
            <Stat
              value={number(summary.data.held_packages)}
              label="Trade packages held for review"
              to="/app/admin/packages"
              linkText="Review packages"
              warn={summary.data.held_packages > 0}
            />
            <Stat
              value={number(summary.data.unverified_contractors)}
              label="Contractors without business + insurance badges"
              to="/app/admin/users?role=contractor"
              linkText="Verify contractors"
              warn={summary.data.unverified_contractors > 0}
            />
            <Stat
              value={number(summary.data.failed_notifications)}
              label="Emails or texts that failed to send"
              to="/app/admin/messages?status=failed"
              linkText="Retry messages"
              warn={summary.data.failed_notifications > 0}
            />
            <Stat
              value={number(summary.data.leads_last_7_days)}
              label="Form submissions in the last 7 days"
              to="/app/admin/leads"
              linkText="Review leads"
            />
          </div>

          <h2 className={cx(styles.sectionTitle, styles.section)}>Marketplace</h2>
          <div className={styles.stats}>
            <Stat value={number(summary.data.users.homeowner)} label="Homeowners" />
            <Stat value={number(summary.data.users.contractor)} label="Contractors" />
            <Stat value={number(summary.data.users.supplier)} label="Suppliers" />
            <Stat value={number(summary.data.open_projects)} label="Open homeowner projects" />
            <Stat value={number(summary.data.open_packages)} label="Live trade packages" />
            <Stat
              value={cents(summary.data.revenue_cents_30_days)}
              label="Paid in the last 30 days (before tax)"
              to="/app/admin/payments"
              linkText="See payments"
            />
          </div>
        </>
      )}
    </>
  );
}

/* --------------------------------------------------------------------- Users */

function UserCard({ initial, me }) {
  const [user, setUser] = useState(initial);
  const [open, setOpen] = useState(false);
  const [verify, setVerify] = useState({
    badges: initial.badges,
    insurance_expires_on: initial.insurance_expires_on || "",
    wsib_expires_on: initial.wsib_expires_on || "",
    licence_expires_on: initial.licence_expires_on || "",
  });
  const [credit, setCredit] = useState({ amount: "", note: "" });
  const [busy, setBusy] = useState(null);
  const [notice, setNotice] = useState(null);

  async function run(key, fn, success) {
    setBusy(key);
    setNotice(null);
    try {
      const updated = await fn();
      setUser(updated);
      setVerify({
        badges: updated.badges,
        insurance_expires_on: updated.insurance_expires_on || "",
        wsib_expires_on: updated.wsib_expires_on || "",
        licence_expires_on: updated.licence_expires_on || "",
      });
      setNotice({ tone: "success", text: success });
      return true;
    } catch (err) {
      setNotice({ tone: "error", text: err.message });
      return false;
    } finally {
      setBusy(null);
    }
  }

  function saveVerification(event) {
    event.preventDefault();
    run(
      "verify",
      () =>
        api(`/api/admin/users/${user.id}`, {
          method: "PATCH",
          body: {
            badges: verify.badges,
            insurance_expires_on: verify.insurance_expires_on || null,
            wsib_expires_on: verify.wsib_expires_on || null,
            licence_expires_on: verify.licence_expires_on || null,
          },
        }),
      "Verification saved. The contractor is emailed about new badges.",
    );
  }

  function adjustCredit(event) {
    event.preventDefault();
    const amount = Number(credit.amount);
    if (!Number.isInteger(amount) || amount === 0) {
      setNotice({ tone: "error", text: "Enter a whole-dollar amount, like 25 or -25." });
      return;
    }
    if (credit.note.trim().length < 3) {
      setNotice({ tone: "error", text: "Add a short note saying why." });
      return;
    }
    run(
      "credit",
      () => api(`/api/admin/users/${user.id}/credits`, { method: "POST", body: { amount, note: credit.note.trim() } }),
      `Bid credit ${amount > 0 ? "added" : "removed"}.`,
    ).then((ok) => ok && setCredit({ amount: "", note: "" }));
  }

  function toggleActive() {
    const next = !user.is_active;
    const text = next
      ? `Turn ${user.email} back on? They can log in again.`
      : `Turn off ${user.email}? They're signed out everywhere and can't log in until you turn the account back on.`;
    if (!window.confirm(text)) return;
    run(
      "active",
      () => api(`/api/admin/users/${user.id}`, { method: "PATCH", body: { is_active: next } }),
      next ? "Account turned on." : "Account turned off and signed out.",
    );
  }

  const lapsed = user.badges.filter((b) => !user.active_badges.includes(b));
  const contractor = user.role === "contractor";

  return (
    <article className={styles.card}>
      <div className={styles.cardHead}>
        <div>
          <div className={styles.adminUserHead}>
            <h2 className={styles.cardTitle}>{user.company || user.name}</h2>
            <StatusPill tone="muted">{ROLE_LABEL[user.role] || user.role}</StatusPill>
            {!user.is_active && <StatusPill tone="accent">Turned off</StatusPill>}
            {user.is_sample && <StatusPill tone="muted">Sample</StatusPill>}
            {contractor && user.plan === "pro" && <StatusPill tone="dark">Pro Bidder</StatusPill>}
          </div>
          <p className={styles.meta}>
            {[user.company ? user.name : null, user.email, user.town, user.trade ? `trade: ${user.trade}` : null]
              .filter(Boolean)
              .join(" · ")}
          </p>
          {contractor && <BadgeList badges={user.active_badges} />}
          {lapsed.length > 0 && (
            <p className={styles.meta}>
              Hidden because a document expired or has no expiry date: {lapsed.map((b) => BADGE_LABEL[b] || b).join(", ")}
            </p>
          )}
        </div>
        <div className={styles.rowActions}>
          {contractor && <span className={styles.fee}>Credit {money(user.credit_balance)}</span>}
          <Button size="sm" variant="ghost" onClick={() => setOpen((v) => !v)} aria-expanded={open}>
            {open ? "Done" : "Manage"}
          </Button>
        </div>
      </div>

      {notice && (
        <Notice tone={notice.tone} className={styles.formNotice}>
          {notice.text}
        </Notice>
      )}

      {open && (
        <div className={cx(styles.adminUser, styles.formNotice)}>
          {contractor ? (
            <form className={styles.adminControls} onSubmit={saveVerification} noValidate>
              <FormField
                label="Verification badges"
                type="checkboxes"
                options={BADGE_OPTIONS}
                value={verify.badges}
                onChange={(badges) => setVerify((v) => ({ ...v, badges }))}
              />
              <div className={styles.inline}>
                <FormField
                  label="Insurance valid until"
                  type="date"
                  value={verify.insurance_expires_on}
                  onChange={(value) => setVerify((v) => ({ ...v, insurance_expires_on: value }))}
                />
                <FormField
                  label="WSIB clearance valid until"
                  type="date"
                  value={verify.wsib_expires_on}
                  onChange={(value) => setVerify((v) => ({ ...v, wsib_expires_on: value }))}
                />
                <FormField
                  label="Licence valid until"
                  type="date"
                  value={verify.licence_expires_on}
                  onChange={(value) => setVerify((v) => ({ ...v, licence_expires_on: value }))}
                />
              </div>
              <div>
                <Button type="submit" size="sm" loading={busy === "verify"}>
                  Save verification
                </Button>
              </div>
            </form>
          ) : (
            <p className={styles.formNote}>Only contractors carry verification badges and bid credit.</p>
          )}

          <div className={styles.adminControls}>
            {contractor && (
              <form className={styles.inline} onSubmit={adjustCredit} noValidate>
                <FormField
                  label="Adjust bid credit ($)"
                  type="number"
                  step={1}
                  placeholder="25 or -25"
                  value={credit.amount}
                  onChange={(amount) => setCredit((c) => ({ ...c, amount }))}
                />
                <FormField
                  label="Reason"
                  placeholder="Goodwill credit"
                  value={credit.note}
                  onChange={(note) => setCredit((c) => ({ ...c, note }))}
                />
                <Button type="submit" size="sm" variant="ghost" loading={busy === "credit"}>
                  Apply
                </Button>
              </form>
            )}
            <p className={styles.formNote}>
              Joined {shortDate(user.created_at)}. Last login {user.last_login_at ? timeAgo(user.last_login_at) : "never"}.
            </p>
            {user.id !== me.id && (
              <div>
                <Button size="sm" variant={user.is_active ? "ghost" : "primary"} loading={busy === "active"} onClick={toggleActive}>
                  {user.is_active ? "Turn off account" : "Turn account back on"}
                </Button>
              </div>
            )}
          </div>
        </div>
      )}
    </article>
  );
}

function AddStaff({ onAdded }) {
  const [form, setForm] = useState({ name: "", email: "", role: "pm", password: "" });
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null);
  const set = (name) => (value) => setForm((prev) => ({ ...prev, [name]: value }));

  async function submit(event) {
    event.preventDefault();
    if (form.password.length < 12) {
      setNotice({ tone: "error", text: "Staff passwords need at least 12 characters." });
      return;
    }
    setBusy(true);
    setNotice(null);
    try {
      const created = await api("/api/admin/users", { method: "POST", body: { ...form, email: form.email.trim() } });
      setForm({ name: "", email: "", role: "pm", password: "" });
      setNotice({ tone: "success", text: `${created.email} can now log in as ${ROLE_LABEL[created.role].toLowerCase()}.` });
      onAdded();
    } catch (err) {
      setNotice({ tone: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={styles.section}>
      <h2 className={styles.sectionTitle}>Add a staff account</h2>
      <form className={styles.formCard} onSubmit={submit} noValidate>
        <div className={styles.formGrid}>
          <FormField label="Name" value={form.name} onChange={set("name")} autoComplete="off" />
          <FormField label="Email" type="email" value={form.email} onChange={set("email")} autoComplete="off" />
          <FormField
            label="Role"
            type="select"
            options={[
              { value: "pm", label: "Project manager (sees consultation requests)" },
              { value: "admin", label: "Admin (full console)" },
            ]}
            value={form.role}
            onChange={set("role")}
            placeholder={false}
          />
          <FormField
            label="Temporary password"
            type="password"
            value={form.password}
            onChange={set("password")}
            autoComplete="new-password"
            hint="At least 12 characters. Ask them to change it with “Forgot password?”."
          />
        </div>
        {notice && (
          <Notice tone={notice.tone} className={styles.formNotice}>
            {notice.text}
          </Notice>
        )}
        <div className={styles.formActions}>
          <Button type="submit" loading={busy}>
            Add staff account
          </Button>
          <span className={styles.formNote}>Public sign-up only creates homeowner, contractor and supplier accounts.</span>
        </div>
      </form>
    </div>
  );
}

function Users() {
  const { user: me } = useAuth();
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState(params.get("q") || "");
  const role = params.get("role") || "";
  const q = params.get("q") || "";
  const query = new URLSearchParams();
  if (role) query.set("role", role);
  if (q) query.set("q", q);
  const users = useApi(`/api/admin/users?${query}`);

  function update(next) {
    const merged = new URLSearchParams(params);
    Object.entries(next).forEach(([key, value]) => (value ? merged.set(key, value) : merged.delete(key)));
    setParams(merged, { replace: true });
  }

  return (
    <>
      <PageHeader
        eyebrow="Admin"
        title="Users & verification"
        sub="Check documents, set badges and expiry dates, adjust bid credit, or turn an account off."
      />
      <form
        className={styles.toolbar}
        onSubmit={(event) => {
          event.preventDefault();
          update({ q: search.trim() });
        }}
      >
        <div className={styles.filters}>
          <FormField
            label="Search name, company or email"
            value={search}
            onChange={setSearch}
            className={styles.searchInput}
          />
          <FormField
            label="Role"
            type="select"
            options={ROLE_OPTIONS}
            value={role}
            onChange={(value) => update({ role: value })}
            placeholder="All roles"
            className={styles.toolbarField}
          />
          <Button type="submit" size="sm" variant="ghost">
            Search
          </Button>
        </div>
        {users.data && <span className={styles.fee}>{plural(users.data.length, "account")}</span>}
      </form>
      <DataState query={users} empty="No accounts match.">
        <div className={styles.list}>
          {(users.data || []).map((u) => (
            <UserCard key={`${u.id}-${u.badges.join()}-${u.is_active}`} initial={u} me={me} />
          ))}
        </div>
      </DataState>
      <AddStaff onAdded={users.reload} />
    </>
  );
}

/* ------------------------------------------------------------------ Packages */

function PackageRow({ initial, onChanged }) {
  const [pkg, setPkg] = useState(initial);
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState("");

  async function act(action) {
    const text =
      action === "approve"
        ? "Put this package back on the bid board?"
        : action === "confirm-low-price"
          ? "Confirm the price issue and return eligible bid fees as credit? The package will stay on hold."
          : "Close this package? It comes off the bid board and can't take bids.";
    if (!window.confirm(text)) return;
    setBusy(action);
    setError("");
    try {
      setPkg(await api(`/api/admin/packages/${pkg.id}/${action}`, { method: "POST" }));
      onChanged();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(null);
    }
  }

  return (
    <article className={styles.card}>
      <div className={styles.job}>
        <div>
          {pkg.trade_label && <span className={styles.tradeChip}>{pkg.trade_label}</span>}
          <h2 className={styles.cardTitle}>{pkg.title}</h2>
          <p className={styles.meta}>
            {[
              pkg.town,
              pkg.size_sqft ? `${number(pkg.size_sqft)} sq ft` : null,
              `Posted by ${pkg.owner_company || pkg.owner_email}`,
              plural(pkg.bid_count, "bid"),
              plural(pkg.flag_count, "flag"),
            ]
              .filter(Boolean)
              .join(" · ")}
          </p>
          {pkg.price_check_note && <p className={styles.desc}>Price check: {pkg.price_check_note}</p>}
        </div>
        <div className={styles.jobSide}>
          <p className={styles.amount}>{moneyRange(pkg.price_low, pkg.price_high)}</p>
          <Pill map={PACKAGE_STATUS} value={pkg.status} />
        </div>
      </div>
      {error && (
        <Notice tone="error" className={styles.formNotice}>
          {error}
        </Notice>
      )}
      <div className={styles.jobActions}>
        {pkg.status === "held" && (
          <Button size="sm" loading={busy === "approve"} onClick={() => act("approve")}>
            Approve and re-list
          </Button>
        )}
        {pkg.status === "held" && pkg.flag_count > 0 && (
          <Button size="sm" variant="outline-accent" loading={busy === "confirm-low-price"} onClick={() => act("confirm-low-price")}>
            Confirm low price &amp; credit bids
          </Button>
        )}
        {(pkg.status === "held" || pkg.status === "open") && (
          <Button size="sm" variant="ghost" loading={busy === "close"} onClick={() => act("close")}>
            Close package
          </Button>
        )}
        <span className={styles.fee}>
          Posted {timeAgo(pkg.created_at)} · {pkg.owner_email}
        </span>
      </div>
    </article>
  );
}

function Packages({ onChanged }) {
  const [status, setStatus] = useState("held");
  const packages = useApi(`/api/admin/packages?status=${status}`);
  return (
    <>
      <PageHeader
        eyebrow="Admin"
        title="Trade packages"
        sub="Review held packages. When a flagged price issue is confirmed, return eligible bid fees as credit."
      />
      <div className={styles.toolbar}>
        <FormField
          label="Status"
          type="select"
          options={[
            { value: "held", label: "Held for review" },
            { value: "open", label: "Live" },
            { value: "awarded", label: "Awarded" },
            { value: "closed", label: "Closed" },
            { value: "all", label: "All" },
          ]}
          value={status}
          onChange={setStatus}
          placeholder={false}
          className={styles.toolbarField}
        />
        {packages.data && <span className={styles.fee}>{plural(packages.data.length, "package")}</span>}
      </div>
      <DataState query={packages} empty={status === "held" ? "Nothing held for review." : "No packages."}>
        <div className={styles.list}>
          {(packages.data || []).map((pkg) => (
            <PackageRow
              key={`${pkg.id}-${pkg.status}`}
              initial={pkg}
              onChanged={() => {
                packages.reload();
                onChanged();
              }}
            />
          ))}
        </div>
      </DataState>
    </>
  );
}

/* --------------------------------------------------------------------- Leads */

function leadSummary(lead) {
  return Object.entries(lead.details || {})
    .filter(([key, value]) => key !== "notes" && value !== null && value !== "" && value !== false)
    .map(([key, value]) => {
      const label = key.replace(/_/g, " ");
      if (key === "project_type") return PROJECT_TYPE_LABEL[value] || value;
      if (Array.isArray(value)) return `${label}: ${value.join(", ")}`;
      if (value === true) return label;
      return `${label}: ${value}`;
    })
    .join(" · ");
}

function marketingConsentLabel(lead) {
  if (!lead.marketing_consent_at || !lead.marketing_consent_version) return "Consent details unavailable";
  if (lead.marketing_consent_version.startsWith("early_access-")) return "Opted in to launch and early access";
  if (lead.marketing_consent_version.startsWith("bidding_early_access-")) return "Opted in to bidding updates";
  return "Opted in to updates";
}

function Leads() {
  const [kind, setKind] = useState("");
  const leads = useApi(`/api/admin/leads${kind ? `?kind=${kind}` : ""}`);
  const csv = `${API_BASE}/api/admin/leads.csv${kind ? `?kind=${kind}` : ""}`;
  return (
    <>
      <PageHeader
        eyebrow="Admin"
        title="Leads"
        sub="Every form on the public site: early access, financing, project manager consultations, bidding and supplier enquiries."
        action={
          <Button href={csv} size="sm" variant="ghost" download>
            <Download size={14} aria-hidden="true" /> Download CSV
          </Button>
        }
      />
      <div className={styles.toolbar}>
        <FormField
          label="Form"
          type="select"
          options={LEAD_KIND_OPTIONS}
          value={kind}
          onChange={setKind}
          placeholder="All forms"
          className={styles.toolbarField}
        />
        {leads.data && <span className={styles.fee}>{plural(leads.data.length, "lead")}</span>}
      </div>
      <DataState query={leads} empty="No leads yet.">
        <div className={styles.list}>
          {(leads.data || []).map((lead) => (
            <article key={lead.id} className={styles.card}>
              <div className={styles.cardHead}>
                <div>
                  <div className={styles.adminUserHead}>
                    <h2 className={styles.cardTitle}>{lead.name}</h2>
                    <StatusPill tone="muted">{LEAD_KIND[lead.kind] || lead.kind}</StatusPill>
                    {lead.marketing_unsubscribed_at ? (
                      <StatusPill tone="muted">Unsubscribed from marketing</StatusPill>
                    ) : lead.marketing_opt_in ? (
                      <StatusPill tone={lead.marketing_consent_at && lead.marketing_consent_version ? "success" : "muted"}>
                        {marketingConsentLabel(lead)}
                      </StatusPill>
                    ) : null}
                  </div>
                  <p className={styles.meta}>{[lead.town, leadSummary(lead)].filter(Boolean).join(" · ")}</p>
                </div>
                <span className={styles.meta}>{timeAgo(lead.created_at)}</span>
              </div>
              {lead.details?.notes && <p className={styles.desc}>“{lead.details.notes}”</p>}
              <p className={styles.contact}>
                {lead.phone && (
                  <a href={`tel:${lead.phone}`}>
                    <Phone size={14} aria-hidden="true" /> {lead.phone}
                  </a>
                )}
                <a href={`mailto:${lead.email}`}>
                  <Mail size={14} aria-hidden="true" /> {lead.email}
                </a>
              </p>
            </article>
          ))}
        </div>
      </DataState>
    </>
  );
}

/* ------------------------------------------------------------------ Payments */

function Payments() {
  const payments = useApi("/api/admin/payments");
  return (
    <>
      <PageHeader eyebrow="Admin" title="Payments" sub="Bid credit top-ups and Pro Bidder subscriptions, newest first." />
      <DataState query={payments} empty="No payments yet.">
        <div className={styles.tableWrap}>
          <table className={cx(styles.table, styles.wideTable)}>
            <thead>
              <tr>
                <th>Date</th>
                <th>Account</th>
                <th>Description</th>
                <th>Provider</th>
                <th>Status</th>
                <th className={styles.num}>Subtotal</th>
                <th className={styles.num}>Tax</th>
              </tr>
            </thead>
            <tbody>
              {(payments.data || []).map((p) => (
                <tr key={p.id}>
                  <td>{shortDate(p.created_at)}</td>
                  <td>{p.user_email || "deleted account"}</td>
                  <td className={styles.wrapCell}>{p.description}</td>
                  <td className={styles.cellMuted}>{p.provider}</td>
                  <td>
                    <PaymentStatus status={p.status} />
                  </td>
                  <td className={styles.num}>{cents(p.amount_cents, p.currency)}</td>
                  <td className={styles.num}>{cents(p.tax_cents, p.currency)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </DataState>
    </>
  );
}

/* ------------------------------------------------------------------ Messages */

function MessageRow({ initial }) {
  const [message, setMessage] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function retry() {
    setBusy(true);
    setError("");
    try {
      setMessage(await api(`/api/admin/notifications/${message.id}/retry`, { method: "POST" }));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <tr>
      <td>{timeAgo(message.created_at)}</td>
      <td className={styles.cellMuted}>{message.channel === "sms" ? "Text" : "Email"}</td>
      <td>{message.to_address}</td>
      <td className={styles.wrapCell}>
        {message.subject}
        <div className={cx(styles.mono, styles.cellMuted)}>{message.event}</div>
      </td>
      <td>
        <Pill map={MESSAGE_STATUS} value={message.status} />
        {(message.error || error) && <div className={cx(styles.cellMuted, styles.wrapCell)}>{error || message.error}</div>}
      </td>
      <td className={styles.num}>{message.attempts}</td>
      <td>
        {(message.status === "failed" || message.status === "queued") && (
          <Button size="sm" variant="ghost" loading={busy} onClick={retry}>
            {message.status === "failed" ? "Retry" : "Send now"}
          </Button>
        )}
      </td>
    </tr>
  );
}

function Messages({ onChanged }) {
  const [params, setParams] = useSearchParams();
  const status = params.get("status") || "all";
  const messages = useApi(`/api/admin/notifications?status=${status}`);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null);

  async function flush() {
    setBusy(true);
    setNotice(null);
    try {
      const result = await api("/api/admin/notifications/send-queued", { method: "POST" });
      setNotice({ tone: "success", text: `Tried ${plural(result.attempted, "queued message")}.` });
      messages.reload();
      onChanged();
    } catch (err) {
      setNotice({ tone: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="Admin"
        title="Email & text outbox"
        sub="Every email and text HomeLynk sends. Failed messages keep their error so you can fix settings and retry."
        action={
          <Button size="sm" variant="ghost" loading={busy} onClick={flush}>
            Send queued messages
          </Button>
        }
      />
      {notice && <Notice tone={notice.tone}>{notice.text}</Notice>}
      <div className={styles.toolbar}>
        <FormField
          label="Status"
          type="select"
          options={[
            { value: "all", label: "All" },
            { value: "failed", label: "Failed" },
            { value: "queued", label: "Queued" },
            { value: "sent", label: "Sent" },
            { value: "skipped", label: "Skipped" },
          ]}
          value={status}
          onChange={(value) => setParams(value === "all" ? {} : { status: value }, { replace: true })}
          placeholder={false}
          className={styles.toolbarField}
        />
        {messages.data && <span className={styles.fee}>{plural(messages.data.length, "message")}</span>}
      </div>
      <DataState query={messages} empty="No messages.">
        <div className={styles.tableWrap}>
          <table className={cx(styles.table, styles.wideTable)}>
            <thead>
              <tr>
                <th>When</th>
                <th>Channel</th>
                <th>To</th>
                <th>Subject</th>
                <th>Status</th>
                <th className={styles.num}>Tries</th>
                <th aria-label="Actions" />
              </tr>
            </thead>
            <tbody>
              {(messages.data || []).map((m) => (
                <MessageRow key={`${m.id}-${m.status}`} initial={m} />
              ))}
            </tbody>
          </table>
        </div>
      </DataState>
    </>
  );
}

/* --------------------------------------------------------------------- Audit */

function describe(details) {
  return Object.entries(details || {})
    .filter(([, value]) => value !== null && value !== undefined && value !== "")
    .map(([key, value]) => `${key.replace(/_/g, " ")}: ${Array.isArray(value) ? value.join(", ") : value}`)
    .join(" · ");
}

function Audit() {
  const audit = useApi("/api/admin/audit");
  return (
    <>
      <PageHeader eyebrow="Admin" title="Audit log" sub="Who changed what: sign-ups, verification, credit, packages, payments and staff actions." />
      <DataState query={audit} empty="Nothing logged yet.">
        <div className={styles.tableWrap}>
          <table className={cx(styles.table, styles.wideTable)}>
            <thead>
              <tr>
                <th>When</th>
                <th>By</th>
                <th>Action</th>
                <th>Target</th>
                <th>Details</th>
              </tr>
            </thead>
            <tbody>
              {(audit.data || []).map((entry) => (
                <tr key={entry.id}>
                  <td>{timeAgo(entry.created_at)}</td>
                  <td>{entry.actor_email || "system"}</td>
                  <td className={styles.mono}>{entry.action}</td>
                  <td className={styles.cellMuted}>
                    {entry.target_type}
                    {entry.target_id ? ` #${entry.target_id}` : ""}
                  </td>
                  <td className={cx(styles.wrapCell, styles.cellMuted)}>{describe(entry.details)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </DataState>
    </>
  );
}

/* --------------------------------------------------------------------- Shell */

export default function AdminDashboard() {
  const summary = useApi("/api/admin/summary");
  const s = summary.data;
  const tabs = [
    { to: "/app/admin", label: "Overview", end: true },
    { to: "/app/admin/users", label: "Users & verification", count: s?.unverified_contractors },
    { to: "/app/admin/packages", label: "Held packages", count: s?.held_packages },
    { to: "/app/admin/leads", label: "Leads" },
    { to: "/app/admin/payments", label: "Payments" },
    { to: "/app/admin/messages", label: "Outbox", count: s?.failed_notifications },
    { to: "/app/admin/audit", label: "Audit log" },
    { to: "/app/admin/checks", label: "Launch checks" },
  ];

  return (
    <AppShell tabs={tabs}>
      <Routes>
        <Route index element={<Overview summary={summary} />} />
        <Route path="users" element={<Users />} />
        <Route path="packages" element={<Packages onChanged={summary.reload} />} />
        <Route path="leads" element={<Leads />} />
        <Route path="payments" element={<Payments />} />
        <Route path="messages" element={<Messages onChanged={summary.reload} />} />
        <Route path="audit" element={<Audit />} />
        <Route path="checks" element={<AdminChecks />} />
        <Route path="*" element={<Navigate to="/app/admin" replace />} />
      </Routes>
    </AppShell>
  );
}
