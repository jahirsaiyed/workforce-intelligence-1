"""Email/document triage classifier.

Classifies an incoming item (email subject + body) into the workstream it belongs
to, and maps the text into that workstream's expected input fields. Uses the
Compass model when available; falls back to deterministic keyword rules offline.
"""
from __future__ import annotations

import re
from typing import Any

from app.tools.compass_client import generate_json

# Allowed routing targets (must match seeded workflow `workstream` keys).
WORKSTREAMS = [
    "workforce_intelligence", "agentification", "candidate_screening",
    "help_desk", "leave_attendance", "workforce_planning", "talent_acquisition",
]

# Ordered keyword rules (first match wins) for the offline fallback.
_RULES: list[tuple[str, list[str]]] = [
    ("leave_attendance", ["leave request", "annual leave", "pto", "vacation", "sick leave", "time off", "day off"]),
    ("workforce_planning", ["headcount", "workforce plan", "growth plan", "expand the team", "future skills", "hiring plan"]),
    ("agentification", ["job description vs", "actual work", "agentify", "agent shelf", "task automation", "responsibilities vs"]),
    ("candidate_screening", ["applying for", "application for", "candidate for", "req-", "requisition", "job opening"]),
    ("workforce_intelligence", ["resume", "cv attached", "curriculum vitae", "my profile", "years of experience", "skills:"]),
    ("help_desk", ["how do i", "how many", "policy", "payslip", "benefits", "reimburse", "expense", "question about", "help with"]),
]

_CLASSIFY_SYS = (
    "You triage an incoming HR email to the single best workstream. Allowed values: "
    + ", ".join(WORKSTREAMS) + ". Return strict JSON: "
    '{"workstream": "<one>", "confidence": 0-1, "rationale": "<short>"}. '
    "Resumes/CVs → workforce_intelligence; job-description-vs-actual-work → agentification; "
    "leave/PTO → leave_attendance; policy/benefits/payroll/how-to questions → help_desk; "
    "candidate applications → candidate_screening; growth/headcount → workforce_planning."
)


def _field_map(workstream: str, text: str, subject: str) -> dict[str, Any]:
    """Map the raw email into the target workstream's expected inputs."""
    if workstream in ("workforce_intelligence", "candidate_screening"):
        return {"resume_text": text}
    if workstream == "agentification":
        return {"work_activity": text, "job_description": subject or text[:200]}
    if workstream == "workforce_planning":
        return {"growth_inputs": text}
    # help_desk / leave_attendance and any default: treat as a question
    return {"question": (subject + "\n" + text).strip() if subject else text}


def _sample_classify(prompt: str, system: str) -> dict[str, Any]:
    blob = prompt.lower()
    for ws, kws in _RULES:
        if any(k in blob for k in kws):
            return {"workstream": ws, "confidence": 0.72,
                    "rationale": f"Matched keyword rule for {ws}."}
    return {"workstream": "help_desk", "confidence": 0.4,
            "rationale": "No strong signal; defaulting to HR help desk (low confidence)."}


def classify(subject: str, body: str) -> dict[str, Any]:
    subject = (subject or "").strip()
    body = (body or "").strip()
    prompt = f"SUBJECT: {subject}\n\nBODY:\n{body[:4000]}"
    data, _ = generate_json(prompt, system=_CLASSIFY_SYS, sample_fn=_sample_classify)

    ws = data.get("workstream", "help_desk")
    if ws not in WORKSTREAMS:
        ws = "help_desk"
    try:
        confidence = max(0.0, min(1.0, float(data.get("confidence", 0.5))))
    except (TypeError, ValueError):
        confidence = 0.5
    return {
        "workstream": ws,
        "confidence": confidence,
        "rationale": str(data.get("rationale", ""))[:300],
        "mapped_inputs": _field_map(ws, body or subject, subject),
    }
