"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { Section, StatusBadge } from "@/components/ui";

const SAMPLE_RESUME =
  "Jane Doe\nSenior Data Scientist, 9 years.\nSkills: Python, Machine Learning, SQL, Data Visualization, Statistics, Cloud Computing.\nExperience: Led ML projects at Acme; built recommendation systems.\nEducation: M.S. Computer Science.";

export default function Workstreams() {
  const [workflows, setWorkflows] = useState<any[]>([]);
  const [runs, setRuns] = useState<any[]>([]);
  const [resume, setResume] = useState(SAMPLE_RESUME);
  const [role, setRole] = useState("Data Scientist");
  const [busy, setBusy] = useState(false);
  const [last, setLast] = useState<any>(null);

  const refresh = () => api.runs().then(setRuns).catch(() => {});
  useEffect(() => {
    api.workflows().then(setWorkflows).catch(() => {});
    refresh();
  }, []);

  async function runWI() {
    setBusy(true);
    try {
      const r = await api.runWorkstream({ workstream: "workforce_intelligence", resume_text: resume, target_role: role });
      setLast(r);
      refresh();
    } catch (e) {
      setLast({ error: String(e) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Work Streams</h1>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Section title="Run Workforce Intelligence">
          <label className="text-xs text-slate-400">Target role</label>
          <input value={role} onChange={(e) => setRole(e.target.value)}
                 className="w-full mb-3 mt-1 rounded-lg bg-ink border border-edge px-3 py-2 text-sm" />
          <label className="text-xs text-slate-400">Resume / profile text</label>
          <textarea value={resume} onChange={(e) => setResume(e.target.value)} rows={8}
                    className="w-full mt-1 rounded-lg bg-ink border border-edge px-3 py-2 text-sm font-mono" />
          <button onClick={runWI} disabled={busy} className="btn-primary mt-3">
            {busy ? "Running agents…" : "Run multi-agent analysis"}
          </button>
          {last && !last.error && (
            <div className="mt-3 text-sm">
              <StatusBadge status={last.status} /> confidence {last.confidence} ·{" "}
              <Link className="text-accent2 underline" href={`/runs/${last.run_id}`}>view trace →</Link>
              <div className="text-xs text-slate-400 mt-1">
                agents {last.agent_collaboration.agents_invoked.length} · loops {last.agent_collaboration.feedback_loops} · retries {last.agent_collaboration.retries} · approvals {last.agent_collaboration.approvals}
              </div>
            </div>
          )}
          {last?.error && <div className="text-bad text-sm mt-2">{last.error}</div>}
        </Section>

        <Section title={`Workflow Templates (${workflows.length})`}>
          <div className="space-y-2 max-h-[420px] overflow-auto">
            {workflows.map((w) => (
              <Link key={w.id} href={`/studio/${w.id}`}
                    className="flex items-center justify-between rounded-lg border border-edge px-3 py-2 hover:border-accent">
                <div>
                  <div className="text-sm font-medium">{w.name}</div>
                  <div className="text-xs text-slate-500">{w.workstream} · {w.nodes} nodes / {w.edges} edges</div>
                </div>
                <StatusBadge status={w.status} />
              </Link>
            ))}
          </div>
        </Section>
      </div>

      <Section title="Recent Runs" right={<button onClick={refresh} className="btn">Refresh</button>}>
        <table className="w-full text-sm">
          <thead className="text-slate-400 text-left text-xs">
            <tr><th className="py-1">Workflow</th><th>Stream</th><th>Confidence</th><th>Status</th><th></th></tr>
          </thead>
          <tbody>
            {runs.map((r) => (
              <tr key={r.id} className="border-t border-edge/50">
                <td className="py-2">{r.workflow_name}</td>
                <td className="text-slate-400">{r.workstream}</td>
                <td>{(r.confidence ?? 0).toFixed(2)}</td>
                <td><StatusBadge status={r.status} /></td>
                <td className="text-right"><Link className="text-accent2 underline" href={`/runs/${r.id}`}>open</Link></td>
              </tr>
            ))}
          </tbody>
        </table>
      </Section>
    </div>
  );
}
