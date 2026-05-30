"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Section, StatusBadge } from "@/components/ui";

type FieldType = "text" | "password" | "number";
interface Field {
  key: string;
  label: string;
  type?: FieldType;
  placeholder?: string;
}
interface ConnectorSpec {
  label: string;
  category: "document" | "activity";
  fields: Field[];
  note?: string;
}

// Per-connector configuration schema (mirrors the backend connector config keys).
const SPECS: Record<string, ConnectorSpec> = {
  folder: {
    label: "Local Folder", category: "document",
    fields: [{ key: "path", label: "Watch folder path", placeholder: "./data/inbox" }],
  },
  email_imap: {
    label: "Email (IMAP)", category: "document",
    fields: [
      { key: "host", label: "IMAP host", placeholder: "imap.gmail.com" },
      { key: "port", label: "Port", type: "number", placeholder: "993" },
      { key: "user", label: "Username / email" },
      { key: "password", label: "Password / app password", type: "password" },
    ],
  },
  sharepoint: {
    label: "SharePoint (Microsoft Graph)", category: "document",
    fields: [
      { key: "tenant_id", label: "Tenant ID" },
      { key: "client_id", label: "Client ID" },
      { key: "client_secret", label: "Client secret", type: "password" },
      { key: "site_id", label: "Site ID" },
    ],
  },
  onedrive: {
    label: "OneDrive (Microsoft Graph)", category: "document",
    fields: [
      { key: "tenant_id", label: "Tenant ID" },
      { key: "client_id", label: "Client ID" },
      { key: "client_secret", label: "Client secret", type: "password" },
      { key: "user", label: "User UPN (or use Drive ID)", placeholder: "user@org.com" },
      { key: "drive_id", label: "Drive ID (optional)" },
    ],
  },
  confluence: {
    label: "Confluence (Atlassian)", category: "document",
    fields: [
      { key: "url", label: "Base URL", placeholder: "https://your-org.atlassian.net/wiki" },
      { key: "user", label: "User email" },
      { key: "api_token", label: "API token", type: "password" },
      { key: "space", label: "Space key (optional)" },
    ],
  },
  gdrive: {
    label: "Google Drive (service account)", category: "document",
    fields: [
      { key: "credentials_json", label: "Service-account JSON path", placeholder: "/secrets/gdrive.json" },
      { key: "folder_id", label: "Folder ID" },
    ],
  },
  slack: {
    label: "Slack (work activity)", category: "activity",
    fields: [{ key: "channel", label: "Channel ID" }],
    note: "Bot token via SLACK_BOT_TOKEN env. Requires data-access consent before sync.",
  },
  jira: {
    label: "Jira (work activity)", category: "activity",
    fields: [{ key: "jql", label: "JQL (optional)", placeholder: "assignee = currentUser() ORDER BY updated DESC" }],
    note: "URL/token via JIRA_* env. Requires data-access consent before sync.",
  },
  servicenow: {
    label: "ServiceNow (work activity)", category: "activity",
    fields: [], note: "Instance/credentials via SERVICENOW_* env. Requires consent before sync.",
  },
};

export default function Integrations() {
  const [items, setItems] = useState<any[]>([]);
  const [types, setTypes] = useState<string[]>([]);
  const [msg, setMsg] = useState("");
  const [type, setType] = useState("email_imap");
  const [name, setName] = useState("");
  const [cfg, setCfg] = useState<Record<string, string>>({});
  const [schedule, setSchedule] = useState(0);
  const [saving, setSaving] = useState(false);

  const load = () => api.integrations().then(setItems).catch(() => {});
  useEffect(() => { load(); api.connectorTypes().then(setTypes).catch(() => {}); }, []);

  const spec = SPECS[type];

  async function create() {
    if (!name.trim()) { setMsg("Give the integration a name."); return; }
    setSaving(true); setMsg("");
    try {
      const body: any = { name, connector_type: type, config: { ...cfg }, schedule_seconds: schedule };
      if (spec?.category === "activity") body.config.workstream = "agentification";
      await api.createIntegration(body);
      setMsg(`Created "${name}".`); setName(""); setCfg({}); load();
    } catch (e) {
      setMsg("Could not create — sign in as Admin/HR Manager first.");
    } finally { setSaving(false); }
  }

  async function sync(id: string) {
    setMsg("Syncing…");
    try {
      const r = await api.syncIntegration(id);
      setMsg(r.status === "consent_required"
        ? "Consent required — record data-access consent on the Governance page first."
        : `Status: ${r.status}. Ingested ${r.ingested} doc(s) → ${r.runs.length} run(s).`);
      load();
    } catch { setMsg("Sign in (recruiter+) to sync."); }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Integrations</h1>
      <p className="text-slate-400 text-sm">
        Connect pluggable sources. Document sources (folder, email, SharePoint, OneDrive, Confluence, Drive)
        feed Workforce Intelligence; activity sources (Slack, Jira, ServiceNow) feed Agentification and require consent.
        Unconfigured sources run in sample mode.
      </p>
      {msg && <div className="card text-sm">{msg}</div>}

      <Section title="Add / Configure Integration">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 mb-3">
          <div>
            <label className="text-xs text-slate-400">Source type</label>
            <select value={type} onChange={(e) => { setType(e.target.value); setCfg({}); }}
                    className="w-full mt-1 rounded-lg bg-ink border border-edge px-3 py-2 text-sm">
              {Object.entries(SPECS).map(([k, s]) => <option key={k} value={k}>{s.label}</option>)}
            </select>
          </div>
          <div>
            <label className="text-xs text-slate-400">Name</label>
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. HR Mailbox"
                   className="w-full mt-1 rounded-lg bg-ink border border-edge px-3 py-2 text-sm" />
          </div>
          <div>
            <label className="text-xs text-slate-400">Auto-poll (seconds, 0 = manual)</label>
            <input type="number" value={schedule} onChange={(e) => setSchedule(Number(e.target.value))}
                   className="w-full mt-1 rounded-lg bg-ink border border-edge px-3 py-2 text-sm" />
          </div>
        </div>

        {spec?.note && <div className="text-xs text-warn mb-2">{spec.note}</div>}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {spec?.fields.map((f) => (
            <div key={f.key}>
              <label className="text-xs text-slate-400">{f.label}</label>
              <input type={f.type === "password" ? "password" : f.type === "number" ? "number" : "text"}
                     value={cfg[f.key] ?? ""} placeholder={f.placeholder}
                     onChange={(e) => setCfg({ ...cfg, [f.key]: e.target.value })}
                     className="w-full mt-1 rounded-lg bg-ink border border-edge px-3 py-2 text-sm" />
            </div>
          ))}
        </div>
        <button onClick={create} disabled={saving} className="btn-primary mt-4">
          {saving ? "Saving…" : "Save integration"}
        </button>
      </Section>

      <Section title={`Connected Integrations (${items.length})`}>
        {items.length === 0 && <div className="text-slate-500 text-sm">No integrations yet — add one above.</div>}
        <div className="space-y-2">
          {items.map((i) => (
            <div key={i.id} className="flex items-center justify-between rounded-lg border border-edge px-3 py-2">
              <div>
                <div className="text-sm font-medium">
                  {i.name} <span className="text-xs text-slate-500">· {i.connector_type}</span>
                </div>
                <div className="text-xs text-slate-500">
                  status: {i.status} · last sync: {i.last_sync_at || "never"}
                  {i.schedule_seconds > 0 && ` · auto-poll ${i.schedule_seconds}s`}
                </div>
              </div>
              <div className="flex items-center gap-3">
                <StatusBadge status={i.live ? "success" : "needs_revision"} />
                <button onClick={() => sync(i.id)} className="btn">Sync now</button>
              </div>
            </div>
          ))}
        </div>
      </Section>
    </div>
  );
}
