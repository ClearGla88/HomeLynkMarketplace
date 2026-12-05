import { Mail, Phone } from "lucide-react";
import AppShell from "../../components/layouts/AppShell.jsx";
import { timeAgo } from "../../lib/format.js";
import { useApi } from "../../lib/hooks.js";
import { PROJECT_TYPE_LABEL } from "../../lib/options.js";
import styles from "./Dashboard.module.css";
import { EmptyState, Loading, Notice, PageHeader } from "./parts.jsx";

/** Project managers see consultation requests from the Project managers page. */
export default function PmDashboard() {
  const leads = useApi("/api/leads");
  const tabs = [{ to: "/app/pm", label: "Consultation requests", count: leads.data?.length, end: true }];

  return (
    <AppShell tabs={tabs}>
      <PageHeader
        title="Consultation requests"
        sub="Homeowners who asked for a HomeLynk project manager. Call them to scope the job and quote the fee."
      />
      {leads.loading && !leads.data && <Loading />}
      {leads.error && <Notice tone="error">{leads.error.message}</Notice>}
      {leads.data?.length === 0 && (
        <EmptyState title="No requests yet" body="Requests from the project managers page show up here." />
      )}
      <div className={styles.list}>
        {(leads.data || []).map((lead) => {
          const d = lead.details || {};
          return (
            <article key={lead.id} className={styles.card}>
              <div className={styles.cardHead}>
                <div>
                  <h2 className={styles.cardTitle}>{lead.name}</h2>
                  <p className={styles.meta}>
                    {[lead.town, PROJECT_TYPE_LABEL[d.project_type] || d.project_type, d.budget].filter(Boolean).join(" · ")}
                  </p>
                </div>
                <span className={styles.meta}>{timeAgo(lead.created_at)}</span>
              </div>
              {Array.isArray(d.help_with) && d.help_with.length > 0 && (
                <p className={styles.desc}>
                  <strong>Help with:</strong> {d.help_with.join(", ")}
                </p>
              )}
              {d.notes && <p className={styles.desc}>“{d.notes}”</p>}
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
          );
        })}
      </div>
    </AppShell>
  );
}
