"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Section, StatusBadge } from "@/components/ui";

export default function Agents() {
  const [agents, setAgents] = useState<any[]>([]);
  const [msg, setMsg] = useState("");
  const load = () => api.agents().then(setAgents).catch(() => {});
  useEffect(() => { load(); }, []);

  async function toggle(id: string) {
    try { await api.toggleAgent(id); load(); }
    catch (e) { setMsg("Sign in as admin/hr_manager to modify agents."); }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Agents Registry</h1>
      {msg && <div className="card border-warn/40 text-warn text-sm">{msg}</div>}
      <Section title={`Agents (${agents.length}) — enable/disable, edit prompts & tools`}>
        <div className="space-y-2">
          {agents.map((a) => (
            <div key={a.id} className="flex items-center justify-between rounded-lg border border-edge px-3 py-2">
              <div>
                <div className="text-sm font-medium">{a.name} <span className="text-slate-500 text-xs">· {a.role}</span></div>
                <div className="text-xs text-slate-500">{a.description}</div>
              </div>
              <div className="flex items-center gap-3">
                {a.can_block && <span className="badge bg-accent2/20 text-accent2">can block</span>}
                <span className="text-xs text-slate-500">model: {a.model}</span>
                <button onClick={() => toggle(a.id)} className="btn">
                  {a.enabled ? "Disable" : "Enable"}
                </button>
                <StatusBadge status={a.enabled ? "success" : "failed"} />
              </div>
            </div>
          ))}
        </div>
      </Section>
    </div>
  );
}
