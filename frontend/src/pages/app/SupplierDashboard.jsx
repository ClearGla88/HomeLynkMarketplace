import { ImagePlus } from "lucide-react";
import { useMemo, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import Button from "../../components/Button.jsx";
import Chips from "../../components/Chips.jsx";
import FormField from "../../components/FormField.jsx";
import SupplierCard from "../../components/SupplierCard.jsx";
import AppShell from "../../components/layouts/AppShell.jsx";
import { api, assetUrl, uploadImage } from "../../lib/api.js";
import { useAuth } from "../../lib/auth.jsx";
import { number, percent } from "../../lib/format.js";
import { useApi } from "../../lib/hooks.js";
import { PROJECT_TYPE_LABEL, PROJECT_TYPES, TOWNS } from "../../lib/options.js";
import styles from "./Dashboard.module.css";
import NotificationSettings from "./NotificationSettings.jsx";
import { EmptyState, Loading, Notice, PageHeader, StatusPill } from "./parts.jsx";

const EMPTY_DRAFT = { name: "", category: "", offer: "", link_url: "", photo_url: "", logo_url: "" };

function Thumb({ url, className }) {
  if (url) return <img src={assetUrl(url)} alt="" className={className} />;
  return (
    <span className={className} style={{ display: "grid", placeItems: "center", color: "var(--muted-2)" }} aria-hidden="true">
      <ImagePlus size={18} />
    </span>
  );
}

function ImageUpload({ label, value, onUploaded }) {
  const [state, setState] = useState({ busy: false, error: "" });
  async function onFile(file) {
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      setState({ busy: false, error: "Images must be 5 MB or smaller." });
      return;
    }
    setState({ busy: true, error: "" });
    try {
      onUploaded(await uploadImage(file));
      setState({ busy: false, error: "" });
    } catch (err) {
      setState({ busy: false, error: err.message });
    }
  }
  return (
    <div>
      <FormField label={label} type="file" accept="image/png,image/jpeg,image/webp,image/gif" onChange={onFile} optional error={state.error} />
      {(state.busy || value) && (
        <p className={styles.uploadPreview}>
          {state.busy ? <span className="spinner" aria-hidden="true" /> : <img src={assetUrl(value)} alt="" />}
          {state.busy ? "Uploading…" : "Uploaded"}
          {!state.busy && value && (
            <button type="button" className={styles.textButton} onClick={() => onUploaded("")}>
              Remove
            </button>
          )}
        </p>
      )}
    </div>
  );
}

function Preview({ type, products, draft, company }) {
  const showing = products.filter((p) => p.status === "showing");
  const hasDraft = draft.name.trim().length > 0 && draft.project_types.includes(type);
  const draftProduct = {
    ...draft,
    supplier: { company, name: company, initials: company.slice(0, 2).toUpperCase(), is_sample: false },
  };
  return (
    <div className={styles.preview}>
      <div className={styles.previewCard}>
        <div className={styles.previewHead}>
          <p className={styles.previewEyebrow}>Budget planner · {PROJECT_TYPE_LABEL[type]}</p>
          <span className="pill pill--dark">Sponsored</span>
        </div>
        {showing.length === 0 && !hasDraft && (
          <p className={styles.previewEmpty}>Nothing showing for this project type yet. Add a product to see it here.</p>
        )}
        <ul className={styles.previewList}>
          {showing.map((product) => (
            <li key={product.id}><SupplierCard product={product} preview /></li>
          ))}
          {hasDraft && (
            <li><SupplierCard product={draftProduct} preview /></li>
          )}
        </ul>
      </div>
      <p className={styles.previewCaption}>
        This is how your products appear when a homeowner prices a {PROJECT_TYPE_LABEL[type]?.toLowerCase()} in the budget
        planner.
      </p>
    </div>
  );
}

function PlacementEditor({ product, busy, onSave }) {
  const [selected, setSelected] = useState(product.project_types);
  const [error, setError] = useState("");
  return (
    <details className={styles.placementEditor}>
      <summary>Edit project types</summary>
      <form onSubmit={(event) => {
        event.preventDefault();
        if (!selected.length) {
          setError("Choose at least one project type.");
          return;
        }
        setError("");
        onSave(selected);
      }}>
        <FormField
          type="checkboxes"
          label="Show this product for"
          options={PROJECT_TYPES}
          value={selected}
          onChange={setSelected}
          error={error}
        />
        <Button type="submit" size="sm" loading={busy}>Save project types</Button>
      </form>
    </details>
  );
}

function Showcase({ products }) {
  const { user } = useAuth();
  const all = products.data || [];
  const counts = useMemo(
    () => Object.fromEntries(PROJECT_TYPES.map((t) => [t.value, all.filter((p) => p.project_types.includes(t.value)).length])),
    [all],
  );
  const [type, setType] = useState(() => all.find(Boolean)?.project_type || "kitchen");
  const [draft, setDraft] = useState(() => ({ ...EMPTY_DRAFT, project_types: [type] }));
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(null);
  const [notice, setNotice] = useState(null);

  const list = all.filter((p) => p.project_types.includes(type));
  const company = user.company || user.name;
  const setField = (name) => (value) => {
    setDraft((prev) => ({ ...prev, [name]: value }));
    setErrors((prev) => ({ ...prev, [name]: undefined }));
  };

  async function run(key, fn, success) {
    setBusy(key);
    setNotice(null);
    try {
      await fn();
      products.reload();
      if (success) setNotice({ tone: "success", text: success });
    } catch (err) {
      setNotice({ tone: "error", text: err.message });
    } finally {
      setBusy(null);
    }
  }

  function toggle(product) {
    const next = product.status === "showing" ? "paused" : "showing";
    run(`toggle-${product.id}`, () => api(`/api/products/${product.id}`, { method: "PATCH", body: { status: next } }));
  }

  function remove(product) {
    if (!window.confirm(`Remove “${product.name}” from your showcase?`)) return;
    run(`remove-${product.id}`, () => api(`/api/products/${product.id}`, { method: "DELETE" }), "Product removed.");
  }

  function add(event) {
    event.preventDefault();
    const found = {};
    if (draft.name.trim().length < 2) found.name = "Give the product a name.";
    if (draft.category.trim().length < 2) found.category = "Add a category.";
    if (!draft.project_types.length) found.project_types = "Choose at least one project type.";
    if (draft.link_url && !/^https?:\/\//i.test(draft.link_url.trim())) found.link_url = "Start the link with https://";
    setErrors(found);
    if (Object.keys(found).length) return;
    run(
      "add",
      async () => {
        await api("/api/products", {
          method: "POST",
          body: {
            name: draft.name.trim(),
            category: draft.category.trim(),
            project_types: draft.project_types,
            offer: draft.offer.trim(),
            link_url: draft.link_url.trim() || null,
            photo_url: draft.photo_url || null,
            logo_url: draft.logo_url || null,
          },
        });
        setDraft({ ...EMPTY_DRAFT, project_types: [type] });
      },
      "Product added. It's available for the selected project types.",
    );
  }

  return (
    <>
      <PageHeader
        title="Showcase"
        sub="Pick a project type and add the products you want homeowners to see when they price that project in the budget planner."
      />
      <Chips
        className={styles.typeChips}
        items={PROJECT_TYPES.map((t) => ({ value: t.value, label: t.label, count: counts[t.value] || undefined }))}
        value={type}
        onSelect={(next) => {
          setType(next);
          if (!draft.name.trim()) setDraft((current) => ({ ...current, project_types: [next] }));
          setErrors({});
        }}
        size="sm"
      />
      {notice && <Notice tone={notice.tone}>{notice.text}</Notice>}
      {products.error && <Notice tone="error">{products.error.message}</Notice>}

      <div className={styles.showcase}>
        <div className={styles.card}>
          <h2 className={styles.cardTitle}>Your {PROJECT_TYPE_LABEL[type].toLowerCase()} products</h2>
          {products.loading && !products.data && <Loading />}
          {products.data && list.length === 0 && (
            <p className={styles.meta} style={{ marginTop: 10 }}>
              No products for this project type yet.
            </p>
          )}
          <ul className={styles.products}>
            {list.map((product) => (
              <li key={product.id} className={styles.product}>
                <Thumb url={product.photo_url} className={styles.productThumb} />
                <div>
                  <p className={styles.productName}>{product.name}</p>
                  <p className={styles.productMeta}>
                    {product.category}
                    {product.offer ? ` · ${product.offer}` : ""}
                  </p>
                </div>
                <div className={styles.productActions}>
                  <span className={product.status === "showing" ? styles.showing : styles.paused}>
                    {product.status === "showing" ? "Showing" : "Paused"}
                  </span>
                  <Button size="sm" variant="ghost" loading={busy === `toggle-${product.id}`} onClick={() => toggle(product)}>
                    {product.status === "showing" ? "Pause" : "Show"}
                  </Button>
                  <Button size="sm" variant="outline-accent" loading={busy === `remove-${product.id}`} onClick={() => remove(product)}>
                    Remove
                  </Button>
                </div>
                <PlacementEditor
                  product={product}
                  busy={busy === `placements-${product.id}`}
                  onSave={(project_types) => run(
                    `placements-${product.id}`,
                    () => api(`/api/products/${product.id}`, { method: "PATCH", body: { project_types } }),
                    "Project types updated.",
                  )}
                />
              </li>
            ))}
          </ul>

          <form className={styles.section} onSubmit={add} noValidate>
            <h3 className={styles.sectionTitle}>Add a product</h3>
            <div className={styles.formGrid}>
              <FormField
                label="Product or service name"
                placeholder="e.g. Quartz countertop package"
                value={draft.name}
                onChange={setField("name")}
                error={errors.name}
              />
              <FormField label="Category" placeholder="e.g. Countertops" value={draft.category} onChange={setField("category")} error={errors.category} />
              <FormField
                label="Show for project types"
                type="checkboxes"
                options={PROJECT_TYPES}
                value={draft.project_types}
                onChange={setField("project_types")}
                error={errors.project_types}
                span={2}
              />
              <FormField
                label="Offer for HomeLynk homeowners"
                placeholder="e.g. Free templating on orders over 40 sq ft"
                value={draft.offer}
                onChange={setField("offer")}
                span={2}
                hint="One short line. It shows in red under your product."
              />
              <FormField
                label="Link to your page"
                type="url"
                placeholder="https://"
                value={draft.link_url}
                onChange={setField("link_url")}
                error={errors.link_url}
                optional
                span={2}
              />
              <ImageUpload label="Photo" value={draft.photo_url} onUploaded={setField("photo_url")} />
              <ImageUpload label="Logo" value={draft.logo_url} onUploaded={setField("logo_url")} />
            </div>
            <div className={styles.formActions}>
              <Button type="submit" loading={busy === "add"}>
                Add product
              </Button>
              <span className={styles.formNote}>Choose one or more project types above.</span>
            </div>
          </form>
        </div>

        <Preview type={type} products={list} draft={draft} company={company} />
      </div>
    </>
  );
}

function Results({ products }) {
  const rows = products.data || [];
  const totals = rows.reduce((acc, p) => ({ impressions: acc.impressions + p.impressions, clicks: acc.clicks + p.clicks }), {
    impressions: 0,
    clicks: 0,
  });
  return (
    <>
      <PageHeader
        title="Results"
        sub="Impressions count each time the budget planner shows your product. Clicks count taps on “View offer”."
      />
      {products.loading && !products.data && <Loading />}
      {rows.length === 0 && products.data && <EmptyState title="No products yet" body="Add products in your showcase to start tracking results." />}
      {rows.length > 0 && (
        <div className={styles.tableWrap}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th scope="col">Product</th>
                <th scope="col">Project type</th>
                <th scope="col">Status</th>
                <th scope="col" className={styles.num}>
                  Impressions
                </th>
                <th scope="col" className={styles.num}>
                  Clicks
                </th>
                <th scope="col" className={styles.num}>
                  Click rate
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((p) => (
                <tr key={p.id}>
                  <td>
                    <strong>{p.name}</strong>
                  </td>
                  <td>{p.project_types.map((type) => PROJECT_TYPE_LABEL[type]).join(", ")}</td>
                  <td>
                    <StatusPill tone={p.status === "showing" ? "accent" : "muted"}>{p.status === "showing" ? "Showing" : "Paused"}</StatusPill>
                  </td>
                  <td className={styles.num}>{number(p.impressions)}</td>
                  <td className={styles.num}>{number(p.clicks)}</td>
                  <td className={styles.num}>{p.impressions ? percent(p.clicks / p.impressions) : "—"}</td>
                </tr>
              ))}
              <tr>
                <td colSpan={3}>
                  <strong>Total</strong>
                </td>
                <td className={styles.num}>
                  <strong>{number(totals.impressions)}</strong>
                </td>
                <td className={styles.num}>
                  <strong>{number(totals.clicks)}</strong>
                </td>
                <td className={styles.num}>{totals.impressions ? percent(totals.clicks / totals.impressions) : "—"}</td>
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

function Account() {
  const { user, setUser } = useAuth();
  const [form, setForm] = useState({ name: user.name, company: user.company || "", phone: user.phone || "", town: user.town || "" });
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null);
  const set = (name) => (value) => setForm((prev) => ({ ...prev, [name]: value }));

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setNotice(null);
    try {
      setUser(await api("/api/auth/me", { method: "PATCH", body: form }));
      setNotice({ tone: "success", text: "Account saved." });
    } catch (err) {
      setNotice({ tone: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader title="Account" sub="Your business details. Homeowners see your company name on your placements." />
      <form className={styles.formCard} onSubmit={save} noValidate>
        <div className={styles.formGrid}>
          <FormField label="Your name" value={form.name} onChange={set("name")} />
          <FormField label="Company" value={form.company} onChange={set("company")} />
          <FormField label="Phone" type="tel" value={form.phone} onChange={set("phone")} />
          <FormField label="Town" type="select" options={TOWNS} value={form.town} onChange={set("town")} />
        </div>
        {notice && (
          <Notice tone={notice.tone} className={styles.formNotice}>
            {notice.text}
          </Notice>
        )}
        <div className={styles.formActions}>
          <Button type="submit" loading={busy}>
            Save
          </Button>
          <span className={styles.formNote}>Signed in as {user.email}</span>
        </div>
      </form>
      <NotificationSettings />
    </>
  );
}

export default function SupplierDashboard() {
  const products = useApi("/api/products?scope=mine");
  const tabs = [
    { to: "/app/supplier", label: "Showcase", count: (products.data || []).filter((p) => p.status === "showing").length, end: true },
    { to: "/app/supplier/results", label: "Results" },
    { to: "/app/supplier/account", label: "Account" },
  ];
  return (
    <AppShell tabs={tabs}>
      <Routes>
        <Route index element={products.data || products.error ? <Showcase products={products} /> : <Loading />} />
        <Route path="results" element={<Results products={products} />} />
        <Route path="account" element={<Account />} />
        <Route path="*" element={<Navigate to="/app/supplier" replace />} />
      </Routes>
    </AppShell>
  );
}
