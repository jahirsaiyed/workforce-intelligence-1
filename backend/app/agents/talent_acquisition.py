"""Talent-acquisition agent (BRD FR-30, Journey 3) — job-description generation.

Generates a structured JD for a backfill or new growth role from O*NET role
requirements, and supports a "tighten" pass when too many candidates match.
"""
from __future__ import annotations

from typing import Any

from app.agents.base import AgentContext, register_agent
from app.schemas import AgentResult, GeneratedJobDescription
from app.tools.compass_client import generate_json
from app.tools.onet import get_onet

_JD_SYS = (
    "Write a concise, inclusive job description. Return strict JSON: "
    '{"summary": str, "responsibilities": [str], "required_skills": [str], "nice_to_have": [str]}. '
    "Avoid any protected-attribute or biased language."
)


def _sample_jd(prompt: str, system: str) -> dict[str, Any]:
    role = prompt.split("ROLE:", 1)[-1].split("\n")[0].strip()
    return {
        "summary": f"We are hiring a {role} to drive impact across the team.",
        "responsibilities": [
            f"Own core {role} deliverables and outcomes",
            "Collaborate cross-functionally with stakeholders",
            "Continuously improve processes and quality",
        ],
        "required_skills": [], "nice_to_have": [],
    }


@register_agent("JobDescriptionGeneratorAgent")
def run(blackboard, ctx: AgentContext) -> AgentResult:
    cfg = ctx.config or {}
    plan = blackboard.artifact("workforce_plan") or {}
    role = (blackboard.inputs.get("role_need") or blackboard.inputs.get("target_role")
            or blackboard.get("future_target_role") or (plan.get("future_roles") or [""])[0] or "Specialist")
    jd_type = blackboard.inputs.get("jd_type", "growth" if plan else "backfill")
    tighten = bool(cfg.get("tighten"))

    onet = get_onet()
    occ = onet.role_requirements(role) or {}
    req_skills = [s["name"] for s in occ.get("skills", [])]
    # When tightening, demand the higher-level skills as "required" and add seniority.
    if tighten:
        req_skills = [s["name"] for s in occ.get("skills", []) if int(s.get("level", 3)) >= 4] or req_skills

    data, res = generate_json(f"ROLE: {role}\nTYPE: {jd_type}\nKEY SKILLS: {', '.join(req_skills)}",
                              system=_JD_SYS, sample_fn=_sample_jd)
    blackboard.add_tokens(res.total_tokens)

    jd = GeneratedJobDescription(
        role=occ.get("title", role), jd_type=jd_type,
        summary=data.get("summary", f"{role} role."),
        responsibilities=data.get("responsibilities", []) or [],
        required_skills=data.get("required_skills") or req_skills,
        nice_to_have=data.get("nice_to_have", []) or [],
        tightened=tighten,
        confidence=0.75,
    )
    if tighten and "5+ years experience" not in jd.responsibilities:
        jd.responsibilities.append("5+ years of directly relevant experience (tightened criteria)")
    blackboard.put_artifact("generated_job_description", jd.model_dump())
    return AgentResult(
        agent="JobDescriptionGeneratorAgent", action="generate_job_description",
        output={"role": jd.role, "type": jd.jd_type, "tightened": tighten,
                "required_skills": len(jd.required_skills)},
        summary=f"Generated {'tightened ' if tighten else ''}{jd_type} JD for '{jd.role}' "
                f"({len(jd.responsibilities)} responsibilities, {len(jd.required_skills)} required skills).",
        confidence=0.75, status="success", target_agent="ReporterAgent",
    )
