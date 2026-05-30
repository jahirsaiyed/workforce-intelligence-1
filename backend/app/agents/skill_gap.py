"""Skill Gap agent — compares the candidate profile against target-role O*NET reqs."""
from __future__ import annotations

from app.agents.base import AgentContext, register_agent
from app.engines.world_model.store import world_model
from app.schemas import AgentResult, SkillGap, SkillGapReport
from app.tools.onet import get_onet


def _priority(gap: int) -> str:
    return "high" if gap >= 3 else "medium" if gap == 2 else "low"


@register_agent("SkillGapAgent")
def run(blackboard, ctx: AgentContext) -> AgentResult:
    profile = blackboard.artifact("candidate_profile")
    if not profile:
        return AgentResult(agent="SkillGapAgent", action="identify_skill_gaps",
                           summary="No candidate profile available.", status="failed", confidence=0.2)

    target_role = blackboard.inputs.get("target_role") or ""
    onet = get_onet()
    have = {s["name"].lower(): int(s.get("proficiency", 3)) for s in profile["skills"]}

    occ = onet.role_requirements(target_role) if target_role else None
    if occ is None:
        # No explicit target → use the top job match as the target later; report skills only.
        report = SkillGapReport(target_role=target_role or "(unspecified)", matched_skills=list(have.keys()),
                                gaps=[], coverage_pct=0.0, confidence=0.5)
        blackboard.put_artifact("skill_gap_report", report.model_dump())
        return AgentResult(agent="SkillGapAgent", action="identify_skill_gaps",
                           output={"target": target_role}, summary="No O*NET target role matched; "
                           "deferring gap analysis to matched role.", confidence=0.5,
                           status="success", target_agent="JobMatcherAgent")

    matched, gaps = [], []
    weighted_gap_total = 0.0
    weighted_max = 0.0
    for req in occ.get("skills", []):
        req_lvl = int(req.get("level", 3))
        cur = have.get(req["name"].lower(), 0)
        present = req["name"].lower() in have
        if present:
            matched.append(req["name"])  # skill is covered (present), even if developing
        # FR-35: weight critical (higher-required) skills more heavily.
        weight = req_lvl / 5.0
        weighted_max += req_lvl * weight
        if cur < req_lvl:
            gap = req_lvl - cur
            weighted_gap = round(gap * weight, 2)
            weighted_gap_total += weighted_gap
            prio = _priority(gap) if present else ("high" if req_lvl >= 4 else "medium")
            gaps.append(SkillGap(skill=req["name"], required_level=req_lvl, current_level=cur,
                                 gap=gap, weight=round(weight, 2), weighted_gap=weighted_gap, priority=prio))
    total = len(occ.get("skills", [])) or 1
    # Coverage = share of required skills the candidate already has (at any level).
    coverage = len(matched) / total * 100
    weighted_coverage = (1 - weighted_gap_total / weighted_max) * 100 if weighted_max else 0.0

    report = SkillGapReport(
        target_role=occ["title"], onet_occupation=occ["code"], matched_skills=matched,
        gaps=gaps, coverage_pct=round(coverage, 1),
        weighted_coverage_pct=round(max(0.0, weighted_coverage), 1), confidence=0.8,
    )
    blackboard.put_artifact("skill_gap_report", report.model_dump())

    # World model: role + gap relationships.
    cand = profile.get("candidate_id")
    role_id = world_model.upsert_entity(etype="occupation", name=occ["title"], run_id=ctx.run_id,
                                        agent_id="SkillGapAgent", properties={"onet": occ["code"]})
    if cand:
        for g in gaps:
            sid = world_model.upsert_entity(etype="skill", name=g.skill, run_id=ctx.run_id)
            world_model.add_relationship(cand, sid, "gap_to",
                                         properties={"gap": g.gap, "role": occ["title"]},
                                         run_id=ctx.run_id, agent_id="SkillGapAgent")

    return AgentResult(
        agent="SkillGapAgent", action="identify_skill_gaps",
        output={"coverage_pct": report.coverage_pct, "gap_count": len(gaps)},
        summary=f"Role '{occ['title']}': {len(matched)}/{total} matched ({coverage:.0f}% coverage), "
                f"{len(gaps)} gaps ({sum(1 for g in gaps if g.priority=='high')} high).",
        confidence=0.8, status="success", target_agent="CareerAdvisorAgent",
    )
