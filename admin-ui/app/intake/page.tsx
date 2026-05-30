"use client";

import { useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { Kpi, Section, StatusBadge } from "@/components/ui";

const SAMPLES: { label: string; subject: string; body: string }[] = [
  { label: "Resume", subject: "Application – Senior Data Scientist",
    body: "Please find my resume. Skills: Python, Machine Learning, SQL, Statistics, Cloud Computing. 9 years of experience leading ML projects." },
  { label: "Leave request", subject: "Annual leave request",
    body: "Hi, I'd like to request 5 days of annual leave next month. How many vacation days do I have left?" },
  { label: "Benefits question", subject: "Question about benefits",
    body: "How do I update my health insurance plan and add a dependent?" },
  { label: "Growth plan", subject: "Team growth plan",
    body: "We plan to expand the data science team headcount by 50% over the next two years." },
];

export default function Intake() {
  const [subject, setSubject] = useState(SAMPLES[0].subject);
  const [body, setBody] = useState(SAMPLES[0].body);
  const [triage, setTriage] = useState<any>(null);
  const [run, setRun] = useState<any>(null);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");

  async function classify() {
    setBusy("triage"); setErr(""); setRun(null);
    try { setTriage(await api.triage({ email_subject: subject, text: body })); }
    catch (e) { setErr(String(e)); } finally { setBusy(""); }
  }

  async function route() {
    setBusy("route"); setErr("");
    try {
      const r = await api.runWorkstream({ workstream: "auto", email_subject: subject, text: body });
      setRun(r);
      setTriage(r.result?.triage || triage);
    } catch (e) { setErr(String(e)); } finally { setBusy(""); }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Email Intake & Triage</h1>
        <p className="text-slate-400 text-sm">
          Paste an incoming email. The Triage Router classifies which workstream it belongs to and
          routes it through that workflow. Low-confidence routing escalates to human review first.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {SAMPLES.map((s) => (
          <button key={s.label} className="btn text-xs"
                  onClick={() => { setSubject(s.subject); setBody(s.body); setTriage(null); setRun(null); }}>
            {s.label}
          </button>
        ))}
      </div>

      <Section title="Incoming Email">
        <label className="text-xs text-slate-400">Subject</label>
        <input value={subject} onChange={(e) => setSubject(e.target.value)}
               className="w-full mt-1 mb-3 rounded-lg bg-ink border border-edge px-3 py-2 text-sm" />
        <label className="text-xs text-slate-400">Body</label>
        <textarea value={body} onChange={(e) => setBody(e.target.value)} rows={6}
                  className="w-full mt-1 rounded-lg bg-ink border border-edge px-3 py-2 text-sm" />
        <div className="flex gap-2 mt-3">
          <button onClick={classify} disabled={!!busy} className="btn">
            {busy === "triage" ? "Classifying…" : "Triage only"}
          </button>
          <button onClick={route} disabled={!!busy} className="btn-primary">
            {busy === "route" ? "Routing & running…" : "Triage & route"}
          </button>
        </div>
        {err && <div className="text-bad text-sm mt-2">Backend unreachable on :8000. {err}</div>}
      </Section>

      {triage && (
        <Section title="Triage Decision" right={
          <StatusBadge status={triage.escalated ? "needs_revision" : "success"} />
        }>
          <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
            <Kpi label="Routed Workstream" value={triage.workstream} />
            <Kpi label="Confidence" value={`${Math.round((triage.confidence || 0) * 100)}%`} />
            <Kpi label="Human Review" value={triage.escalated ? "required" : "no"} />
          </div>
          <p className="text-sm text-slate-300 mt-3">{triage.rationale}</p>
        </Section>
      )}

      {run && (
        <Section title="Routed Run Result" right={
          run.run_id ? <Link className="text-accent2 underline text-sm" href={`/runs/${run.run_id}`}>view trace →</Link> : null
        }>
          <div className="text-sm text-slate-300 mb-2">
            Status <b>{run.status}</b> · overall confidence {run.confidence} · agents{" "}
            {run.agent_collaboration?.agents_invoked?.length}
          </div>
          <div className="flex flex-wrap gap-1">
            {Object.keys(run.result || {}).filter((k) => k !== "triage").map((k) => (
              <span key={k} className="badge bg-slate-600/30 text-slate-200">{k}</span>
            ))}
          </div>
          <div className="text-xs text-slate-500 mt-2">
            Agents: {(run.agent_collaboration?.agents_invoked || []).join(" → ")}
          </div>
        </Section>
      )}
    </div>
  );
}
