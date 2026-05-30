"""Workforce-planning agents (BRD FR-22..26, Journey 2).

WorkforcePlanner: strategic growth inputs → future roles + future skills (+ a light
2-yr headcount estimate). InternalCandidateMatcher: score the internal employee
pool against future requirements → ready / needs-training / not-suitable bands.
"""
from __future__ import annotations

import re

from app.agents.base import AgentContext, register_agent
from app.engines.world_model.store import world_model
from app.schemas import (
    AgentResult,
    FutureSkillRequirement,
    HeadcountScenario,
    InternalCandidateMatch,
    InternalCandidateReport,
    WorkforcePlan,
)
from app.tools.employee_pool import load_employees
from app.tools.onet import get_onet


def _growth_factor(text: str) -> tuple[float, str]:
    low = text.lower()
    if "double" in low:
        return 2.0, "doubling targeted"
    if "triple" in low:
        return 3.0, "tripling targeted"
    m = re.search(r"(\d{1,3})\s*%", low)
    if m:
        pct = int(m.group(1)) / 100
        return 1 + pct, f"{m.group(1)}% growth targeted"
    return 1.2, "default ~20% growth assumption"


@register_agent("WorkforcePlannerAgent")
def planner(blackboard, ctx: AgentContext) -> AgentResult:
    growth = (blackboard.inputs.get("growth_inputs") or blackboard.inputs.get("strategic_inputs")
              or blackboard.inputs.get("text") or "")
    if not growth.strip():
        return AgentResult(agent="WorkforcePlannerAgent", action="plan_workforce",
                           summary="No strategic growth inputs provided.", status="failed", confidence=0.2)

    onet = get_onet()
    # Future roles implied by the growth narrative (embedding match over the text).
    role_matches = onet.match_roles([growth], top_n=3)
    future_roles = [m["role"] for m in role_matches]

    # Aggregate required skills of those roles → future skill requirements.
    seen: dict[str, int] = {}
    for m in role_matches:
        occ = onet.role_requirements(m["role"]) or {}
        for s in occ.get("skills", []):
            seen[s["name"]] = max(seen.get(s["name"], 0), int(s.get("level", 3)))
    future_skills = [
        FutureSkillRequirement(skill=name, reason="required by targeted future roles",
                               priority="high" if lvl >= 4 else "medium")
        for name, lvl in sorted(seen.items(), key=lambda kv: -kv[1])[:10]
    ]

    factor, rationale = _growth_factor(growth)
    current = len(load_employees())
    headcount = HeadcountScenario(horizon_months=24, current_headcount=current,
                                  projected_headcount=round(current * factor),
                                  rationale=f"{rationale}; projection over 24 months (Release-2 modelling).")

    plan = WorkforcePlan(growth_summary=growth[:200], future_roles=future_roles,
                         future_skills=future_skills, headcount=headcount, confidence=0.72)
    blackboard.put_artifact("workforce_plan", plan.model_dump())
    blackboard.set("future_target_role", future_roles[0] if future_roles else "")
    for r in future_roles:
        world_model.upsert_entity(etype="future_role", name=r, run_id=ctx.run_id,
                                  agent_id="WorkforcePlannerAgent")
    return AgentResult(
        agent="WorkforcePlannerAgent", action="plan_workforce",
        output={"future_roles": future_roles, "future_skills": len(future_skills),
                "projected_headcount": headcount.projected_headcount},
        summary=f"Future roles: {', '.join(future_roles[:3])}; {len(future_skills)} future skills; "
                f"headcount {current}→{headcount.projected_headcount} over 24m.",
        confidence=0.72, status="success", target_agent="InternalCandidateMatcherAgent",
    )


@register_agent("InternalCandidateMatcherAgent")
def internal_matcher(blackboard, ctx: AgentContext) -> AgentResult:
    plan = blackboard.artifact("workforce_plan") or {}
    target = (blackboard.get("future_target_role") or blackboard.inputs.get("target_role")
              or (plan.get("future_roles") or [""])[0])
    onet = get_onet()
    occ = onet.role_requirements(target) if target else None
    if not occ:
        return AgentResult(agent="InternalCandidateMatcherAgent", action="match_internal_candidates",
                           summary="No target future role to match against.", status="failed", confidence=0.3)

    required = [s["name"] for s in occ.get("skills", [])]
    req_lower = {r.lower() for r in required}
    candidates = []
    for emp in load_employees():
        have = {s.lower() for s in emp.get("skills", [])}
        covered = req_lower & have
        coverage = len(covered) / (len(req_lower) or 1)
        missing = [r for r in required if r.lower() not in have]
        band = "ready" if coverage >= 0.8 else "needs_training" if coverage >= 0.5 else "not_suitable"
        candidates.append(InternalCandidateMatch(
            name=emp["name"], current_role=emp.get("current_role", ""),
            coverage_pct=round(coverage * 100, 1), band=band, missing_skills=missing,
            rationale=f"{len(covered)}/{len(required)} required skills for {occ['title']}.",
        ))
    candidates.sort(key=lambda c: c.coverage_pct, reverse=True)
    relevant = [c for c in candidates if c.band != "not_suitable"]
    report = InternalCandidateReport(
        target_role=occ["title"], candidates=relevant,
        ready_count=sum(1 for c in relevant if c.band == "ready"),
        needs_training_count=sum(1 for c in relevant if c.band == "needs_training"),
        confidence=0.75,
    )
    blackboard.put_artifact("internal_candidates", report.model_dump())
    return AgentResult(
        agent="InternalCandidateMatcherAgent", action="match_internal_candidates",
        output={"target_role": occ["title"], "ready": report.ready_count,
                "needs_training": report.needs_training_count},
        summary=f"For '{occ['title']}': {report.ready_count} ready, {report.needs_training_count} "
                f"close-match (need training), out of {len(load_employees())} employees.",
        confidence=0.75, status="success", target_agent="RiskSafetyAgent",
    )
