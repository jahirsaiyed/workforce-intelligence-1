"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api, streamEvents, Trace } from "@/lib/api";
import { Kpi, Section, StatusBadge } from "@/components/ui";
import TraceViewer from "@/components/TraceViewer";

export default function Dashboard() {
  const [metrics, setMetrics] = useState<any>(null);
  const [runs, setRuns] = useState<any[]>([]);
  const [live, setLive] = useState<Trace[]>([]);
  const [err, setErr] = useState<string>("");

  useEffect(() => {
    api.metrics().then(setMetrics).catch((e) => setErr(String(e)));
    api.runs().then(setRuns).catch(() => {});
    const stop = streamEvents((t) => setLive((p) => [...p.slice(-80), t]));
    return stop;
  }, []);

  return (
    <div className="space-y-6">
      <header className="flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-bold">Operations Dashboard</h1>
          <p className="text-slate-400 text-sm">Autonomous multi-agent HR — live activity & health</p>
        </div>
        <Link href="/workstreams" className="btn-primary">Run a Work Stream</Link>
      </header>

      {err && <div className="card border-bad/50 text-bad text-sm">Backend not reachable at API_BASE — start the backend on :8000. ({err})</div>}

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <Kpi label="Runs" value={metrics?.runs_total ?? "—"} sub={`${metrics?.runs_completed ?? 0} completed`} />
        <Kpi label="Avg Confidence" value={metrics ? metrics.avg_confidence : "—"} />
        <Kpi label="World Entities" value={metrics?.world_model?.entities ?? "—"} sub={`${metrics?.world_model?.relationships ?? 0} relationships`} />
        <Kpi label="Memories" value={metrics?.memory?.total ?? "—"} sub={`Markovian saved ${metrics?.markovian?.total_saved ?? 0} tok`} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Section title="Live Agent Trace (SSE)">
          <TraceViewer traces={live} />
        </Section>

        <Section title="Recent Runs" right={<Link href="/workstreams" className="btn">View all</Link>}>
          <div className="space-y-2">
            {runs.slice(0, 8).map((r) => (
              <Link key={r.id} href={`/runs/${r.id}`} className="flex items-center justify-between rounded-lg border border-edge px-3 py-2 hover:border-accent">
                <div>
                  <div className="text-sm font-medium">{r.workflow_name}</div>
                  <div className="text-xs text-slate-500">{r.workstream} · {r.trace_id}</div>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-xs text-slate-400">{(r.confidence ?? 0).toFixed(2)}</span>
                  <StatusBadge status={r.status} />
                </div>
              </Link>
            ))}
            {runs.length === 0 && <div className="text-slate-500 text-sm">No runs yet.</div>}
          </div>
        </Section>
      </div>
    </div>
  );
}
