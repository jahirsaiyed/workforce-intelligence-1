"""Agentification agents (BRD FR-01..FR-17, Journey 1).

Pipeline: RoleProfiler (JD) → WorkActivityAnalyzer (actual tasks) →
RoleRealityComparator (JD vs actual → consolidated profile) → AgentShelfMatcher
(task → agent shelf) → AgentificationScorer (% automatable/agent-supported/manual
+ coverage + unsupported tasks). All offline-capable via sample_fns.
"""
from __future__ import annotations

import re
from typing import Any

from app.agents.base import AgentContext, register_agent
from app.engines.world_model.store import world_model
from app.schemas import (
    AgentificationScore,
    AgentResult,
    ConsolidatedRoleProfile,
    JobDescription,
    TaskAgentMatch,
    TaskItem,
)
from app.tools import resume_parser
from app.tools.agent_shelf import match_task
from app.tools.compass_client import generate_json
from app.tools.embeddings import cosine, embed_one

# Agents whose support implies the task is essentially fully automatable
# vs. agent-assisted (human stays in the loop).
_AUTOMATABLE = {
    "DataEntryAgent", "StatusUpdateAgent", "ApprovalRoutingAgent",
    "SchedulingAgent", "AnalyticsAgent", "DocumentDraftingAgent",
}

_SPLIT = re.compile(r"[\n;]+|(?<=[a-z])\.\s")
_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = {"the", "and", "a", "an", "to", "of", "for", "on", "in", "with", "by", "or", "re", "fw"}
_SOURCE_PREFIX = re.compile(r"^(email|jira|servicenow|teams|slack|monday)\s*[:\-]\s*(.+)$", re.I)


def _lines(text: str) -> list[str]:
    out = []
    for p in _SPLIT.split(text or ""):
        p = p.strip().lstrip("-•*0123456789. \t").strip()
        if len(p) > 4:
            out.append(p)
    return out


def _toks(text: str) -> set[str]:
    return {t for t in _TOKEN.findall(text.lower()) if t not in _STOP and len(t) > 2}


def _similar(a: str, b: str) -> float:
    ta, tb = _toks(a), _toks(b)
    jacc = len(ta & tb) / len(ta | tb) if (ta | tb) else 0.0
    return 0.5 * cosine(embed_one(a), embed_one(b)) + 0.5 * jacc


def _overlaps(a: str, items: list[str], threshold: float = 0.28) -> bool:
    return any(_similar(a, b) >= threshold for b in items)


# --------------------------------------------------------------------------- #
# FR-01 — Role Profiler
# --------------------------------------------------------------------------- #
_JD_SYS = (
    "Extract a structured job description. Return strict JSON: "
    '{"role_title": str, "responsibilities": [str], "required_skills": [str]}.'
)


def _sample_jd(prompt: str, system: str) -> dict[str, Any]:
    text = prompt.split("JOB DESCRIPTION:", 1)[-1]
    lines = _lines(text)
    # First line is the role title; the remainder are responsibilities.
    title = (lines[0][:60] if lines else "Role")
    resp = lines[1:13] if len(lines) > 1 else lines[:12]
    skills = [s.title() for s in resume_parser.heuristic_parse(text)["skills"]]
    return {"role_title": title, "responsibilities": resp, "required_skills": skills}


@register_agent("RoleProfilerAgent")
def role_profiler(blackboard, ctx: AgentContext) -> AgentResult:
    jd_text = blackboard.inputs.get("job_description") or blackboard.inputs.get("jd") or ""
    role = blackboard.inputs.get("role_title") or blackboard.inputs.get("target_role") or ""
    if not jd_text.strip():
        return AgentResult(agent="RoleProfilerAgent", action="profile_role",
                           summary="No job description provided.", status="failed", confidence=0.2)
    data, res = generate_json(f"JOB DESCRIPTION:\n{jd_text[:5000]}", system=_JD_SYS, sample_fn=_sample_jd)
    blackboard.add_tokens(res.total_tokens)
    jd = JobDescription(
        role_title=role or data.get("role_title", "Role"),
        responsibilities=data.get("responsibilities", []) or [],
        required_skills=data.get("required_skills", []) or [],
        source=blackboard.inputs.get("source", "jd"),
        confidence=0.6 if res.sample else 0.85,
    )
    blackboard.put_artifact("job_description_profile", jd.model_dump())
    world_model.upsert_entity(etype="occupation", name=jd.role_title, run_id=ctx.run_id,
                              agent_id="RoleProfilerAgent", description="formal JD")
    return AgentResult(
        agent="RoleProfilerAgent", action="profile_role",
        output={"role": jd.role_title, "responsibilities": len(jd.responsibilities)},
        summary=f"Formal role '{jd.role_title}': {len(jd.responsibilities)} responsibilities, "
                f"{len(jd.required_skills)} required skills.",
        confidence=jd.confidence, status="success", target_agent="WorkActivityAnalyzerAgent",
    )


# --------------------------------------------------------------------------- #
# FR-02 — Work Activity Analyzer
# --------------------------------------------------------------------------- #
_SRC_HINTS = {
    "email": ["email", "inbox", "mailbox", "fw:", "re:"],
    "jira": ["jira", "ticket", "sprint", "story", "backlog"],
    "servicenow": ["servicenow", "incident", "service desk", "inc0"],
    "teams": ["teams", "channel"],
    "slack": ["slack", "dm"],
    "monday": ["monday.com", "monday"],
}


def _infer_source(line: str) -> str:
    low = line.lower()
    for src, hints in _SRC_HINTS.items():
        if any(h in low for h in hints):
            return src
    return "observed"


def _sample_activity(prompt: str, system: str) -> dict[str, Any]:
    text = prompt.split("WORK ACTIVITY:", 1)[-1]
    tasks = []
    for ln in _lines(text)[:15]:
        m = _SOURCE_PREFIX.match(ln)
        if m:
            tasks.append({"description": m.group(2).strip(), "source": m.group(1).lower(),
                          "frequency": "recurring"})
        else:
            tasks.append({"description": ln, "source": _infer_source(ln), "frequency": "recurring"})
    return {"tasks": tasks}


_ACT_SYS = ('Identify recurring ACTUAL tasks from this work activity. Return strict JSON: '
            '{"tasks": [{"description": str, "source": str, "frequency": str}]}.')


@register_agent("WorkActivityAnalyzerAgent")
def work_activity(blackboard, ctx: AgentContext) -> AgentResult:
    activity = (blackboard.inputs.get("work_activity") or blackboard.inputs.get("activity")
                or blackboard.inputs.get("emails") or "")
    if not activity.strip():
        # Graceful fallback: derive implied tasks from the JD so the journey still runs.
        jd = blackboard.artifact("job_description_profile") or {}
        tasks = [{"description": r, "source": "jd", "frequency": "recurring"}
                 for r in jd.get("responsibilities", [])[:10]]
        blackboard.put_artifact("actual_tasks", {"tasks": tasks})
        blackboard.metrics["fallback_used"] = True
        return AgentResult(agent="WorkActivityAnalyzerAgent", action="analyze_activity",
                           output={"tasks": len(tasks)}, status="success", confidence=0.5,
                           summary=f"No work-activity source supplied; derived {len(tasks)} implied tasks from JD.",
                           target_agent="RoleRealityComparatorAgent",
                           limitations=["No observed work-activity data; used JD-implied tasks."])
    data, res = generate_json(f"WORK ACTIVITY:\n{activity[:5000]}", system=_ACT_SYS, sample_fn=_sample_activity)
    blackboard.add_tokens(res.total_tokens)
    tasks = data.get("tasks", []) or []
    blackboard.put_artifact("actual_tasks", {"tasks": tasks})
    by_src: dict[str, int] = {}
    for t in tasks:
        by_src[t.get("source", "observed")] = by_src.get(t.get("source", "observed"), 0) + 1
    return AgentResult(
        agent="WorkActivityAnalyzerAgent", action="analyze_activity",
        output={"tasks": len(tasks), "by_source": by_src},
        summary=f"Extracted {len(tasks)} actual recurring tasks from work activity ({by_src}).",
        confidence=0.6 if res.sample else 0.82, status="success",
        target_agent="RoleRealityComparatorAgent",
    )


# --------------------------------------------------------------------------- #
# FR-03/04 — Role Reality Comparator
# --------------------------------------------------------------------------- #
@register_agent("RoleRealityComparatorAgent")
def comparator(blackboard, ctx: AgentContext) -> AgentResult:
    jd = blackboard.artifact("job_description_profile") or {}
    acts = (blackboard.artifact("actual_tasks") or {}).get("tasks", [])
    responsibilities = jd.get("responsibilities", [])
    actual_descs = [t["description"] for t in acts]

    matched = [r for r in responsibilities if _overlaps(r, actual_descs)]
    jd_only = [r for r in responsibilities if r not in matched]
    emergent = [t["description"] for t in acts if not _overlaps(t["description"], responsibilities)]

    # Consolidated task list = all actual tasks + JD-only responsibilities (as tasks).
    tasks: list[TaskItem] = [TaskItem(description=t["description"], source=t.get("source", "observed"),
                                      frequency=t.get("frequency", "recurring")) for t in acts]
    for r in jd_only:
        tasks.append(TaskItem(description=r, source="jd", frequency="recurring"))

    skills = list(dict.fromkeys(jd.get("required_skills", []) +
                                [s.title() for s in resume_parser.heuristic_parse(" ".join(actual_descs))["skills"]]))
    coverage = len(matched) / (len(responsibilities) or 1)
    profile = ConsolidatedRoleProfile(
        role_title=jd.get("role_title", "Role"), matched=matched, jd_only=jd_only,
        emergent=emergent, tasks=[t.model_dump() for t in tasks], skills=skills,
        confidence=round(0.5 + 0.4 * coverage, 2),
    )
    blackboard.put_artifact("consolidated_role", profile.model_dump())
    blackboard.message("RoleRealityComparatorAgent", "AgentShelfMatcherAgent",
                       f"{len(emergent)} emergent task(s) not in the formal JD.")
    status = "needs_revision" if profile.confidence < 0.55 else "success"
    return AgentResult(
        agent="RoleRealityComparatorAgent", action="compare_role_reality",
        output={"matched": len(matched), "jd_only": len(jd_only), "emergent": len(emergent),
                "consolidated_tasks": len(tasks)},
        summary=f"JD vs actual: {len(matched)} matched, {len(jd_only)} JD-only, {len(emergent)} emergent; "
                f"{len(tasks)} consolidated tasks.",
        confidence=profile.confidence, status=status, target_agent="AgentShelfMatcherAgent",
    )


# --------------------------------------------------------------------------- #
# FR-12/13/14 — Agent Shelf Matcher
# --------------------------------------------------------------------------- #
@register_agent("AgentShelfMatcherAgent")
def shelf_matcher(blackboard, ctx: AgentContext) -> AgentResult:
    profile = blackboard.artifact("consolidated_role") or {}
    tasks = profile.get("tasks", [])
    matches: list[TaskAgentMatch] = []
    supported = 0
    for t in tasks:
        m = match_task(t["description"])
        matches.append(TaskAgentMatch(task=t["description"], agent_name=m.agent, supported=m.supported,
                                      score=m.score, rationale=m.rationale))
        if m.supported:
            supported += 1
    blackboard.put_artifact("task_agent_matches", {"matches": [m.model_dump() for m in matches]})
    return AgentResult(
        agent="AgentShelfMatcherAgent", action="match_agent_shelf",
        output={"supported": supported, "unsupported": len(tasks) - supported},
        summary=f"Agent shelf: {supported}/{len(tasks)} tasks have a supporting agent.",
        confidence=0.8, status="success", target_agent="AgentificationScorerAgent",
    )


# --------------------------------------------------------------------------- #
# FR-15/17 — Agentification Scorer
# --------------------------------------------------------------------------- #
@register_agent("AgentificationScorerAgent")
def scorer(blackboard, ctx: AgentContext) -> AgentResult:
    profile = blackboard.artifact("consolidated_role") or {}
    matches = {m["task"]: m for m in (blackboard.artifact("task_agent_matches") or {}).get("matches", [])}
    tasks = profile.get("tasks", [])
    total = len(tasks) or 1

    automatable, agent_supported, manual = 0, 0, 0
    supported_tasks, unsupported_tasks = [], []
    enriched: list[dict[str, Any]] = []
    for t in tasks:
        m = matches.get(t["description"], {})
        if m.get("supported"):
            cls = "automatable" if m.get("agent_name") in _AUTOMATABLE else "agent_supported"
            supported_tasks.append(t["description"])
            if cls == "automatable":
                automatable += 1
            else:
                agent_supported += 1
        else:
            cls = "manual"
            manual += 1
            unsupported_tasks.append(t["description"])
        t = {**t, "automation_class": cls, "matched_agent": m.get("agent_name"),
             "match_score": m.get("score", 0.0), "rationale": m.get("rationale", "")}
        enriched.append(t)

    score = AgentificationScore(
        role_title=profile.get("role_title", "Role"), total_tasks=total,
        automatable_pct=round(automatable / total * 100, 1),
        agent_supported_pct=round(agent_supported / total * 100, 1),
        manual_pct=round(manual / total * 100, 1),
        coverage_pct=round((automatable + agent_supported) / total * 100, 1),
        supported_tasks=supported_tasks, unsupported_tasks=unsupported_tasks,
        matches=[TaskAgentMatch(**matches[t["description"]]) for t in tasks if t["description"] in matches],
        confidence=0.8,
    )
    # write enriched tasks back onto the consolidated profile
    profile["tasks"] = enriched
    blackboard.put_artifact("consolidated_role", profile)
    blackboard.put_artifact("agentification_score", score.model_dump())

    world_model.upsert_entity(etype="agentification", name=f"{score.role_title} coverage",
                              run_id=ctx.run_id, agent_id="AgentificationScorerAgent",
                              properties={"coverage_pct": score.coverage_pct})
    return AgentResult(
        agent="AgentificationScorerAgent", action="score_agentification",
        output={"coverage_pct": score.coverage_pct, "manual_pct": score.manual_pct,
                "unsupported": len(unsupported_tasks)},
        summary=f"Agentification of '{score.role_title}': {score.coverage_pct}% covered "
                f"({score.automatable_pct}% automatable, {score.agent_supported_pct}% agent-supported, "
                f"{score.manual_pct}% manual); {len(unsupported_tasks)} unsupported task(s).",
        confidence=0.8, status="success", target_agent="ReporterAgent",
    )
