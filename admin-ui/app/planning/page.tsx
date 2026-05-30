"use client";

import { useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { Kpi, Section, StatusBadge } from "@/components/ui";

const SAMPLE = "We are expanding our data science and machine learning capabilities by 50% over two years to support new analytics products.";

const BAND: Record<string, string> = {
  ready: "bg-good/20 text-good",
  needs_training: "bg-warn/20 text-warn",
  not_suitable: "bg-slate-600/30 text-slate-300",
};

export default function Planning() {
  const [growth, setGrowth] = useState(SAMPLE);
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<any>(null);
  const [err, setErr] = useState("");

  async function run() {
    setBusy(true); setErr("");
    try {
      setRes(await api.runWorkstream({ workstream: "workforce_planning", growth_inputs: growth }));
    } catch (e) { setErr(String(e)); } finally { setBusy(false); }
  }

  const wp = res?.result?.workforce_plan;
  const ic = res?.result?.internal_candidates;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Strategic Workforce Planning</h1>
        <p className="text-slate-400 text-sm">
          Turn strategic growth inputs into future skill requirements, a 2-year headcount view,
          and a ranked shortlist of internal candidates (ready vs. needs-training).
        </p>
      </div>

      <Section title="Strategic Growth Inputs (FR-22)">
        <textarea value={growth} onChange={(e) => setGrowth(e.target.value)} rows={4}
                  className="w-full rounded-lg bg-ink border border-edge px-3 py-2 text-sm" />
        <button onClick={run} disabled={busy} className="btn-primary mt-3">
          {busy ? "Planning…" : "Generate workforce plan"}
        </button>
        {err && <div className="text-bad text-sm mt-2">{err}</div>}
      </Section>

      {wp && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <Kpi label="Future Roles" value={wp.future_roles?.length || 0} />
            <Kpi label="Future Skills" value={wp.future_skills?.length || 0} />
            <Kpi label="Current Headcount" value={wp.headcount?.current_headcount ?? "—"} />
            <Kpi label="Projected (24m)" value={wp.headcount?.projected_headcount ?? "—"} />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Section title="Future Skill Requirements (FR-22)">
              <div className="flex flex-wrap gap-1">
                {(wp.future_skills || []).map((s: any, i: number) => (
                  <span key={i} className={`badge ${s.priority === "high" ? "bg-bad/20 text-bad" : "bg-slate-600/30 text-slate-200"}`}>
                    {s.skill}
                  </span>
                ))}
              </div>
              <div className="text-xs text-slate-500 mt-3">Target roles: {(wp.future_roles || []).join(", ")}</div>
            </Section>

            <Section title={`Internal Candidates — ${ic?.target_role || ""} (FR-24/25)`}
                     right={res?.run_id ? <Link className="text-accent2 underline text-sm" href={`/runs/${res.run_id}`}>trace →</Link> : null}>
              <div className="text-xs text-slate-400 mb-2">
                {ic?.ready_count || 0} ready · {ic?.needs_training_count || 0} need training
              </div>
              <div className="space-y-1 max-h-[300px] overflow-auto">
                {(ic?.candidates || []).map((c: any, i: number) => (
                  <div key={i} className="border-b border-edge/40 py-1.5 text-sm">
                    <div className="flex items-center justify-between">
                      <span>{c.name} <span className="text-xs text-slate-500">· {c.current_role}</span></span>
                      <span className={`badge ${BAND[c.band]}`}>{c.coverage_pct}% {c.band}</span>
                    </div>
                    {c.missing_skills?.length > 0 && (
                      <div className="text-xs text-slate-500">training: {c.missing_skills.slice(0, 4).join(", ")}</div>
                    )}
                  </div>
                ))}
              </div>
            </Section>
          </div>
        </>
      )}
    </div>
  );
}
