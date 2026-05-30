"""Agent Shelf (BRD FR-12) — catalogue of available agents and what they can do.

Maps a task description to the best-fitting agent via embedding similarity over
each agent's capability phrases, returning an explainable match (score + reason,
NFR-02). The shelf is seeded from a curated capability catalogue and can be
extended from the AgentDef registry at runtime.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Optional

from app.tools.embeddings import cosine, embed_one

_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = {"the", "and", "a", "an", "to", "of", "for", "on", "in", "with", "by", "or", "re", "fw"}


def _toks(text: str) -> set[str]:
    return {t for t in _TOKEN.findall(text.lower()) if t not in _STOP and len(t) > 2}

# Curated shelf: agent -> the kinds of tasks/skills it can support.
_SHELF: list[tuple[str, list[str]]] = [
    ("ResumeScreeningAgent", ["screen resumes", "parse CVs", "shortlist applicants", "qualification verification"]),
    ("SchedulingAgent", ["schedule interviews", "coordinate calendars", "send reminders", "book meetings"]),
    ("HelpDeskAgent", ["answer employee questions", "triage tickets", "route requests", "policy lookup", "respond to emails"]),
    ("PayrollValidationAgent", ["validate payroll", "detect payment anomalies", "check deductions", "aggregate attendance"]),
    ("BenefitsAgent", ["benefits enrollment", "verify eligibility", "compare plans", "lifecycle events"]),
    ("OnboardingAgent", ["create onboarding plan", "provisioning requests", "document collection", "account setup"]),
    ("ComplianceAgent", ["monitor compliance", "track certifications", "generate compliance reports", "audit preparation"]),
    ("LearningAgent", ["assign training", "recommend courses", "track completion", "learning paths"]),
    ("AnalyticsAgent", ["generate reports", "headcount reports", "attrition analysis", "dashboards", "data cleaning"]),
    ("DocumentDraftingAgent", ["draft documents", "generate job descriptions", "write summaries", "create letters"]),
    ("DataEntryAgent", ["data entry", "update records", "spreadsheet updates", "form filling"]),
    ("ApprovalRoutingAgent", ["route approvals", "escalate requests", "manage sign-off workflows"]),
    ("SentimentAgent", ["analyze sentiment", "survey analysis", "engagement insights"]),
    ("StatusUpdateAgent", ["send status updates", "notify stakeholders", "follow up on requests"]),
]

# Blended threshold: keyword overlap (robust offline) + embedding (semantic, live).
_SUPPORT_THRESHOLD = 0.30


@dataclass
class ShelfMatch:
    agent: Optional[str]
    score: float
    supported: bool
    rationale: str


@lru_cache
def _shelf_index() -> list[tuple[str, list[float]]]:
    return [(agent, embed_one(" ".join(caps))) for agent, caps in _SHELF]


def _best_keyword(task_tokens: set[str]) -> tuple[Optional[str], float]:
    best_agent, best = None, 0.0
    for agent, caps in _SHELF:
        for cap in caps:
            cap_tokens = {t for t in _TOKEN.findall(cap.lower()) if t not in _STOP and len(t) > 2}
            if not cap_tokens:
                continue
            score = len(task_tokens & cap_tokens) / len(cap_tokens)
            if score > best:
                best, best_agent = score, agent
    return best_agent, best


def match_task(task: str) -> ShelfMatch:
    """Best agent-shelf match for a task — blends keyword overlap (offline-robust)
    with embedding similarity (semantic). Returns an explainable score (NFR-02)."""
    task_tokens = _toks(task)
    kw_agent, kw_score = _best_keyword(task_tokens)
    q = embed_one(task)
    emb_agent, emb_score = None, 0.0
    for agent, emb in _shelf_index():
        s = cosine(q, emb)
        if s > emb_score:
            emb_score, emb_agent = s, agent
    # prefer the keyword winner when it has real lexical overlap
    if kw_score >= 0.4:
        agent, score = kw_agent, 0.6 * kw_score + 0.4 * emb_score
    else:
        agent = kw_agent or emb_agent
        score = 0.5 * kw_score + 0.5 * emb_score
    supported = score >= _SUPPORT_THRESHOLD
    if supported:
        rationale = f"Matches {agent} shelf capabilities (blended score {score:.2f} ≥ {_SUPPORT_THRESHOLD})."
    else:
        rationale = f"No shelf agent above threshold (best {agent} at {score:.2f}); remains manual."
    return ShelfMatch(agent=agent if supported else None, score=round(score, 3),
                      supported=supported, rationale=rationale)


def shelf_catalogue() -> list[dict]:
    return [{"agent": a, "capabilities": caps} for a, caps in _SHELF]
