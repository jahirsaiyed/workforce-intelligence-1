"use client";

import { useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { Section, StatusBadge } from "@/components/ui";

export default function Talent() {
  const [role, setRole] = useState("Data Scientist");
  const [jdType, setJdType] = useState("growth");
  const [count, setCount] = useState(3);
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<any>(null);
  const [err, setErr] = useState("");

  async function run() {
    setBusy(true); setErr("");
    try {
      setRes(await api.runWorkstream({
        workstream: "talent_acquisition", role_need: role, jd_type: jdType, candidate_count: count,
      }));
    } catch (e) { setErr(String(e)); } finally { setBusy(false); }
  }

  const jd = res?.result?.generated_job_description;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Talent Acquisition — JD Generator</h1>
        <p className="text-slate-400 text-sm">
          Generate a structured job description for a backfill or growth role. If too many candidates
          would match, the workflow automatically tightens the criteria.
        </p>
      </div>

      <Section title="Role Need (FR-30)">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label className="text-xs text-slate-400">Role</label>
            <input value={role} onChange={(e) => setRole(e.target.value)}
                   className="w-full mt-1 rounded-lg bg-ink border border-edge px-3 py-2 text-sm" />
          </div>
          <div>
            <label className="text-xs text-slate-400">Type</label>
            <select value={jdType} onChange={(e) => setJdType(e.target.value)}
                    className="w-full mt-1 rounded-lg bg-ink border border-edge px-3 py-2 text-sm">
              <option value="growth">growth</option>
              <option value="backfill">backfill</option>
            </select>
          </div>
          <div>
            <label className="text-xs text-slate-400">Expected candidate volume</label>
            <input type="number" value={count} onChange={(e) => setCount(Number(e.target.value))}
                   className="w-full mt-1 rounded-lg bg-ink border border-edge px-3 py-2 text-sm" />
          </div>
        </div>
        <button onClick={run} disabled={busy} className="btn-primary mt-3">
          {busy ? "Generating…" : "Generate job description"}
        </button>
        <p className="text-xs text-slate-500 mt-1">Tip: set volume &gt; 8 to trigger the auto-tighten branch.</p>
        {err && <div className="text-bad text-sm mt-2">{err}</div>}
      </Section>

      {jd && (
        <Section title={`${jd.role} — ${jd.jd_type}${jd.tightened ? " (tightened)" : ""}`}
                 right={<div className="flex items-center gap-2">
                   {jd.tightened && <StatusBadge status="needs_revision" />}
                   {res?.run_id && <Link className="text-accent2 underline text-sm" href={`/runs/${res.run_id}`}>trace →</Link>}
                 </div>}>
          <p className="text-sm text-slate-200">{jd.summary}</p>
          <div className="text-xs text-slate-400 mt-3">Responsibilities</div>
          <ul className="list-disc list-inside text-sm">
            {(jd.responsibilities || []).map((r: string, i: number) => <li key={i}>{r}</li>)}
          </ul>
          <div className="text-xs text-slate-400 mt-3">Required skills</div>
          <div className="flex flex-wrap gap-1 mt-1">
            {(jd.required_skills || []).map((s: string, i: number) => (
              <span key={i} className="badge bg-slate-600/30 text-slate-200">{s}</span>
            ))}
          </div>
        </Section>
      )}
    </div>
  );
}
