"""Reporter — synthesizes the final, evidence-backed output with confidence + limitations."""
from __future__ import annotations

from statistics import mean

from app.agents.base import AgentContext, register_agent
from app.schemas import AgentResult


@register_agent("ReporterAgent")
def run(blackboard, ctx: AgentContext) -> AgentResult:
    a = blackboard.artifacts
    # Known structured artifacts across all workstreams (WI + agentification + planning).
    known = [
        "triage",
        "candidate_profile", "skill_gap_report", "job_match_ranking", "career_plan",
        "retention_insight", "job_description_profile", "consolidated_role",
        "task_agent_matches", "agentification_score", "workforce_plan",
        "internal_candidates", "generated_job_description",
    ]
    confidences = [a[k].get("confidence", 0) for k in known
                   if isinstance(a.get(k), dict) and a[k].get("confidence")]
    overall = round(mean(confidences), 2) if confidences else 0.5

    limitations = [
        "Outputs are decision-support; final people decisions remain human-led.",
        "Skill mapping uses an O*NET subset in sample mode; production uses the full taxonomy.",
    ]
    if blackboard.metrics.get("fallback_used"):
        limitations.append("Resume parsed with heuristic fallback (model unavailable).")
    for f in blackboard.flags:
        limitations.append(f"Fairness: {f['detail']}")

    result = {k: a.get(k) for k in known if a.get(k)}
    blackboard.put_artifact("final_report", result)
    blackboard.set("_overall_confidence", overall)
    blackboard.set("_limitations", limitations)

    return AgentResult(
        agent="ReporterAgent", action="approve_final",
        output={"sections": [k for k, v in result.items() if v]},
        summary=f"Final report synthesized ({len([v for v in result.values() if v])} sections, "
                f"overall confidence {overall}).",
        confidence=overall, status="success",
    )
