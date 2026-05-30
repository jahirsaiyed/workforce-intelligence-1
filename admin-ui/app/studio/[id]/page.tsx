"use client";

import "reactflow/dist/style.css";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useParams } from "next/navigation";
import ReactFlow, { Background, Controls, MarkerType, Node, Edge } from "reactflow";
import { api } from "@/lib/api";
import { Section, StatusBadge } from "@/components/ui";

const TYPE_COLOR: Record<string, string> = {
  start: "#34d399", end: "#94a3b8", agent_step: "#6366f1", evaluator: "#fbbf24",
  approval_gate: "#22d3ee", branch: "#a78bfa", escalation: "#f87171",
  parallel: "#818cf8", tool_step: "#64748b", connector_action: "#64748b",
};

function layout(nodes: any[], edges: any[]): { rfNodes: Node[]; rfEdges: Edge[] } {
  // simple layered layout by BFS depth from 'start'
  const depth: Record<string, number> = {};
  const adj: Record<string, string[]> = {};
  edges.forEach((e) => { (adj[e.from] ||= []).push(e.to); });
  const start = nodes.find((n) => n.type === "start")?.id || nodes[0]?.id;
  const q = [start]; depth[start] = 0;
  while (q.length) {
    const cur = q.shift()!;
    for (const nx of adj[cur] || []) {
      if (depth[nx] === undefined) { depth[nx] = depth[cur] + 1; q.push(nx); }
    }
  }
  const perDepth: Record<number, number> = {};
  const rfNodes: Node[] = nodes.map((n) => {
    const d = depth[n.id] ?? 0;
    const col = perDepth[d] = (perDepth[d] ?? 0) + 1;
    return {
      id: n.id,
      data: { label: `${n.label || n.agent || n.type}\n(${n.type})` },
      position: { x: 80 + ((col - 1) % 2) * 280, y: d * 120 + 20 },
      style: {
        background: "#11182e", color: "#e5e9f5",
        border: `2px solid ${TYPE_COLOR[n.type] || "#1f2a44"}`,
        borderRadius: 12, fontSize: 12, width: 220, whiteSpace: "pre-line", padding: 8,
      },
    };
  });
  const rfEdges: Edge[] = edges.map((e, i) => {
    const revise = e.condition === "needs_revision";
    return {
      id: `e${i}`, source: e.from, target: e.to,
      label: e.condition || "", animated: revise,
      style: { stroke: revise ? "#f87171" : "#475569" },
      labelStyle: { fill: revise ? "#f87171" : "#94a3b8", fontSize: 10 },
      markerEnd: { type: MarkerType.ArrowClosed, color: revise ? "#f87171" : "#475569" },
    };
  });
  return { rfNodes, rfEdges };
}

export default function Builder() {
  const { id } = useParams<{ id: string }>();
  const [wf, setWf] = useState<any>(null);
  const [result, setResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => { api.workflow(id).then(setWf).catch(() => {}); }, [id]);

  const { rfNodes, rfEdges } = useMemo(
    () => (wf ? layout(wf.nodes, wf.edges) : { rfNodes: [], rfEdges: [] }),
    [wf]
  );

  const testRun = useCallback(async () => {
    setBusy(true);
    try {
      const body = wf.workstream === "workforce_intelligence"
        ? { resume_text: "Sandbox Candidate\nSkills: Python, SQL, Statistics, Communication.", target_role: "Data Analyst" }
        : { inputs: { question: "sandbox test" } };
      const r = await api.runWorkflow(id, body);
      setResult(r);
    } finally { setBusy(false); }
  }, [id, wf]);

  if (!wf) return <div className="text-slate-400">Loading workflow…</div>;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">{wf.name}</h1>
          <p className="text-slate-400 text-sm">{wf.workstream} · v{wf.version} · triggers: {(wf.trigger_types || []).join(", ")}</p>
        </div>
        <button onClick={testRun} disabled={busy} className="btn-primary">
          {busy ? "Running sandbox…" : "▶ Test run (sandbox)"}
        </button>
      </div>

      <div className="card p-0 overflow-hidden" style={{ height: 560 }}>
        <ReactFlow nodes={rfNodes} edges={rfEdges} fitView proOptions={{ hideAttribution: true }}>
          <Background color="#1f2a44" gap={20} />
          <Controls />
        </ReactFlow>
      </div>

      {result && (
        <Section title="Sandbox Result">
          <div className="flex items-center gap-3 text-sm">
            <StatusBadge status={result.status} />
            confidence {result.confidence} · agents {result.agent_collaboration.agents_invoked.length} ·
            loops {result.agent_collaboration.feedback_loops} · approvals {result.agent_collaboration.approvals}
          </div>
        </Section>
      )}
    </div>
  );
}
