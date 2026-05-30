"""Retention agent — flags retention-risk signals and suggests mobility (fair, no protected attrs)."""
from __future__ import annotations

from app.agents.base import AgentContext, register_agent
from app.schemas import AgentResult, RetentionInsight


@register_agent("RetentionAgent")
def run(blackboard, ctx: AgentContext) -> AgentResult:
    profile = blackboard.artifact("candidate_profile") or {}
    gaps = (blackboard.artifact("skill_gap_report") or {}).get("gaps", [])
    matches = (blackboard.artifact("job_match_ranking") or {}).get("matches", [])

    signals: list[str] = []
    score = 0.2
    high_gaps = [g for g in gaps if g.get("priority") == "high"]
    if high_gaps:
        signals.append(f"{len(high_gaps)} high-priority skill gaps may reduce role satisfaction.")
        score += 0.15
    if profile.get("years_experience", 0) >= 8 and len(matches) >= 3:
        signals.append("Highly experienced with many lateral matches → external-mobility flight risk.")
        score += 0.2
    if not blackboard.artifact("career_plan", {}).get("actions"):
        signals.append("No clear development plan in place.")
        score += 0.1
    if not signals:
        signals.append("No notable retention-risk signals detected from available data.")

    risk_level = "high" if score >= 0.5 else "medium" if score >= 0.35 else "low"
    mobility = [m["role"] for m in matches[:2]]
    insight = RetentionInsight(
        risk_level=risk_level, risk_score=round(min(score, 0.95), 2), signals=signals,
        mobility_suggestions=mobility,
        recommended_actions=[
            "Discuss a personalized development plan in the next 1:1.",
            "Offer an internal gig or stretch assignment aligned to strengths.",
        ],
        confidence=0.7,
    )
    blackboard.put_artifact("retention_insight", insight.model_dump())
    return AgentResult(
        agent="RetentionAgent", action="retention_signals",
        output={"risk_level": risk_level, "risk_score": insight.risk_score},
        summary=f"Retention risk: {risk_level} ({insight.risk_score}); {len(signals)} signal(s).",
        confidence=0.7, status="success", target_agent="RiskSafetyAgent",
    )
