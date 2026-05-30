"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV = [
  { href: "/", label: "Dashboard", icon: "▦" },
  { href: "/intake", label: "Email Intake", icon: "✉" },
  { href: "/workstreams", label: "Work Streams", icon: "⥃" },
  { href: "/agentification", label: "Agentification", icon: "⚙" },
  { href: "/planning", label: "Workforce Planning", icon: "◷" },
  { href: "/talent", label: "Talent / JD Gen", icon: "✎" },
  { href: "/studio", label: "Studio (Builder)", icon: "✦" },
  { href: "/agents", label: "Agents", icon: "◉" },
  { href: "/integrations", label: "Integrations", icon: "⇄" },
  { href: "/approvals", label: "Approvals", icon: "✓" },
  { href: "/memory", label: "Memory & World", icon: "❖" },
  { href: "/governance", label: "Governance", icon: "⚖" },
];

export default function Sidebar() {
  const path = usePathname();
  return (
    <aside className="w-60 shrink-0 border-r border-edge bg-ink/60 p-4 flex flex-col gap-1">
      <div className="px-2 py-3 mb-2">
        <div className="text-lg font-bold tracking-tight">
          Ascend<span className="text-accent2"> HR</span>
        </div>
        <div className="text-[11px] text-slate-400">Workforce Intelligence Platform</div>
      </div>
      {NAV.map((n) => {
        const active = n.href === "/" ? path === "/" : path.startsWith(n.href);
        return (
          <Link
            key={n.href}
            href={n.href}
            className={`flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition ${
              active ? "bg-accent/20 text-white border border-accent/40" : "text-slate-300 hover:bg-panel"
            }`}
          >
            <span className="text-accent2">{n.icon}</span>
            {n.label}
          </Link>
        );
      })}
      <div className="mt-auto px-2 text-[11px] text-slate-500">
        Use case #9 · Compass · sample-mode safe
      </div>
    </aside>
  );
}
