"use client";

import React from "react";

export function Kpi({ label, value, sub }: { label: string; value: React.ReactNode; sub?: string }) {
  return (
    <div className="card">
      <div className="text-xs uppercase tracking-wide text-slate-400">{label}</div>
      <div className="mt-1 text-3xl font-bold">{value}</div>
      {sub && <div className="text-xs text-slate-500 mt-1">{sub}</div>}
    </div>
  );
}

const STATUS_COLOR: Record<string, string> = {
  success: "bg-good/20 text-good",
  completed: "bg-good/20 text-good",
  needs_revision: "bg-warn/20 text-warn",
  flagged: "bg-warn/20 text-warn",
  awaiting_approval: "bg-accent2/20 text-accent2",
  failed: "bg-bad/20 text-bad",
  paused: "bg-accent2/20 text-accent2",
};

export function StatusBadge({ status }: { status: string }) {
  return <span className={`badge ${STATUS_COLOR[status] || "bg-slate-600/30 text-slate-300"}`}>{status}</span>;
}

export function Section({ title, children, right }: { title: string; children: React.ReactNode; right?: React.ReactNode }) {
  return (
    <div className="card">
      <div className="flex items-center justify-between mb-3">
        <h2 className="font-semibold">{title}</h2>
        {right}
      </div>
      {children}
    </div>
  );
}
