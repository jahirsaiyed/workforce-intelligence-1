"""Enterprise agentification rollup (BRD FR-16, BO-04 — Release 2).

Aggregates per-role agentification runs into a company-wide view: overall
coverage, automatable / agent-supported / manual distribution, per-role
breakdown, and the most common unsupported tasks (automation opportunities).
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Any

from app.store.db import get_session
from app.store.models import WorkstreamRun
from sqlmodel import select


def _norm(task: str) -> str:
    return re.sub(r"\s+", " ", task.strip().lower())[:80]


def compute_enterprise_agentification() -> dict[str, Any]:
    with get_session() as s:
        runs = s.exec(
            select(WorkstreamRun).where(WorkstreamRun.workstream == "agentification")
        ).all()

    scores = []
    for r in runs:
        sc = (r.result or {}).get("agentification_score")
        if isinstance(sc, dict) and sc.get("total_tasks"):
            scores.append(sc)

    if not scores:
        return {"roles_assessed": 0, "overall_coverage_pct": 0.0, "tasks_total": 0,
                "distribution": {}, "by_role": [], "top_unsupported": []}

    total = sum(s["total_tasks"] for s in scores)
    auto = sum(round(s.get("automatable_pct", 0) / 100 * s["total_tasks"]) for s in scores)
    agent = sum(round(s.get("agent_supported_pct", 0) / 100 * s["total_tasks"]) for s in scores)
    manual = max(0, total - auto - agent)

    # Per-role aggregation (group by role title).
    by_role_acc: dict[str, list[dict]] = defaultdict(list)
    for s in scores:
        by_role_acc[s.get("role_title", "Unknown")].append(s)
    by_role = []
    for role, items in by_role_acc.items():
        t = sum(i["total_tasks"] for i in items)
        cov = sum(i.get("coverage_pct", 0) for i in items) / len(items)
        by_role.append({
            "role": role, "assessments": len(items), "tasks": t,
            "coverage_pct": round(cov, 1),
            "manual_pct": round(sum(i.get("manual_pct", 0) for i in items) / len(items), 1),
        })
    by_role.sort(key=lambda x: x["coverage_pct"], reverse=True)

    unsupported = Counter()
    for s in scores:
        for t in s.get("unsupported_tasks", []):
            unsupported[_norm(t)] += 1
    top_unsupported = [{"task": t, "count": n} for t, n in unsupported.most_common(10)]

    return {
        "roles_assessed": len(scores),
        "overall_coverage_pct": round(sum(s.get("coverage_pct", 0) for s in scores) / len(scores), 1),
        "tasks_total": total,
        "distribution": {
            "automatable_pct": round(auto / total * 100, 1),
            "agent_supported_pct": round(agent / total * 100, 1),
            "manual_pct": round(manual / total * 100, 1),
        },
        "by_role": by_role,
        "top_unsupported": top_unsupported,
    }
