"""Pydantic DTOs: API contracts + structured domain artifacts.

These define the Workforce-Intelligence outputs (candidate profile, skill-gap
report, job-match ranking, career plan, retention insight) plus the Agentathon
POST /run request/response envelope.
"""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


# --------------------------------------------------------------------------- #
# POST /run contract
# --------------------------------------------------------------------------- #
class RunRequest(BaseModel):
    # Either target a specific workflow, or let the gateway route by workstream.
    workflow_id: Optional[str] = None
    workstream: Optional[str] = "workforce_intelligence"
    inputs: dict[str, Any] = Field(default_factory=dict)
    # Convenience for the flagship WI use case:
    resume_text: Optional[str] = None
    target_role: Optional[str] = None
    # Convenience for the agentification workstream:
    job_description: Optional[str] = None
    work_activity: Optional[str] = None
    # Convenience for workforce planning / talent acquisition:
    growth_inputs: Optional[str] = None
    role_need: Optional[str] = None
    jd_type: Optional[str] = None
    candidate_count: Optional[int] = None
    # Convenience for intake triage (workstream="auto"/"triage"):
    email_subject: Optional[str] = None
    text: Optional[str] = None


class TriageResult(BaseModel):
    workstream: str = "help_desk"
    confidence: float = 0.0
    rationale: str = ""
    escalated: bool = False


class AgentCollaboration(BaseModel):
    agents_invoked: list[str] = Field(default_factory=list)
    feedback_loops: int = 0
    retries: int = 0
    fallback_used: bool = False
    approvals: int = 0
    unsupported_claims_removed: int = 0


class RunResponse(BaseModel):
    trace_id: str
    run_id: str
    status: str
    workstream: str
    result: dict[str, Any] = Field(default_factory=dict)
    confidence: float = 0.0
    limitations: list[str] = Field(default_factory=list)
    agent_collaboration: AgentCollaboration = Field(default_factory=AgentCollaboration)
    tokens_used: int = 0
    tokens_saved: int = 0


# --------------------------------------------------------------------------- #
# Workforce-Intelligence domain artifacts
# --------------------------------------------------------------------------- #
class SkillItem(BaseModel):
    name: str
    onet_id: Optional[str] = None
    onet_name: Optional[str] = None
    proficiency: int = 3  # 1..5
    inferred: bool = False  # True when not explicitly stated on the resume
    evidence: str = ""


class ExperienceItem(BaseModel):
    title: str = ""
    organization: str = ""
    start: str = ""
    end: str = ""
    summary: str = ""


class CandidateProfile(BaseModel):
    candidate_id: str = ""
    name: str = ""
    headline: str = ""
    contact_redacted: bool = True
    skills: list[SkillItem] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    education: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    years_experience: float = 0.0
    confidence: float = 0.0
    source: str = ""


class SkillGap(BaseModel):
    skill: str
    onet_id: Optional[str] = None
    required_level: int = 3
    current_level: int = 0
    gap: int = 0
    weight: float = 1.0          # criticality weight (FR-35)
    weighted_gap: float = 0.0    # gap * weight
    priority: str = "medium"  # low | medium | high


class SkillGapReport(BaseModel):
    target_role: str = ""
    onet_occupation: Optional[str] = None
    matched_skills: list[str] = Field(default_factory=list)
    gaps: list[SkillGap] = Field(default_factory=list)
    coverage_pct: float = 0.0
    weighted_coverage_pct: float = 0.0  # FR-35 — weights critical skills higher
    confidence: float = 0.0


class JobMatch(BaseModel):
    role: str
    onet_id: Optional[str] = None
    score: float = 0.0
    coverage_pct: float = 0.0
    rationale: str = ""


class JobMatchRanking(BaseModel):
    matches: list[JobMatch] = Field(default_factory=list)
    confidence: float = 0.0


class LearningAction(BaseModel):
    skill: str
    action: str
    resource_type: str = "course"  # course | mentorship | gig | certification
    duration: str = ""


class CareerPlan(BaseModel):
    current_role: str = ""
    target_roles: list[str] = Field(default_factory=list)
    pathway: list[str] = Field(default_factory=list)
    actions: list[LearningAction] = Field(default_factory=list)
    horizon_months: int = 12
    confidence: float = 0.0


class RetentionInsight(BaseModel):
    risk_level: str = "low"  # low | medium | high
    risk_score: float = 0.0
    signals: list[str] = Field(default_factory=list)
    mobility_suggestions: list[str] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)
    confidence: float = 0.0
    fairness_note: str = "No protected-attribute signals used in this assessment."


# --------------------------------------------------------------------------- #
# Generic agent I/O (used by the config-driven AgentRunner)
# --------------------------------------------------------------------------- #
class AgentResult(BaseModel):
    agent: str
    action: str = ""
    output: dict[str, Any] = Field(default_factory=dict)
    summary: str = ""
    confidence: float = 1.0
    status: str = "success"  # success | needs_revision | failed | flagged
    target_agent: str = ""
    limitations: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Agentification (BRD FR-01..FR-17) — JD vs actual work → agent-shelf coverage
# --------------------------------------------------------------------------- #
class JobDescription(BaseModel):
    role_title: str = ""
    responsibilities: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    source: str = ""
    confidence: float = 0.0


class TaskItem(BaseModel):
    description: str
    source: str = ""  # email | teams | slack | jira | servicenow | monday | jd | observed
    frequency: str = "recurring"  # recurring | occasional | one_off
    # set by the agentification scorer:
    automation_class: str = "manual"  # automatable | agent_supported | manual
    matched_agent: Optional[str] = None
    match_score: float = 0.0
    rationale: str = ""


class ConsolidatedRoleProfile(BaseModel):
    role_title: str = ""
    matched: list[str] = Field(default_factory=list)       # in JD AND observed
    jd_only: list[str] = Field(default_factory=list)        # formal but not observed
    emergent: list[str] = Field(default_factory=list)       # observed but not in JD
    tasks: list[TaskItem] = Field(default_factory=list)     # consolidated task list
    skills: list[str] = Field(default_factory=list)
    confidence: float = 0.0


class TaskAgentMatch(BaseModel):
    task: str
    agent_id: Optional[str] = None
    agent_name: Optional[str] = None
    supported: bool = False
    score: float = 0.0
    rationale: str = ""


class AgentificationScore(BaseModel):
    role_title: str = ""
    total_tasks: int = 0
    automatable_pct: float = 0.0
    agent_supported_pct: float = 0.0
    manual_pct: float = 0.0
    coverage_pct: float = 0.0  # automatable + agent_supported
    supported_tasks: list[str] = Field(default_factory=list)
    unsupported_tasks: list[str] = Field(default_factory=list)
    matches: list[TaskAgentMatch] = Field(default_factory=list)
    confidence: float = 0.0


# --------------------------------------------------------------------------- #
# Workforce planning (BRD FR-22..26, Journey 2)
# --------------------------------------------------------------------------- #
class FutureSkillRequirement(BaseModel):
    skill: str
    reason: str = ""
    priority: str = "medium"


class HeadcountScenario(BaseModel):
    horizon_months: int = 24
    current_headcount: int = 0
    projected_headcount: int = 0
    rationale: str = ""


class WorkforcePlan(BaseModel):
    growth_summary: str = ""
    future_roles: list[str] = Field(default_factory=list)
    future_skills: list[FutureSkillRequirement] = Field(default_factory=list)
    headcount: Optional[HeadcountScenario] = None
    confidence: float = 0.0


class InternalCandidateMatch(BaseModel):
    name: str
    current_role: str = ""
    coverage_pct: float = 0.0
    band: str = "not_suitable"  # ready | needs_training | not_suitable
    missing_skills: list[str] = Field(default_factory=list)
    rationale: str = ""


class InternalCandidateReport(BaseModel):
    target_role: str = ""
    candidates: list[InternalCandidateMatch] = Field(default_factory=list)
    ready_count: int = 0
    needs_training_count: int = 0
    confidence: float = 0.0


# --------------------------------------------------------------------------- #
# Talent acquisition — job-description generation (BRD FR-30, Journey 3)
# --------------------------------------------------------------------------- #
class GeneratedJobDescription(BaseModel):
    role: str = ""
    jd_type: str = "backfill"  # backfill | growth
    summary: str = ""
    responsibilities: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    nice_to_have: list[str] = Field(default_factory=list)
    tightened: bool = False
    confidence: float = 0.0
