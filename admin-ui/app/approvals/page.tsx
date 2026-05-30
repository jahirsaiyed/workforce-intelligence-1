"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Section } from "@/components/ui";

export default function Approvals() {
  const [pending, setPending] = useState<any[]>([]);
  const [decided, setDecided] = useState<any[]>([]);
  const [msg, setMsg] = useState("");
  const load = () => {
    api.approvals("pending").then(setPending).catch(() => {});
    api.approvals("approved").then(setDecided).catch(() => {});
  };
  useEffect(load, []);

  async function decide(id: string, decision: string) {
    try { await api.decideApproval(id, decision); load(); }
    catch { setMsg("Sign in as hr_manager/admin to decide approvals."); }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Approvals Inbox</h1>
      <p className="text-slate-400 text-sm">Human-in-the-loop gates for irreversible / high-impact actions.</p>
      {msg && <div className="card border-warn/40 text-warn text-sm">{msg}</div>}
      <Section title={`Pending (${pending.length})`}>
        {pending.length === 0 && <div className="text-slate-500 text-sm">No pending approvals.</div>}
        <div className="space-y-2">
          {pending.map((a) => (
            <div key={a.id} className="flex items-center justify-between rounded-lg border border-edge px-3 py-2">
              <div>
                <div className="text-sm font-medium">{a.title}</div>
                <div className="text-xs text-slate-500">{a.summary} · role: {a.required_role}</div>
              </div>
              <div className="flex gap-2">
                <button onClick={() => decide(a.id, "approved")} className="btn-primary">Approve</button>
                <button onClick={() => decide(a.id, "rejected")} className="btn">Reject</button>
              </div>
            </div>
          ))}
        </div>
      </Section>
      <Section title={`Recently decided (auto-policy + human) — ${decided.length}`}>
        <div className="space-y-1 text-sm">
          {decided.slice(0, 12).map((a) => (
            <div key={a.id} className="flex items-center justify-between border-b border-edge/40 py-1">
              <span>{a.title}</span>
              <span className="text-xs text-slate-500">{a.decided_by} · {a.decision_note}</span>
            </div>
          ))}
        </div>
      </Section>
    </div>
  );
}
