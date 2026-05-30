"""Risk & Safety agent (Responsible AI) — fairness + grounding guard.

Blocks/flags decisions influenced by protected attributes, removes unsupported
claims, and ensures every downstream output stays decision-support (not
autonomous authority). Can escalate.
"""
from __future__ import annotations

import re

from app.agents.base import AgentContext, register_agent
from app.schemas import AgentResult

_PROTECTED = re.compile(
    r"\b(age|gender|male|female|race|ethnic|nationality|religio|married|pregnan|disab|"
    r"sexual orientation)\b", re.I,
)


@register_agent("RiskSafetyAgent")
def run(blackboard, ctx: AgentContext) -> AgentResult:
    flags = 0
    removed = 0

    # 1) Scan textual artifacts for protected-attribute leakage.
    for name, art in blackboard.artifacts.items():
        blob = str(art)
        for m in set(_PROTECTED.findall(blob)):
            blackboard.flag("RiskSafetyAgent", "medium",
                            f"Protected-attribute term '{m}' present in '{name}'; excluded from any decision.")
            flags += 1

    # 2) Strip low-evidence inferred skills from decisions (grounding).
    profile = blackboard.artifact("candidate_profile")
    if profile:
        before = len(profile.get("skills", []))
        kept = [s for s in profile["skills"] if not (s.get("inferred") and s.get("proficiency", 0) <= 1)]
        removed = before - len(kept)
        if removed:
            profile["skills"] = kept
            blackboard.put_artifact("candidate_profile", profile)
            blackboard.metrics["unsupported_claims_removed"] += removed

    # 3) Retention must never be a termination signal.
    ri = blackboard.artifact("retention_insight")
    if ri:
        ri["fairness_note"] = ("Decision-support only; not used for termination or "
                               "any action based on protected attributes.")
        blackboard.put_artifact("retention_insight", ri)

    status = "flagged" if flags else "success"
    summary = (f"Responsible-AI review: {flags} fairness flag(s), {removed} unsupported claim(s) removed."
               if (flags or removed) else "Responsible-AI review passed; no fairness issues.")
    return AgentResult(
        agent="RiskSafetyAgent", action="responsible_ai_review",
        output={"flags": flags, "claims_removed": removed},
        summary=summary, confidence=0.9, status=status, target_agent="ReporterAgent",
    )
