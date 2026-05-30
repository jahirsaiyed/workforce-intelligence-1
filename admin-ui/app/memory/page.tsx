"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Kpi, Section } from "@/components/ui";

export default function MemoryPage() {
  const [world, setWorld] = useState<any>(null);
  const [mem, setMem] = useState<any>(null);
  useEffect(() => {
    api.worldEntities().then(setWorld).catch(() => {});
    api.memory().then(setMem).catch(() => {});
  }, []);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Memory & World Model</h1>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <Kpi label="World Entities" value={world?.stats?.entities ?? "—"} />
        <Kpi label="Relationships" value={world?.stats?.relationships ?? "—"} />
        <Kpi label="Memories" value={mem?.stats?.total ?? "—"} />
        <Kpi label="Ledger Entries" value={mem?.stats?.ledger?.entries ?? "—"} />
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Section title="World Model — Canonical Entities">
          <div className="space-y-1 max-h-[420px] overflow-auto">
            {(world?.entities || []).map((e: any) => (
              <div key={e.id} className="flex items-center justify-between text-sm border-b border-edge/40 py-1">
                <span>{e.name}</span>
                <span className="text-xs text-slate-500">{e.type} · seen {e.mention_count}×</span>
              </div>
            ))}
          </div>
        </Section>
        <Section title="H-MEM — Recent Memories">
          <div className="space-y-1 max-h-[420px] overflow-auto">
            {(mem?.memories || []).slice(0, 40).map((m: any) => (
              <div key={m.id} className="text-xs border-b border-edge/40 py-1">
                <span className="text-accent2">[{m.layer}]</span> {m.content}
              </div>
            ))}
          </div>
        </Section>
      </div>
    </div>
  );
}
