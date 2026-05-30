"""Triage Router agent — classifies an incoming email/document and routes it.

Reads the email subject/body from the blackboard, classifies the target
workstream, maps the text into that workstream's input fields, and records the
routing decision. Low-confidence items are flagged for human review (escalation)
rather than auto-routed.
"""
from __future__ import annotations

from app.agents.base import AgentContext, register_agent
from app.schemas import AgentResult, TriageResult
from app.tools.triage import classify

_CONFIDENCE_FLOOR = 0.55


@register_agent("TriageRouterAgent")
def run(blackboard, ctx: AgentContext) -> AgentResult:
    inp = blackboard.inputs
    subject = inp.get("email_subject") or inp.get("subject") or ""
    body = (inp.get("text") or inp.get("email") or inp.get("body")
            or inp.get("resume_text") or inp.get("work_activity") or "")

    if not (subject.strip() or body.strip()):
        return AgentResult(agent="TriageRouterAgent", action="triage",
                           summary="No email content to triage.", status="failed", confidence=0.2)

    decision = classify(subject, body)
    ws = decision["workstream"]
    confidence = decision["confidence"]
    escalated = confidence < _CONFIDENCE_FLOOR

    # Map the email into the chosen workstream's expected inputs.
    for k, v in decision["mapped_inputs"].items():
        blackboard.inputs.setdefault(k, v)
    blackboard.set("route_workstream", ws)

    result = TriageResult(workstream=ws, confidence=confidence,
                          rationale=decision["rationale"], escalated=escalated)
    blackboard.put_artifact("triage", result.model_dump())
    blackboard.message("TriageRouterAgent", ws, f"Routed to {ws} (confidence {confidence:.2f}).")
    if escalated:
        blackboard.flag("TriageRouterAgent", "medium",
                        f"Low-confidence routing ({confidence:.2f}) → human review before dispatch.")

    return AgentResult(
        agent="TriageRouterAgent", action="triage_route",
        output={"workstream": ws, "confidence": confidence, "escalated": escalated},
        summary=f"Triaged to '{ws}' (confidence {confidence:.2f}). {decision['rationale']}",
        confidence=confidence,
        status="needs_revision" if escalated else "success",
        target_agent=ws,
    )
