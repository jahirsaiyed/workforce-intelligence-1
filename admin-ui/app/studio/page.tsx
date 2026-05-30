"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { Section, StatusBadge } from "@/components/ui";

export default function StudioList() {
  const [workflows, setWorkflows] = useState<any[]>([]);
  useEffect(() => { api.workflows().then(setWorkflows).catch(() => {}); }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Studio — Workflow Builder</h1>
        <p className="text-slate-400 text-sm">Visually design work streams: agent steps, evaluators, branches, approvals, escalations.</p>
      </div>
      <Section title="Workflow Templates (clone & edit)">
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
          {workflows.map((w) => (
            <Link key={w.id} href={`/studio/${w.id}`} className="rounded-xl border border-edge bg-ink/40 p-4 hover:border-accent transition">
              <div className="flex items-center justify-between">
                <div className="font-semibold">{w.name}</div>
                <StatusBadge status={w.status} />
              </div>
              <div className="text-xs text-slate-500 mt-1">{w.workstream}</div>
              <p className="text-xs text-slate-400 mt-2 line-clamp-2">{w.description}</p>
              <div className="text-xs text-slate-500 mt-3">{w.nodes} nodes · {w.edges} edges</div>
            </Link>
          ))}
        </div>
      </Section>
    </div>
  );
}
