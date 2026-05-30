"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { api } from "@/lib/api";
import { Section, StatusBadge } from "@/components/ui";
import TraceViewer from "@/components/TraceViewer";

export default function RunDetail() {
  const { id } = useParams<{ id: string }>();
  const [run, setRun] = useState<any>(null);
  const [explain, setExplain] = useState<any>(null);

  useEffect(() => {
    api.run(id).then(setRun).catch(() => {});
    api.explain(id).then(setExplain).catch(() => {});
  }, [id]);

  if (!run) return <div className="text-slate-400">Loading run…</div>;
  const result = run.result || {};
  const profile = result.candidate_profile;
  const gaps = result.skill_gap_report;
  const matches = result.job_match_ranking;
  const career = result.career_plan;
  const retention = result.retention_insight;

  return (
    <div className="space-y-6">
      <header className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">{run.workflow_name}</h1>
          <p className="text-slate-400 text-sm">{run.trace_id} · {run.workstream}</p>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-slate-400 text-sm">confidence {(run.confidence ?? 0).toFixed(2)}</span>
          <StatusBadge status={run.status} />
        </div>
      </header>

      <Section title="Agent Trace (evidence of collaboration)">
        <TraceViewer traces={run.trace || []} />
      </Section>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {profile && (
          <Section title="Candidate Profile">
            <div className="text-sm">{profile.name} · {profile.years_experience}y</div>
            <div className="mt-2 flex flex-wrap gap-1">
              {(profile.skills || []).map((s: any, i: number) => (
                <span key={i} className={`badge ${s.inferred ? "bg-accent2/20 text-accent2" : "bg-slate-600/30 text-slate-200"}`}>
                  {s.name} · L{s.proficiency}{s.inferred ? " (inferred)" : ""}
                </span>
              ))}
            </div>
          </Section>
        )}
        {gaps && (
          <Section title={`Skill Gaps — ${gaps.target_role} (${gaps.coverage_pct}% coverage)`}>
            <div className="space-y-1">
              {(gaps.gaps || []).map((g: any, i: number) => (
                <div key={i} className="flex items-center justify-between text-sm border-b border-edge/40 py-1">
                  <span>{g.skill}</span>
                  <span className="text-slate-400">L{g.current_level}/{g.required_level}</span>
                  <StatusBadge status={g.priority === "high" ? "failed" : g.priority === "medium" ? "needs_revision" : "success"} />
                </div>
              ))}
            </div>
          </Section>
        )}
        {matches && (
          <Section title="Job Match Ranking">
            {(matches.matches || []).map((m: any, i: number) => (
              <div key={i} className="flex items-center justify-between text-sm border-b border-edge/40 py-1">
                <span>{m.role}</span>
                <span className="text-slate-400">{m.coverage_pct}% · {(m.score ?? 0).toFixed(2)}</span>
              </div>
            ))}
          </Section>
        )}
        {career && (
          <Section title="Career Development Plan">
            <ol className="list-decimal list-inside text-sm space-y-1">
              {(career.pathway || []).map((p: string, i: number) => <li key={i}>{p}</li>)}
            </ol>
          </Section>
        )}
        {retention && (
          <Section title="Retention Insight">
            <div className="flex items-center gap-2 text-sm">
              <StatusBadge status={retention.risk_level === "high" ? "failed" : retention.risk_level === "medium" ? "needs_revision" : "success"} />
              risk score {retention.risk_score}
            </div>
            <ul className="list-disc list-inside text-sm text-slate-300 mt-2">
              {(retention.signals || []).map((s: string, i: number) => <li key={i}>{s}</li>)}
            </ul>
            <div className="text-xs text-slate-500 mt-2">{retention.fairness_note}</div>
          </Section>
        )}
        {explain && !explain.error && (
          <Section title="Decision Explainability (LL144 / EU AI Act)">
            <div className="text-xs text-slate-300">{explain.statement}</div>
            <div className="text-xs text-slate-500 mt-2">
              Protected attributes used: <b className="text-good">No</b> · O*NET-based: <b>Yes</b> · Human oversight: <b>Yes</b>
            </div>
          </Section>
        )}
      </div>
    </div>
  );
}
