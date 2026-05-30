"use client";

import { Trace } from "@/lib/api";
import { StatusBadge } from "./ui";

export default function TraceViewer({ traces }: { traces: Trace[] }) {
  return (
    <div className="space-y-1 max-h-[520px] overflow-auto pr-2">
      {traces.length === 0 && <div className="text-slate-500 text-sm">No trace events yet.</div>}
      {traces.map((t, i) => (
        <div key={i} className="trace-line flex items-start gap-2 border-b border-edge/50 py-1.5">
          <span className="text-slate-500 w-16 shrink-0">
            {t.retry_count > 0 ? `↻${t.retry_count}` : ""}
          </span>
          <span className="text-accent2 w-44 shrink-0 truncate">{t.agent_name}</span>
          <span className="text-slate-400 w-40 shrink-0 truncate">{t.action}</span>
          <span className="flex-1 text-slate-200">
            {t.output_summary}
            {t.target_agent && <span className="text-indigo-300"> → {t.target_agent}</span>}
          </span>
          <span className="w-12 shrink-0 text-right text-slate-400">{(t.confidence ?? 0).toFixed(2)}</span>
          <StatusBadge status={t.status} />
        </div>
      ))}
    </div>
  );
}
