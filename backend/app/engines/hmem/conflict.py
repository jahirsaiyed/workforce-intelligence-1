"""H-MEM conflict detection + auto-resolution (auto-decide first, escalate on uncertainty)."""
from __future__ import annotations

from typing import Any

from app.engines.hmem import trust_ledger
from app.engines.hmem.store import hmem
from app.tools.embeddings import cosine

_OPPOSING = [("increase", "decrease"), ("high", "low"), ("approved", "rejected"), ("yes", "no")]


def scan() -> list[dict[str, Any]]:
    """Find likely contradictions among high-similarity memories with opposing terms."""
    mems = list(hmem.memories.values())
    conflicts: list[dict[str, Any]] = []
    for i in range(len(mems)):
        for j in range(i + 1, len(mems)):
            a, b = mems[i], mems[j]
            sim = cosine(a.embedding, b.embedding)
            if sim < 0.6:
                continue
            la, lb = a.content.lower(), b.content.lower()
            if any((x in la and y in lb) or (y in la and x in lb) for x, y in _OPPOSING):
                conflicts.append({"a": a.id, "b": b.id, "similarity": round(sim, 3)})
    return conflicts


def auto_resolve() -> dict[str, Any]:
    """Keep the more recent / more confident / more accessed memory; tag the other."""
    resolved, escalated = 0, 0
    for c in scan():
        a, b = hmem.memories.get(c["a"]), hmem.memories.get(c["b"])
        if not a or not b:
            continue
        score_a = a.confidence + 0.01 * a.access_count
        score_b = b.confidence + 0.01 * b.access_count
        margin = abs(score_a - score_b)
        if margin < 0.15:
            escalated += 1
            trust_ledger.record("conflict_detected", details={**c, "decision": "escalate"})
            continue
        loser = b if score_a >= score_b else a
        if "superseded" not in loser.tags:
            loser.tags.append("superseded")
        loser.confidence = max(0.0, loser.confidence - 0.1)
        resolved += 1
        trust_ledger.record("conflict_resolved", memory_id=loser.id, details=c)
    hmem._persist()
    return {"resolved": resolved, "escalated": escalated}
