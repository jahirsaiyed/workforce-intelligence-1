"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { Kpi, Section, StatusBadge } from "@/components/ui";

const SAMPLE_JD = `Senior Operations Analyst
Prepare weekly operations reports and dashboards
Validate supplier invoices and reconcile discrepancies
Coordinate cross-team meetings and follow up on action items
Analyze process bottlenecks and recommend improvements
Maintain compliance documentation and certifications`;

const SAMPLE_ACTIVITY = `email: send the weekly operations dashboard by Friday
jira: reconcile March supplier invoices and discrepancies
email: schedule the cross-team sync and send reminders
servicenow: update compliance certificate records
email: pull the attrition numbers and generate the QBR report
slack: follow up on action items from Monday meeting`;

const CLASS_COLOR: Record<string, string> = {
  automatable: "bg-good/20 text-good",
  agent_supported: "bg-accent2/20 text-accent2",
  manual: "bg-slate-600/30 text-slate-300",
};

export default function Agentification() {
  const [jd, setJd] = useState(SAMPLE_JD);
  const [activity, setActivity] = useState(SAMPLE_ACTIVITY);
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<any>(null);
  const [err, setErr] = useState("");
  const [ent, setEnt] = useState<any>(null);

  const loadEnterprise = () => api.enterpriseAgentification().then(setEnt).catch(() => {});
  useEffect(() => { loadEnterprise(); }, []);

  async function run() {
    setBusy(true); setErr("");
    try {
      const r = await api.runWorkstream({ workstream: "agentification", job_description: jd, work_activity: activity });
      setRes(r);
      loadEnterprise();
    } catch (e) { setErr(String(e)); } finally { setBusy(false); }
  }

  const score = res?.result?.agentification_score;
  const role = res?.result?.consolidated_role;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Agentification Assessment</h1>
        <p className="text-slate-400 text-sm">
          Compare a formal job description against actual work activity, map tasks to the agent shelf,
          and measure how much of the role can be automated or agent-supported.
        </p>
      </div>

      {ent && ent.roles_assessed > 0 && (
        <Section title="Enterprise Agentification Rollup (FR-16) — company-wide" right={
          <span className="text-xs text-slate-500">{ent.roles_assessed} roles · {ent.tasks_total} tasks</span>
        }>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-4">
            <Kpi label="Overall Coverage" value={`${ent.overall_coverage_pct}%`} />
            <Kpi label="Automatable" value={`${ent.distribution.automatable_pct}%`} />
            <Kpi label="Agent-supported" value={`${ent.distribution.agent_supported_pct}%`} />
            <Kpi label="Manual" value={`${ent.distribution.manual_pct}%`} />
          </div>
          <div className="flex h-5 w-full overflow-hidden rounded-lg mb-4">
            <div className="bg-good" style={{ width: `${ent.distribution.automatable_pct}%` }} />
            <div className="bg-accent2" style={{ width: `${ent.distribution.agent_supported_pct}%` }} />
            <div className="bg-slate-600" style={{ width: `${ent.distribution.manual_pct}%` }} />
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <div className="text-xs text-slate-400 mb-1">By role</div>
              {ent.by_role.map((r: any, i: number) => (
                <div key={i} className="flex items-center justify-between text-sm border-b border-edge/40 py-1">
                  <span>{r.role}</span>
                  <span className="text-slate-400 text-xs">{r.coverage_pct}% covered · {r.manual_pct}% manual</span>
                </div>
              ))}
            </div>
            <div>
              <div className="text-xs text-slate-400 mb-1">Top automation opportunities (unsupported)</div>
              {ent.top_unsupported.map((u: any, i: number) => (
                <div key={i} className="flex items-center justify-between text-sm border-b border-edge/40 py-1">
                  <span className="truncate">{u.task}</span>
                  <span className="text-slate-500 text-xs">×{u.count}</span>
                </div>
              ))}
            </div>
          </div>
        </Section>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Section title="Formal Job Description (FR-01)">
          <textarea value={jd} onChange={(e) => setJd(e.target.value)} rows={9}
                    className="w-full rounded-lg bg-ink border border-edge px-3 py-2 text-sm font-mono" />
        </Section>
        <Section title="Actual Work Activity — email / Jira / ServiceNow / Slack (FR-02)">
          <textarea value={activity} onChange={(e) => setActivity(e.target.value)} rows={9}
                    className="w-full rounded-lg bg-ink border border-edge px-3 py-2 text-sm font-mono" />
        </Section>
      </div>

      <button onClick={run} disabled={busy} className="btn-primary">
        {busy ? "Running agentification agents…" : "Run agentification assessment"}
      </button>
      {err && <div className="card border-bad/50 text-bad text-sm">Backend unreachable on :8000. {err}</div>}

      {score && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <Kpi label="Agentification Coverage" value={`${score.coverage_pct}%`} sub={`${score.total_tasks} tasks`} />
            <Kpi label="Automatable" value={`${score.automatable_pct}%`} />
            <Kpi label="Agent-supported" value={`${score.agent_supported_pct}%`} />
            <Kpi label="Manual" value={`${score.manual_pct}%`} />
          </div>

          {/* stacked coverage bar */}
          <div className="card">
            <div className="text-xs text-slate-400 mb-2">Role composition</div>
            <div className="flex h-6 w-full overflow-hidden rounded-lg">
              <div className="bg-good" style={{ width: `${score.automatable_pct}%` }} title="automatable" />
              <div className="bg-accent2" style={{ width: `${score.agent_supported_pct}%` }} title="agent-supported" />
              <div className="bg-slate-600" style={{ width: `${score.manual_pct}%` }} title="manual" />
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Section title="Role Reality — JD vs Actual (FR-03/04)">
              <div className="text-sm space-y-2">
                <div><span className="badge bg-good/20 text-good">matched ({role?.matched?.length || 0})</span></div>
                <div className="text-xs text-slate-400">JD-only (formal, not observed):</div>
                <ul className="list-disc list-inside text-xs text-slate-300">
                  {(role?.jd_only || []).map((r: string, i: number) => <li key={i}>{r}</li>)}
                </ul>
                <div className="text-xs text-accent2">Emergent (observed, not in JD):</div>
                <ul className="list-disc list-inside text-xs text-slate-300">
                  {(role?.emergent || []).map((r: string, i: number) => <li key={i}>{r}</li>)}
                </ul>
              </div>
            </Section>

            <Section title="Task → Agent Shelf Matches (FR-12/13/14)" right={
              res?.run_id ? <Link className="text-accent2 underline text-sm" href={`/runs/${res.run_id}`}>trace →</Link> : null
            }>
              <div className="space-y-1 max-h-[360px] overflow-auto">
                {(score.matches || []).map((m: any, i: number) => (
                  <div key={i} className="flex items-center justify-between text-xs border-b border-edge/40 py-1">
                    <span className="flex-1 truncate">{m.task}</span>
                    <span className="text-slate-400 w-40 truncate">{m.agent_name || "—"}</span>
                    <StatusBadge status={m.supported ? "success" : "failed"} />
                  </div>
                ))}
              </div>
            </Section>
          </div>

          <Section title={`Unsupported Tasks (${score.unsupported_tasks?.length || 0}) — automation opportunities`}>
            <ul className="list-disc list-inside text-sm text-slate-300">
              {(score.unsupported_tasks || []).map((t: string, i: number) => <li key={i}>{t}</li>)}
            </ul>
          </Section>
        </>
      )}
    </div>
  );
}
