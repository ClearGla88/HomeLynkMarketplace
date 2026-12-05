import { Check, Mail, Phone } from "lucide-react";
import { useState } from "react";
import { Link, Navigate, Route, Routes, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import Button from "../../components/Button.jsx";
import FormField from "../../components/FormField.jsx";
import AppShell from "../../components/layouts/AppShell.jsx";
import { api } from "../../lib/api.js";
import { useAuth } from "../../lib/auth.jsx";
import cx from "../../lib/cx.js";
import { moneyRange, plural, timeAgo } from "../../lib/format.js";
import { useApi } from "../../lib/hooks.js";
import { BUDGET_RANGES, PROJECT_TYPES, TIMELINES, TOWNS } from "../../lib/options.js";
import styles from "./Dashboard.module.css";
import NotificationSettings from "./NotificationSettings.jsx";
import { BadgeList, Dots, EmptyState, Loading, Notice, PageHeader, StatusPill, contractorMeta } from "./parts.jsx";

const MAX_CHOSEN = 3;

function ContractorRow({ contractor, chosenCount, busy, onToggle }) {
  const chosen = contractor.match_status === "chosen";
  const full = !chosen && chosenCount >= MAX_CHOSEN;
  return (
    <li className={cx(styles.contractor, chosen && styles.contractorChosen)}>
      <span className={styles.avatar} aria-hidden="true">
        {contractor.initials}
      </span>
      <div>
        <p className={styles.contractorName}>
          {contractor.company || contractor.name}
          {chosen && (
            <StatusPill tone="accent">
              <Check size={12} strokeWidth={3} aria-hidden="true" /> Chosen
            </StatusPill>
          )}
        </p>
        <p className={styles.contractorMeta}>{contractorMeta(contractor)}</p>
        <BadgeList badges={contractor.badges} />
        {chosen && (contractor.phone || contractor.email) && (
          <p className={styles.contact}>
            {contractor.phone && (
              <a href={`tel:${contractor.phone}`}>
                <Phone size={14} aria-hidden="true" /> {contractor.phone}
              </a>
            )}
            {contractor.email && (
              <a href={`mailto:${contractor.email}`}>
                <Mail size={14} aria-hidden="true" /> {contractor.email}
              </a>
            )}
          </p>
        )}
      </div>
      <Button
        size="sm"
        variant={chosen ? "ghost" : "primary"}
        loading={busy}
        disabled={full}
        title={full ? "You've chosen three. Remove one to choose another." : undefined}
        onClick={() => onToggle(contractor)}
      >
        {chosen ? "Remove" : "Choose"}
      </Button>
    </li>
  );
}

function ProjectCard({ project, onChanged }) {
  const hasInterest = project.interested_count > 0;
  const matches = useApi(hasInterest && project.status === "open" ? `/api/projects/${project.id}/match` : null);
  const [summary, setSummary] = useState(null);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState("");
  const [closing, setClosing] = useState(false);
  const [matching, setMatching] = useState(false);
  const [matchMessage, setMatchMessage] = useState("");

  const data = summary || matches.data;
  const chosenCount = data?.chosen ?? project.chosen_count;
  const interested = data?.interested ?? project.interested_count;

  async function toggle(contractor) {
    const chosen = contractor.match_status === "chosen";
    setBusyId(contractor.id);
    setError("");
    try {
      const result = await api(`/api/projects/${project.id}/match/${contractor.id}/choose`, {
        method: chosen ? "DELETE" : "POST",
      });
      setSummary(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyId(null);
    }
  }

  async function setStatus(status) {
    setClosing(true);
    setError("");
    try {
      await api(`/api/projects/${project.id}`, { method: "PATCH", body: { status } });
      onChanged();
    } catch (err) {
      setError(err.message);
      setClosing(false);
    }
  }

  async function findMoreContractors() {
    setMatching(true);
    setError("");
    setMatchMessage("");
    const previousCount = (data?.invited ?? project.invited_count) + interested;
    try {
      const result = await api(`/api/projects/${project.id}/match`, { method: "POST" });
      setSummary(result);
      setMatchMessage(
        result.invited + result.interested > previousCount
          ? "More contractors have been invited. They'll appear here if they're interested."
          : "No additional matches found right now. Try again later.",
      );
      onChanged();
    } catch (err) {
      setError(err.message);
    } finally {
      setMatching(false);
    }
  }

  let pill = <StatusPill tone="accent">Matching contractors</StatusPill>;
  if (project.status === "closed") pill = <StatusPill tone="muted">Closed</StatusPill>;
  else if (chosenCount > 0) pill = <StatusPill tone="success">{chosenCount} of 3 chosen</StatusPill>;
  else if (interested > 0) pill = <StatusPill tone="accent">{plural(interested, "contractor")} interested</StatusPill>;

  const meta = [
    project.town,
    project.budget_low != null || project.budget_high != null ? `Budget ${moneyRange(project.budget_low, project.budget_high)}` : null,
    project.timeline,
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <article className={styles.card}>
      <header className={styles.cardHead}>
        <div>
          <h2 className={styles.cardTitle}>{project.title}</h2>
          <p className={styles.meta}>{meta}</p>
        </div>
        {pill}
      </header>

      {error && <Notice tone="error" className={styles.section}>{error}</Notice>}
      {matchMessage && <Notice className={styles.section}>{matchMessage}</Notice>}

      {project.status === "closed" ? (
        <div className={styles.waiting}>This project is closed. Contractors can't see it or show interest.</div>
      ) : !hasInterest ? (
        <div className={styles.waiting}>
          {project.invited_count > 0
            ? "We're matching your project with verified contractors. They'll show up here, and we'll email you, as soon as one is interested."
            : "No verified contractors cover this project type in your town yet. Try finding more contractors as they join."}
        </div>
      ) : (
        <>
          <div className={styles.chosenBar}>
            <Dots filled={chosenCount} /> {chosenCount} of 3 chosen
          </div>
          {matches.loading && !data && <Loading label="Loading contractors…" />}
          {matches.error && <Notice tone="error">{matches.error.message}</Notice>}
          <ul className={styles.contractors}>
            {(data?.contractors || []).map((contractor) => (
              <ContractorRow
                key={contractor.id}
                contractor={contractor}
                chosenCount={chosenCount}
                busy={busyId === contractor.id}
                onToggle={toggle}
              />
            ))}
          </ul>
        </>
      )}

      <footer className={styles.cardFoot}>
        <span>Posted {timeAgo(project.created_at)}</span>
        <div className={styles.rowActions}>
          {project.status === "open" && chosenCount < 3 && (
            <button type="button" className={styles.textButton} onClick={findMoreContractors} disabled={matching}>
              {matching ? "Checking…" : "Find more contractors"}
            </button>
          )}
          {project.status === "closed" ? (
            <button type="button" className={styles.textButton} onClick={() => setStatus("open")} disabled={closing}>
              Re-open project
            </button>
          ) : (
            <button type="button" className={styles.textButton} onClick={() => setStatus("closed")} disabled={closing}>
              Close project
            </button>
          )}
        </div>
      </footer>
    </article>
  );
}

function MyProjects({ projects }) {
  const location = useLocation();
  const flash = location.state?.flash;

  return (
    <>
      <PageHeader
        title="My projects"
        sub="Choose up to three contractors per project. Only they get your contact details."
        action={
          <Button to="/app/homeowner/new" size="sm" arrow>
            Post a new project
          </Button>
        }
      />
      {flash && <Notice tone="success">{flash}</Notice>}
      {projects.loading && !projects.data && <Loading label="Loading your projects…" />}
      {projects.error && (
        <Notice tone="error">
          {projects.error.message}
          <button type="button" onClick={projects.reload}>
            Try again
          </button>
        </Notice>
      )}
      {projects.data?.length === 0 && (
        <EmptyState
          title="No projects yet"
          body="Post your first project. It's free, and only the contractors you choose get your contact details."
          action={
            <Button to="/app/homeowner/new" arrow>
              Post a project
            </Button>
          }
        />
      )}
      <div className={styles.list}>
        {(projects.data || []).map((project) => (
          <ProjectCard key={project.id} project={project} onChanged={projects.reload} />
        ))}
      </div>
      <aside className={styles.banner}>
        <div>
          <p className={styles.bannerTitle}>Want extra peace of mind?</p>
          <p className={styles.bannerBody}>
            A HomeLynk project manager can vet contractors in depth and oversee the work.
          </p>
        </div>
        <Button to="/project-managers" size="sm" arrow>
          Learn about project managers
        </Button>
      </aside>
    </>
  );
}

function budgetFromParam(param) {
  if (!param) return "";
  const [low, high] = param.split("-").map(Number);
  if (!low || !high) return "";
  const mid = (low + high) / 2;
  const match = BUDGET_RANGES.find((b) => b.low != null && mid >= b.low && (b.high == null || mid < b.high));
  return match?.value || "";
}

function PostProject({ onPosted }) {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [form, setForm] = useState({
    project_type: PROJECT_TYPES.some((p) => p.value === params.get("type")) ? params.get("type") : "",
    size_sqft: params.get("size") || "",
    title: "",
    description: "",
    budget: budgetFromParam(params.get("budget")),
    timeline: "",
    town: TOWNS.some((t) => t.value === user.town) ? user.town : "",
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
    const found = {};
    if (!form.project_type) found.project_type = "Choose what kind of project this is.";
    if (!form.town) found.town = "Choose your town.";
    if (form.size_sqft && !(Number.isInteger(Number(form.size_sqft)) && Number(form.size_sqft) > 0)) {
      found.size_sqft = "Enter a whole number.";
    }
    setErrors(found);
    if (Object.keys(found).length) return;

    const budget = BUDGET_RANGES.find((b) => b.value === form.budget);
    setBusy(true);
    setMessage("");
    try {
      const created = await api("/api/projects", {
        method: "POST",
        body: {
          kind: "homeowner",
          project_type: form.project_type,
          size_sqft: form.size_sqft ? Number(form.size_sqft) : null,
          title: form.title.trim() || null,
          description: form.description.trim(),
          budget_low: budget?.low ?? null,
          budget_high: budget?.high ?? null,
          timeline: form.timeline || null,
          town: form.town,
        },
      });
      onPosted();
      const invited = created.invited_count;
      navigate("/app/homeowner", {
        state: {
          flash: invited
            ? `“${created.title}” is posted. We invited ${plural(invited, "verified contractor")} who do this work in ${created.town}.`
            : `“${created.title}” is posted. Use Find more contractors to check for verified contractors in ${created.town}.`,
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
        title="Post a new project"
        sub={
          <>
            Free for homeowners. Not sure what it costs?{" "}
            <Link to="/budget" className="link-accent">
              Use the budget planner
            </Link>
            .
          </>
        }
      />
      <form className={styles.formCard} onSubmit={onSubmit} noValidate>
        <div className={styles.formGrid}>
          <FormField
            label="What do you want to do?"
            type="select"
            options={PROJECT_TYPES}
            value={form.project_type}
            onChange={set("project_type")}
            error={errors.project_type}
            placeholder="Choose a project type…"
          />
          <FormField
            label="Size (sq ft)"
            type="number"
            min={1}
            inputMode="numeric"
            placeholder="e.g. 150"
            value={form.size_sqft}
            onChange={set("size_sqft")}
            error={errors.size_sqft}
            optional
          />
          <FormField
            label="Project title"
            placeholder="e.g. Finish the basement"
            value={form.title}
            onChange={set("title")}
            optional
            span={2}
            hint="Leave it blank and we'll name it for you. Don't include contact details."
          />
          <FormField
            label="Describe the job"
            type="textarea"
            placeholder="What do you want done? Anything unusual about the space?"
            value={form.description}
            onChange={set("description")}
            span={2}
            hint="Invited contractors can read this. Don't include your address or contact details here."
          />
          <FormField label="Budget" type="select" options={BUDGET_RANGES} value={form.budget} onChange={set("budget")} />
          <FormField
            label="When do you want to start?"
            type="select"
            options={TIMELINES}
            value={form.timeline}
            onChange={set("timeline")}
          />
          <FormField
            label="Location"
            type="select"
            options={TOWNS}
            value={form.town}
            onChange={set("town")}
            error={errors.town}
            hint="Your town helps us find contractors; only those you choose can see your contact details."
          />
        </div>
        {message && (
          <Notice tone="error" className={styles.section}>
            {message}
          </Notice>
        )}
        <div className={styles.formActions}>
          <Button type="submit" loading={busy} arrow>
            Post project
          </Button>
          <Button to="/app/homeowner" variant="ghost">
            Cancel
          </Button>
        </div>
      </form>
    </>
  );
}

function Settings() {
  const { user, setUser } = useAuth();
  const [form, setForm] = useState({ name: user.name, phone: user.phone || "", town: user.town || "" });
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null);
  const set = (name) => (value) => setForm((prev) => ({ ...prev, [name]: value }));

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setNotice(null);
    try {
      setUser(await api("/api/auth/me", { method: "PATCH", body: form }));
      setNotice({ tone: "success", text: "Details saved." });
    } catch (err) {
      setNotice({ tone: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Settings"
        sub="Your contact details go only to the contractors you choose. Change how we reach you below."
      />
      <form className={styles.formCard} onSubmit={save} noValidate>
        <div className={styles.formGrid}>
          <FormField label="Your name" value={form.name} onChange={set("name")} autoComplete="name" />
          <FormField label="Phone" type="tel" value={form.phone} onChange={set("phone")} autoComplete="tel" />
          <FormField label="Town" type="select" options={TOWNS} value={form.town} onChange={set("town")} />
        </div>
        {notice && (
          <Notice tone={notice.tone} className={styles.formNotice}>
            {notice.text}
          </Notice>
        )}
        <div className={styles.formActions}>
          <Button type="submit" loading={busy}>
            Save details
          </Button>
          <span className={styles.formNote}>Signed in as {user.email}</span>
        </div>
      </form>
      <NotificationSettings />
    </>
  );
}

export default function HomeownerDashboard() {
  const projects = useApi("/api/projects?scope=mine");
  const openCount = (projects.data || []).filter((p) => p.status === "open").length;
  const tabs = [
    { to: "/app/homeowner", label: "My projects", count: openCount, end: true },
    { to: "/app/homeowner/new", label: "Post a project" },
    { to: "/app/homeowner/settings", label: "Settings" },
  ];

  return (
    <AppShell tabs={tabs}>
      <Routes>
        <Route index element={<MyProjects projects={projects} />} />
        <Route path="new" element={<PostProject onPosted={projects.reload} />} />
        <Route path="settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/app/homeowner" replace />} />
      </Routes>
    </AppShell>
  );
}
