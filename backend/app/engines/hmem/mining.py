"""H-MEM acquisition — mine memories from runtime agent events.

Live mode asks the model for a strict JSON array of memory strings; SAMPLE_MODE
falls back to a concise direct summary so capture continuity is preserved under
shared quota (the Meterless no-model fallback).
"""
from __future__ import annotations

from typing import Any

from app.engines.hmem.store import hmem
from app.tools.compass_client import generate_json

_EVENT_TYPE = {
    "tool_result": "factual",
    "handoff": "procedural",
    "node_complete": "general",
    "verdict": "preference",
    "outcome": "procedural",
}

_MINE_SYS = (
    "Extract 1-4 durable, reusable memory statements from this agent event. "
    'Return strict JSON: {"memories": ["...", "..."]}. Be concise and factual.'
)


def _sample_mine(prompt: str, system: str) -> dict[str, Any]:
    # Heuristic: take the first informative sentence as a single memory.
    text = prompt.split("CONTENT:", 1)[-1].strip()
    first = text.split(". ")[0][:200]
    return {"memories": [first] if first else []}


def mine_event(
    event_type: str, content: str, *, domain: str = "general", agent_id: str = "",
    run_id: str = "", task_id: str = "", tags: list[str] | None = None,
) -> list[str]:
    if not content.strip():
        return []
    prompt = f"EVENT_TYPE: {event_type}\nCONTENT: {content[:1500]}"
    data, _ = generate_json(prompt, system=_MINE_SYS, sample_fn=_sample_mine)
    mems = [m for m in data.get("memories", []) if isinstance(m, str) and m.strip()]
    mtype = _EVENT_TYPE.get(event_type, "general")
    for m in mems:
        hmem.add(m, mtype=mtype, layer="working", domain=domain, tags=tags or [event_type],
                 agent_id=agent_id, run_id=run_id, task_id=task_id, source=event_type)
    return mems
