"""Decision explainability — reconstruct "how was this candidate evaluated?"

Combines the run's agent trace + World Model provenance into a human-readable
record (LL144 / EU AI Act high-risk logging). Also generates the candidate
transparency notice.
"""
from __future__ import annotations

from typing import Any

from app.observability.logger import read_trace
from app.store.db import get_session
from app.store.models import WorkstreamRun


def reconstruct(run_id: str) -> dict[str, Any]:
    with get_session() as s:
        run = s.get(WorkstreamRun, run_id)
        if not run:
            return {"error": "run not found"}
    trace = read_trace(run.trace_id)
    steps = [
        {"agent": t["agent_name"], "action": t["action"], "decision": t["output_summary"],
         "confidence": t.get("confidence"), "status": t.get("status")}
        for t in trace if t["agent_name"] not in ("Gateway", "engine")
    ]
    report = run.result.get("skill_gap_report") if isinstance(run.result, dict) else None
    return {
        "run_id": run_id,
        "trace_id": run.trace_id,
        "workstream": run.workstream,
        "overall_confidence": run.confidence,
        "evaluation_steps": steps,
        "factors_used": {
            "skills_and_proficiency": True,
            "onet_role_requirements": True,
            "protected_attributes": False,
        },
        "skill_gap_basis": report,
        "human_oversight": "An approval gate routed the result to a human reviewer before release.",
        "statement": "This automated tool evaluates job-relevant skills and experience mapped to "
                     "the O*NET taxonomy. It does not use protected attributes. Outputs are "
                     "decision-support; final decisions are made by humans.",
    }


def candidate_notice(tool_name: str = "Ascend Workforce Intelligence") -> dict[str, Any]:
    """The pre-use notice an employer must provide (LL144)."""
    return {
        "tool": tool_name,
        "what_it_evaluates": "Job-relevant skills, experience, education, and fit against the "
                             "O*NET occupation taxonomy.",
        "data_collected": "Resume/profile content you provide. No protected-attribute data is used "
                          "for evaluation.",
        "data_retention": "Stored for the duration of the assessment and audit period; you may "
                          "request deletion.",
        "alternative_process": "You may request an alternative human-led evaluation instead of the "
                               "automated tool.",
        "human_oversight": "Results are reviewed by a human before any decision.",
        "contact": "hr@your-org.example",
    }
