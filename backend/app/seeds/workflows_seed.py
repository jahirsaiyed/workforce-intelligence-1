"""Seeded workflow graphs — the flagship Workforce-Intelligence workstream plus
the ~12 enterprise HR workstreams, all executable on the generic engine.

Each is plain node/edge JSON (the same shape the React Flow Studio reads/writes),
so an HR admin can clone and edit any of them.
"""
from __future__ import annotations

from typing import Any


def _n(nid: str, ntype: str, agent: str = "", config: dict | None = None) -> dict[str, Any]:
    node = {"id": nid, "type": ntype, "label": agent or ntype}
    if agent:
        node["agent"] = agent
    if config:
        node["config"] = config
    return node


def _e(frm: str, to: str, condition: str = "") -> dict[str, Any]:
    e = {"from": frm, "to": to}
    if condition:
        e["condition"] = condition
    return e


# --------------------------------------------------------------------------- #
# Intake & Triage — classify an incoming email/document → route to a workstream
# --------------------------------------------------------------------------- #
INTAKE_TRIAGE: dict[str, Any] = {
    "name": "Intake & Triage",
    "workstream": "intake_triage",
    "description": "Classify an incoming email/document and route it through the matching workstream; "
                   "low-confidence routing escalates to human review first.",
    "trigger_types": ["manual", "webhook", "file-drop", "schedule"],
    "nodes": [
        _n("start", "start"),
        _n("triage", "agent_step", "TriageRouterAgent"),
        _n("decide", "branch", config={"cases": [{"when": "triage_low_confidence", "to": "review"}]}),
        _n("review", "approval_gate", config={"title": "Confirm email routing",
            "summary": "Low-confidence triage — confirm or correct the target workstream.",
            "required_role": "hr_manager"}),
        _n("dispatch", "subworkflow", config={"workstream_from": "route_workstream"}),
        _n("end", "end"),
    ],
    "edges": [
        _e("start", "triage"),
        _e("triage", "decide"),
        _e("decide", "dispatch"),   # default (confident) path
        _e("review", "dispatch"),
        _e("dispatch", "end"),
    ],
}


# --------------------------------------------------------------------------- #
# Flagship: Workforce Intelligence (use_case_id 9)
# --------------------------------------------------------------------------- #
WORKFORCE_INTELLIGENCE: dict[str, Any] = {
    "name": "Workforce Intelligence",
    "workstream": "workforce_intelligence",
    "description": "Resume → O*NET skill map → skill gap → job match → career path → retention.",
    "trigger_types": ["manual", "file-drop", "webhook", "schedule"],
    "nodes": [
        _n("start", "start"),
        _n("planner", "agent_step", "PlannerAgent"),
        _n("resume", "agent_step", "ResumeAnalyzerAgent"),
        _n("eval_parse", "evaluator", "EvaluatorAgent",
           {"target_artifact": "candidate_profile", "threshold": 0.8,
            "revise_target": "ResumeAnalyzerAgent", "max_revisions": 1}),
        _n("skillgap", "agent_step", "SkillGapAgent"),
        _n("jobmatch", "agent_step", "JobMatcherAgent"),
        _n("career", "agent_step", "CareerAdvisorAgent"),
        _n("retention", "agent_step", "RetentionAgent"),
        _n("risk", "agent_step", "RiskSafetyAgent"),
        _n("approval", "approval_gate", config={"title": "Approve candidate insights",
            "summary": "Review AI-generated workforce insights before release.",
            "required_role": "hr_manager"}),
        _n("reporter", "agent_step", "ReporterAgent"),
        _n("end", "end"),
    ],
    "edges": [
        _e("start", "planner"),
        _e("planner", "resume"),
        _e("resume", "eval_parse"),
        _e("eval_parse", "resume", "needs_revision"),
        _e("eval_parse", "skillgap", "success"),
        _e("skillgap", "jobmatch"),
        _e("jobmatch", "career"),
        _e("career", "retention"),
        _e("retention", "risk"),
        _e("risk", "approval"),
        _e("approval", "reporter"),
        _e("reporter", "end"),
    ],
}


# --------------------------------------------------------------------------- #
# Individual Agentification Assessment (BRD Journey 1, FR-01..FR-17)
# --------------------------------------------------------------------------- #
AGENTIFICATION_ASSESSMENT: dict[str, Any] = {
    "name": "Agentification Assessment",
    "workstream": "agentification",
    "description": "Formal JD vs actual work activity → consolidated role → agent-shelf match → "
                   "agentification score (automatable/agent-supported/manual) → human validation.",
    "trigger_types": ["manual", "webhook", "file-drop"],
    "nodes": [
        _n("start", "start"),
        _n("planner", "agent_step", "PlannerAgent"),
        _n("role", "agent_step", "RoleProfilerAgent"),
        _n("activity", "agent_step", "WorkActivityAnalyzerAgent"),
        _n("compare", "evaluator", "RoleRealityComparatorAgent"),
        _n("shelf", "agent_step", "AgentShelfMatcherAgent"),
        _n("score", "agent_step", "AgentificationScorerAgent"),
        _n("risk", "agent_step", "RiskSafetyAgent"),
        _n("validate", "approval_gate", config={
            "title": "Validate task list & agent matches",
            "summary": "Confirm the consolidated tasks and proposed agent matches before assignment.",
            "required_role": "hr_manager", "validation": True}),
        _n("reporter", "agent_step", "ReporterAgent"),
        _n("end", "end"),
    ],
    "edges": [
        _e("start", "planner"),
        _e("planner", "role"),
        _e("role", "activity"),
        _e("activity", "compare"),
        _e("compare", "activity", "needs_revision"),
        _e("compare", "shelf", "success"),
        _e("shelf", "score"),
        _e("score", "risk"),
        _e("risk", "validate"),
        _e("validate", "reporter"),
        _e("reporter", "end"),
    ],
}


# --------------------------------------------------------------------------- #
# Workforce Planning (BRD Journey 2, FR-22..26)
# --------------------------------------------------------------------------- #
WORKFORCE_PLANNING: dict[str, Any] = {
    "name": "Workforce Planning",
    "workstream": "workforce_planning",
    "description": "Strategic growth inputs → future skills + 2-yr headcount → internal candidates "
                   "(ready / needs-training) → human validation.",
    "trigger_types": ["manual", "webhook"],
    "nodes": [
        _n("start", "start"),
        _n("plan", "agent_step", "WorkforcePlannerAgent"),
        _n("match", "agent_step", "InternalCandidateMatcherAgent"),
        _n("risk", "agent_step", "RiskSafetyAgent"),
        _n("approval", "approval_gate", config={"title": "Approve workforce plan",
            "summary": "Validate future skills and internal candidate shortlist.",
            "required_role": "hr_manager"}),
        _n("reporter", "agent_step", "ReporterAgent"),
        _n("end", "end"),
    ],
    "edges": [
        _e("start", "plan"), _e("plan", "match"), _e("match", "risk"),
        _e("risk", "approval"), _e("approval", "reporter"), _e("reporter", "end"),
    ],
}


# --------------------------------------------------------------------------- #
# Talent Acquisition & Backfill (BRD Journey 3, FR-30)
# --------------------------------------------------------------------------- #
TALENT_ACQUISITION: dict[str, Any] = {
    "name": "Talent Acquisition & Backfill",
    "workstream": "talent_acquisition",
    "description": "Generate a job description for a backfill/growth role; tighten criteria if too "
                   "many candidates match; human approval before posting.",
    "trigger_types": ["manual", "webhook"],
    "nodes": [
        _n("start", "start"),
        _n("jdgen", "agent_step", "JobDescriptionGeneratorAgent"),
        _n("decide", "branch", config={"cases": [{"when": "too_many_candidates", "to": "tighten"}]}),
        _n("tighten", "agent_step", "JobDescriptionGeneratorAgent", {"tighten": True}),
        _n("risk", "agent_step", "RiskSafetyAgent"),
        _n("approval", "approval_gate", config={"title": "Approve job description",
            "summary": "Review the generated JD before posting.", "required_role": "recruiter"}),
        _n("reporter", "agent_step", "ReporterAgent"),
        _n("end", "end"),
    ],
    "edges": [
        _e("start", "jdgen"), _e("jdgen", "decide"),
        _e("decide", "risk"),          # default path (few candidates)
        _e("tighten", "risk"),         # after tightening
        _e("risk", "approval"), _e("approval", "reporter"), _e("reporter", "end"),
    ],
}


def _enterprise(name: str, workstream: str, description: str, steps: list[tuple[str, str]],
                approval: bool = False) -> dict[str, Any]:
    """Build a linear enterprise workstream with an evaluator critique loop and
    optional human approval gate — all on generic prompt-only agents."""
    nodes = [_n("start", "start")]
    edges = []
    prev = "start"
    for i, (label, prompt) in enumerate(steps):
        nid = f"s{i}"
        nodes.append(_n(nid, "agent_step", "generic",
                        {"agent_name": label, "system_prompt": prompt, "intent": label,
                         "artifact_key": f"step_{i}", "action": label.lower().replace(' ', '_')}))
        edges.append(_e(prev, nid))
        prev = nid
    # critique loop on the last substantive step
    nodes.append(_n("critic", "evaluator", "EvaluatorAgent",
                    {"target_artifact": f"step_{len(steps)-1}", "threshold": 0.7,
                     "revise_target": steps[-1][0], "max_revisions": 1}))
    edges.append(_e(prev, "critic"))
    after_critic = "approval" if approval else "reporter"
    edges.append(_e("critic", after_critic, "success"))
    # loop-back to the last substantive step on needs_revision
    edges.append(_e("critic", f"s{len(steps)-1}", "needs_revision"))
    if approval:
        nodes.append(_n("approval", "approval_gate",
                        config={"title": f"Approve: {name}", "required_role": "hr_manager",
                                "summary": "Human sign-off required for this action."}))
        edges.append(_e("approval", "reporter"))
    nodes.append(_n("reporter", "agent_step", "ReporterAgent"))
    nodes.append(_n("end", "end"))
    edges.append(_e("reporter", "end"))
    return {"name": name, "workstream": workstream, "description": description,
            "trigger_types": ["manual", "webhook", "schedule"], "nodes": nodes, "edges": edges}


ENTERPRISE_WORKSTREAMS: list[dict[str, Any]] = [
    _enterprise("Candidate Screening", "candidate_screening",
                "Source, parse, score and rank applicants against a requisition.",
                [("SourcingAgent", "Find and shortlist candidates for the requisition."),
                 ("ScreeningAgent", "Parse resumes, verify qualifications, score against requirements."),
                 ("RankingAgent", "Rank applicants and produce scorecards.")], approval=True),
    _enterprise("Interview Coordination", "interview_coordination",
                "Schedule interviews, send reminders, collect feedback, build scorecards.",
                [("SchedulingAgent", "Coordinate interviewer availability and schedule interviews."),
                 ("CommunicationAgent", "Send candidate reminders and status updates."),
                 ("ScorecardAgent", "Aggregate interviewer feedback into a scorecard.")]),
    _enterprise("Employee Onboarding", "onboarding",
                "Preboarding, provisioning requests, day-1 plan, cross-dept coordination.",
                [("OnboardingAgent", "Generate a personalized onboarding plan and document checklist."),
                 ("ProvisioningAgent", "Raise IT/facilities/account provisioning requests."),
                 ("CoordinationAgent", "Coordinate IT, payroll, security and the manager.")], approval=True),
    _enterprise("HR Help Desk", "help_desk",
                "Triage employee questions, route to teams, track SLAs, escalate.",
                [("TriageAgent", "Categorize the employee request and check the policy KB."),
                 ("RoutingAgent", "Route to the right team and set an SLA."),
                 ("ResolutionAgent", "Draft a grounded answer or escalate complex cases.")]),
    _enterprise("Leave & Attendance", "leave_attendance",
                "Process PTO/sick leave, validate balances, route approvals.",
                [("LeaveAgent", "Validate the leave request against policy and balances."),
                 ("ApprovalRoutingAgent", "Route to the manager for approval.")], approval=True),
    _enterprise("Payroll Validation", "payroll",
                "Aggregate inputs, detect anomalies, validate deductions (human-approved).",
                [("DataCollectionAgent", "Aggregate attendance, overtime, bonus and allowance inputs."),
                 ("ValidationAgent", "Detect anomalies, duplicate payments and deduction errors.")],
                approval=True),
    _enterprise("Benefits Enrollment", "benefits",
                "Guide selections, verify eligibility, coordinate vendors.",
                [("EnrollmentAgent", "Guide the employee through benefit selections and compare plans."),
                 ("EligibilityAgent", "Verify eligibility and lifecycle events.")]),
    _enterprise("Performance Review", "performance",
                "Schedule cycles, collect feedback, aggregate evaluations, plan development.",
                [("ReviewAdminAgent", "Schedule the review cycle and remind managers."),
                 ("AggregationAgent", "Aggregate feedback and competency gaps."),
                 ("DevelopmentAgent", "Recommend training and career paths.")]),
    _enterprise("Learning & Development", "learning_development",
                "Assess skill gaps, recommend learning paths, track completion.",
                [("SkillAssessmentAgent", "Assess skill gaps from the employee profile."),
                 ("LearningPathAgent", "Recommend personalized learning and internal mobility.")]),
    _enterprise("Workforce Planning", "workforce_planning",
                "Forecast headcount, analyze attrition, support succession.",
                [("HeadcountAgent", "Track vacancies and forecast hiring demand."),
                 ("AttritionAgent", "Analyze attrition trends and flight risk."),
                 ("ScenarioAgent", "Model hiring plans and workforce scenarios.")]),
    _enterprise("Compliance & Audit", "compliance",
                "Monitor policy/cert compliance, prepare audits, flag regulatory changes.",
                [("PolicyMonitorAgent", "Monitor mandatory training and certification renewals."),
                 ("AuditPrepAgent", "Gather documentation and generate compliance reports."),
                 ("RegulatoryAgent", "Flag labor-law and data-privacy changes requiring action.")],
                approval=True),
    _enterprise("Engagement Survey", "engagement",
                "Launch surveys, analyze sentiment, surface risks, track actions.",
                [("SurveyAgent", "Launch surveys and collect responses."),
                 ("SentimentAgent", "Analyze sentiment and surface manager-level concerns."),
                 ("ActionTrackingAgent", "Track improvement plans and follow-ups.")]),
    _enterprise("Offboarding", "offboarding",
                "Coordinate exit, asset recovery, access revocation, compliance checks.",
                [("ExitCoordinationAgent", "Coordinate asset recovery and exit interviews."),
                 ("AccessRevocationAgent", "Raise access revocation and final-payroll checks.")],
                approval=True),
    _enterprise("HR Analytics & Reporting", "analytics",
                "Gather, clean and analyze HR data; produce executive summaries.",
                [("DataGatheringAgent", "Gather headcount, attrition, diversity and funnel data."),
                 ("AnalysisAgent", "Analyze trends and anomalies."),
                 ("ExecSummaryAgent", "Produce an executive summary with recommendations.")]),
    _enterprise("Internal Talent Marketplace", "talent_marketplace",
                "Match employees to internal gigs, mentorships and open roles.",
                [("OpportunityAgent", "Identify internal gigs, stretch assignments and mentorships."),
                 ("MobilityMatchAgent", "Match employees to opportunities by skills and aspirations.")]),
]


def all_workflows() -> list[dict[str, Any]]:
    # Real, code-backed graphs take precedence; dedupe by workstream so they
    # override any same-named generic enterprise template.
    ordered = [INTAKE_TRIAGE, WORKFORCE_INTELLIGENCE, AGENTIFICATION_ASSESSMENT, WORKFORCE_PLANNING,
               TALENT_ACQUISITION, *ENTERPRISE_WORKSTREAMS]
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for wf in ordered:
        if wf["workstream"] in seen:
            continue
        seen.add(wf["workstream"])
        out.append(wf)
    return out
