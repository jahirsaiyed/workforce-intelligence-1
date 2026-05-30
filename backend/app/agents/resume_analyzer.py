"""Resume Analyzer — extracts a structured CandidateProfile and maps skills to O*NET.

Live mode uses the Compass model (strict JSON); SAMPLE_MODE / failure falls back
to the deterministic heuristic parser so capture never drops. Infers a few skills
not explicitly listed (skills-inference, Eightfold-style) with an `inferred` flag.
"""
from __future__ import annotations

from typing import Any

from app.agents.base import AgentContext, register_agent
from app.engines.world_model.store import world_model
from app.schemas import AgentResult, CandidateProfile, ExperienceItem, SkillItem
from app.tools import resume_parser
from app.tools.compass_client import generate_json
from app.tools.onet import get_onet

_SYS = (
    "You are an expert technical recruiter. Extract a structured candidate profile "
    "from the resume. Return strict JSON with keys: name, headline, skills (list of "
    "{name, proficiency 1-5, inferred bool, evidence}), experience (list of "
    "{title, organization, start, end, summary}), education (list), achievements (list), "
    "years_experience (number). Do NOT include contact details. Infer up to 3 likely "
    "skills not explicitly stated and mark them inferred=true."
)

# Simple inference map: presence of skill A implies likely skill B.
_INFERENCE = {
    "Machine Learning": ["Statistics", "Programming"],
    "Data Visualization": ["Communication"],
    "Cloud Computing": ["Linux", "Networking"],
    "Programming": ["Problem Solving", "Version Control"],
    "Recruiting": ["Communication", "Interviewing"],
    "Leadership": ["People Management", "Communication"],
}


def _sample_parse(prompt: str, system: str) -> dict[str, Any]:
    text = prompt.split("RESUME:", 1)[-1]
    parsed = resume_parser.heuristic_parse(text)
    skills = [{"name": s, "proficiency": 3, "inferred": False, "evidence": "stated on resume"}
              for s in parsed["skills"]]
    return {
        "name": parsed["name"], "headline": "", "skills": skills,
        "experience": [], "education": parsed["education"],
        "achievements": [], "years_experience": parsed["years_experience"],
    }


def _infer_skills(skills: list[dict[str, Any]]) -> list[dict[str, Any]]:
    have = {s["name"] for s in skills}
    added = []
    for s in list(skills):
        for implied in _INFERENCE.get(s["name"], []):
            if implied not in have:
                have.add(implied)
                added.append({"name": implied, "proficiency": 2, "inferred": True,
                              "evidence": f"inferred from {s['name']}"})
    return skills + added


@register_agent("ResumeAnalyzerAgent")
def run(blackboard, ctx: AgentContext) -> AgentResult:
    resume_text = blackboard.inputs.get("resume_text") or blackboard.inputs.get("text") or ""
    fallback = False
    if not resume_text.strip():
        return AgentResult(agent="ResumeAnalyzerAgent", action="parse_resume",
                           summary="No resume text provided.", status="failed", confidence=0.2)

    data, res = generate_json(f"RESUME:\n{resume_text[:6000]}", system=_SYS, sample_fn=_sample_parse)
    blackboard.add_tokens(res.total_tokens)
    if res.sample:
        fallback = True
        blackboard.metrics["fallback_used"] = True

    raw_skills = data.get("skills") or []
    if not raw_skills:  # secondary fallback
        fallback = True
        raw_skills = [{"name": s, "proficiency": 3, "inferred": False}
                      for s in resume_parser.heuristic_parse(resume_text)["skills"]]
    raw_skills = _infer_skills(raw_skills)

    onet = get_onet()
    skills: list[SkillItem] = []
    for s in raw_skills:
        mapped = onet.map_skill(s["name"]) or {}
        skills.append(SkillItem(
            name=s["name"], proficiency=int(s.get("proficiency", 3)),
            inferred=bool(s.get("inferred", False)), evidence=s.get("evidence", ""),
            onet_id=mapped.get("onet_id"), onet_name=mapped.get("onet_name"),
        ))

    profile = CandidateProfile(
        name=data.get("name", "Candidate"),
        headline=data.get("headline", ""),
        skills=skills,
        experience=[ExperienceItem(**e) for e in (data.get("experience") or []) if isinstance(e, dict)],
        education=data.get("education", []) or [],
        achievements=data.get("achievements", []) or [],
        years_experience=float(data.get("years_experience", 0) or 0),
        confidence=0.6 if fallback else 0.85,
        source=blackboard.inputs.get("source", "api"),
    )

    # Ground into the World Model.
    cand_id = world_model.upsert_entity(
        etype="candidate", name=profile.name or f"candidate_{ctx.run_id}",
        description=profile.headline, confidence=profile.confidence,
        agent_id="ResumeAnalyzerAgent", run_id=ctx.run_id, source=profile.source,
        embed_text=" ".join(s.name for s in skills),
    )
    profile.candidate_id = cand_id
    for s in skills:
        sid = world_model.upsert_entity(etype="skill", name=s.name, agent_id="ResumeAnalyzerAgent",
                                        run_id=ctx.run_id)
        world_model.add_relationship(cand_id, sid, "has_skill",
                                     properties={"proficiency": s.proficiency, "inferred": s.inferred},
                                     run_id=ctx.run_id, agent_id="ResumeAnalyzerAgent")

    blackboard.put_artifact("candidate_profile", profile.model_dump())
    status = "needs_revision" if profile.confidence < 0.5 else "success"
    return AgentResult(
        agent="ResumeAnalyzerAgent", action="parse_resume",
        output={"candidate_id": cand_id, "skill_count": len(skills)},
        summary=(f"Parsed '{profile.name}': {len(skills)} skills "
                 f"({sum(1 for s in skills if s.inferred)} inferred), "
                 f"{profile.years_experience:g}y exp. {'[fallback] ' if fallback else ''}"),
        confidence=profile.confidence, status=status, target_agent="EvaluatorAgent",
        limitations=["Heuristic parse (model unavailable)"] if fallback else [],
    )
