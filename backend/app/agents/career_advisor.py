"""Career Advisor — builds a development pathway; long reasoning via the Markovian engine."""
from __future__ import annotations

from typing import Any

from app.agents.base import AgentContext, register_agent
from app.engines.markovian.orchestrator import run_long_task
from app.schemas import AgentResult, CareerPlan, LearningAction


def _sample_pathway(prompt: str, system: str) -> str:
    return (
        "Step 1: Close highest-priority skill gaps via targeted courses. "
        "Step 2: Take a stretch assignment applying the new skills. "
        "Step 3: Seek mentorship from a senior in the target role. "
        "Therefore the candidate can progress within 12 months. [TASK_COMPLETE]"
    )


@register_agent("CareerAdvisorAgent")
def run(blackboard, ctx: AgentContext) -> AgentResult:
    profile = blackboard.artifact("candidate_profile") or {}
    gaps_report = blackboard.artifact("skill_gap_report") or {}
    matches = (blackboard.artifact("job_match_ranking") or {}).get("matches", [])
    target_roles = [m["role"] for m in matches[:3]] or ([gaps_report.get("target_role")] if gaps_report.get("target_role") else [])
    gap_skills = [g["skill"] for g in gaps_report.get("gaps", [])]

    mem_ctx = ctx.memory_context("career development pathway recommendations")
    goal = (f"Design a 12-month career development pathway for a candidate targeting "
            f"{', '.join(target_roles) or 'a suitable next role'}. Address skill gaps: "
            f"{', '.join(gap_skills) or 'none significant'}.")
    long = run_long_task(goal, memory_context=mem_ctx, run_id=ctx.run_id,
                         agent_id="CareerAdvisorAgent", sample_fn=_sample_pathway)
    blackboard.add_tokens(long["tokens_used"], long["tokens_saved"])

    actions = [LearningAction(skill=s, action=f"Targeted learning to raise {s} proficiency",
                              resource_type="course", duration="4-8 weeks") for s in gap_skills[:5]]
    if not actions:
        actions = [LearningAction(skill="Leadership", action="Lead a cross-functional initiative",
                                  resource_type="gig", duration="1 quarter")]

    plan = CareerPlan(
        current_role=profile.get("headline", "") or "Current role",
        target_roles=target_roles or ["Best-fit role"],
        pathway=[ln.strip() for ln in long["content"].replace("Therefore", "").split(".") if ln.strip()][:5],
        actions=actions, horizon_months=12,
        confidence=0.78,
    )
    blackboard.put_artifact("career_plan", plan.model_dump())
    return AgentResult(
        agent="CareerAdvisorAgent", action="career_pathway",
        output={"target_roles": plan.target_roles, "efficiency_pct": round(long["efficiency_pct"], 1)},
        summary=(f"Pathway to {', '.join(plan.target_roles[:2])} with {len(actions)} actions "
                 f"(Markovian saved {long['tokens_saved']} tok, {long['efficiency_pct']:.0f}% eff)."),
        confidence=0.78, status="success", target_agent="RetentionAgent",
    )
