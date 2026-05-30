"""Idempotent seeding — workflows, agent defs, bootstrap admin, sample data."""
from __future__ import annotations

from app.config import settings
from app.observability.logger import log
from app.seeds.workflows_seed import all_workflows
from app.store.db import get_session
from app.store.models import AgentDef, User, WorkflowDef
from sqlmodel import select

# Built-in WI agent definitions (also editable in the Studio).
_WI_AGENTS = [
    ("PlannerAgent", "Planner", "Decomposes the request and delegates subtasks."),
    ("ResumeAnalyzerAgent", "Resume Analyzer", "Extracts a structured profile; maps skills to O*NET."),
    ("SkillGapAgent", "Skill Gap", "Compares the profile against target-role requirements."),
    ("JobMatcherAgent", "Job Matcher", "Ranks occupations by fit and coverage."),
    ("CareerAdvisorAgent", "Career Advisor", "Builds a development pathway (Markovian)."),
    ("RetentionAgent", "Retention", "Flags retention-risk signals (fair, decision-support)."),
    ("EvaluatorAgent", "Evaluator", "Critiques outputs; can send work back."),
    ("RiskSafetyAgent", "Risk & Safety", "Responsible-AI fairness and grounding guard."),
    ("ReporterAgent", "Reporter", "Synthesizes the final evidence-backed report."),
    # Agentification (BRD Journey 1)
    ("RoleProfilerAgent", "Role Profiler", "Ingests a job description → formal responsibilities & skills."),
    ("WorkActivityAnalyzerAgent", "Work Activity Analyzer", "Extracts actual recurring tasks from work activity."),
    ("RoleRealityComparatorAgent", "Role Reality Comparator", "Compares formal JD vs actual work → consolidated profile."),
    ("AgentShelfMatcherAgent", "Agent Shelf Matcher", "Maps tasks to available agents on the shelf."),
    ("AgentificationScorerAgent", "Agentification Scorer", "Scores % automatable / agent-supported / manual."),
    # Workforce planning & talent acquisition (BRD Journeys 2 & 3)
    ("WorkforcePlannerAgent", "Workforce Planner", "Derives future skills & headcount from strategic growth inputs."),
    ("InternalCandidateMatcherAgent", "Internal Candidate Matcher", "Matches the internal pool to future roles."),
    ("JobDescriptionGeneratorAgent", "JD Generator", "Generates backfill/growth job descriptions; tightens if oversubscribed."),
    # Intake triage
    ("TriageRouterAgent", "Triage Router", "Classifies incoming email/documents and routes to the right workstream."),
]


def _hash_pw(pw: str) -> str:
    try:
        from passlib.hash import bcrypt

        return bcrypt.hash(pw)
    except Exception:
        import hashlib

        return "sha256$" + hashlib.sha256(pw.encode()).hexdigest()


def seed_all() -> None:
    with get_session() as s:
        # Admin user
        if not s.exec(select(User)).first():
            s.add(User(email=settings.admin_email, name="Administrator",
                       password_hash=_hash_pw(settings.admin_password), role="admin"))
            log.info("Seeded bootstrap admin user: %s", settings.admin_email)

        # Agent definitions — insert any missing by name (upsert-on-key), so new
        # built-in agents appear even on an existing database.
        existing_agents = {a.name for a in s.exec(select(AgentDef)).all()}
        added_agents = 0
        for name, role, desc in _WI_AGENTS:
            if name not in existing_agents:
                s.add(AgentDef(name=name, role=role, description=desc,
                               can_block=name in ("EvaluatorAgent", "RiskSafetyAgent")))
                added_agents += 1
        if added_agents:
            log.info("Seeded %d new agent definitions", added_agents)

        # Workflows — insert any missing by workstream (upsert-on-key).
        existing_ws = {w.workstream for w in s.exec(select(WorkflowDef)).all()}
        added_wf = 0
        for g in all_workflows():
            if g["workstream"] not in existing_ws:
                s.add(WorkflowDef(name=g["name"], workstream=g["workstream"],
                                  description=g.get("description", ""), nodes=g["nodes"],
                                  edges=g["edges"], trigger_types=g.get("trigger_types", ["manual"]),
                                  status="published", is_template=True))
                added_wf += 1
        if added_wf:
            log.info("Seeded %d new workflow templates", added_wf)

        s.commit()
