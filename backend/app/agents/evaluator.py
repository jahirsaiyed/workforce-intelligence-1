"""Evaluator / Critic — validates an upstream artifact and can send work back.

Authority to request revision drives the back-and-forth loop. It checks the
target artifact's confidence/completeness and, within a revision budget, returns
status=needs_revision so the engine routes back to the producing agent.
"""
from __future__ import annotations

from app.agents.base import AgentContext, register_agent
from app.schemas import AgentResult


@register_agent("EvaluatorAgent")
def run(blackboard, ctx: AgentContext) -> AgentResult:
    cfg = ctx.config or {}
    target_artifact = cfg.get("target_artifact", "candidate_profile")
    threshold = float(cfg.get("threshold", 0.8))
    max_revisions = int(cfg.get("max_revisions", 1))
    revise_target = cfg.get("revise_target", "ResumeAnalyzerAgent")

    art = blackboard.artifact(target_artifact)
    counter_key = f"_revisions_{target_artifact}"
    revisions = blackboard.get(counter_key, 0)

    if not art:
        return AgentResult(agent="EvaluatorAgent", action="evaluate",
                           summary=f"No '{target_artifact}' to evaluate.", status="failed", confidence=0.3)

    conf = float(art.get("confidence", 1.0))
    # Completeness heuristic for the candidate profile.
    incomplete = target_artifact == "candidate_profile" and len(art.get("skills", [])) < 3

    if (conf < threshold or incomplete) and revisions < max_revisions:
        blackboard.set(counter_key, revisions + 1)
        blackboard.metrics["feedback_loops"] += 1
        blackboard.message("EvaluatorAgent", revise_target,
                           f"'{target_artifact}' confidence {conf:.2f} below {threshold}; please revise.")
        return AgentResult(
            agent="EvaluatorAgent", action="critique_output",
            output={"target_artifact": target_artifact, "confidence": conf},
            summary=f"'{target_artifact}' weak (conf {conf:.2f}); requesting revision from {revise_target}.",
            confidence=0.6, status="needs_revision", target_agent=revise_target,
        )

    return AgentResult(
        agent="EvaluatorAgent", action="approve_output",
        output={"target_artifact": target_artifact, "confidence": conf},
        summary=f"'{target_artifact}' validated (conf {conf:.2f}).",
        confidence=0.85, status="success",
    )
