"""Job Matcher — ranks O*NET occupations by embedding fit + requirement coverage."""
from __future__ import annotations

from app.agents.base import AgentContext, register_agent
from app.engines.world_model.store import world_model
from app.schemas import AgentResult, JobMatch, JobMatchRanking
from app.tools.onet import get_onet


@register_agent("JobMatcherAgent")
def run(blackboard, ctx: AgentContext) -> AgentResult:
    profile = blackboard.artifact("candidate_profile")
    if not profile:
        return AgentResult(agent="JobMatcherAgent", action="match_roles",
                           summary="No candidate profile available.", status="failed", confidence=0.2)
    skills = [s["name"] for s in profile["skills"]]
    onet = get_onet()
    ranked = onet.match_roles(skills, top_n=5)
    matches = [JobMatch(**r) for r in ranked]
    ranking = JobMatchRanking(matches=matches, confidence=0.8 if matches else 0.4)
    blackboard.put_artifact("job_match_ranking", ranking.model_dump())

    cand = profile.get("candidate_id")
    if cand:
        for m in matches[:3]:
            rid = world_model.upsert_entity(etype="occupation", name=m.role, run_id=ctx.run_id,
                                            agent_id="JobMatcherAgent", properties={"onet": m.onet_id})
            world_model.add_relationship(cand, rid, "fits_role", properties={"score": m.score},
                                         run_id=ctx.run_id, agent_id="JobMatcherAgent")
    top = matches[0].role if matches else "n/a"
    return AgentResult(
        agent="JobMatcherAgent", action="match_roles",
        output={"top_role": top, "count": len(matches)},
        summary=f"Top match: {top} ({matches[0].score if matches else 0:.2f}); ranked {len(matches)} roles.",
        confidence=ranking.confidence, status="success", target_agent="EvaluatorAgent",
    )
