"""Planner agent — decomposes the workstream request and delegates subtasks."""
from __future__ import annotations

from app.agents.base import AgentContext, register_agent
from app.schemas import AgentResult


@register_agent("PlannerAgent")
def run(blackboard, ctx: AgentContext) -> AgentResult:
    inp = blackboard.inputs
    target = inp.get("target_role") or "best-fit roles"
    subtasks = [
        "parse_resume", "map_skills_to_onet", "identify_skill_gaps",
        "match_roles", "career_pathway", "retention_signals",
    ]
    blackboard.set("plan", subtasks)
    blackboard.message("PlannerAgent", "ResumeAnalyzerAgent",
                       f"Analyze candidate and evaluate fit for {target}.")
    return AgentResult(
        agent="PlannerAgent", action="decompose_task",
        output={"subtasks": subtasks, "target_role": target},
        summary=f"Decomposed into {len(subtasks)} subtasks targeting '{target}'.",
        confidence=0.92, target_agent="ResumeAnalyzerAgent",
    )
