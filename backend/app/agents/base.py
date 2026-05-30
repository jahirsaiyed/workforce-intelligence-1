"""Agent base — context, registry, and the shared run contract.

An agent handler is a function `(blackboard, ctx) -> AgentResult`. WI specialist
agents are code handlers (deterministic + tool-backed, offline-capable); the ~12
enterprise agents run through the prompt-only `generic` runner. Both emit the
canonical trace and write to H-MEM + World Model.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from app.engines.hmem.store import hmem
from app.engines.world_model.store import world_model
from app.observability.logger import trace
from app.schemas import AgentResult

AGENT_HANDLERS: dict[str, Callable[..., AgentResult]] = {}


def register_agent(name: str) -> Callable:
    def deco(fn: Callable[..., AgentResult]) -> Callable[..., AgentResult]:
        AGENT_HANDLERS[name] = fn
        return fn
    return deco


@dataclass
class AgentContext:
    run_id: str
    trace_id: str
    node_id: str = ""
    agent_name: str = ""
    config: dict[str, Any] = field(default_factory=dict)
    retry_count: int = 0

    def memory_context(self, query: str, top_n: int = 5) -> str:
        """Build an H-MEM reinjection block for the prompt."""
        payload = hmem.retrieve(query, top_n=top_n, run_id=self.run_id)
        if not payload["memories"]:
            return ""
        lines = [f"- {m['content']} (rel={m['relevance']})" for m in payload["memories"]]
        return "[RELEVANT MEMORIES]\n" + "\n".join(lines)

    def world_context(self, intent: str, etypes: Optional[list[str]] = None) -> dict[str, Any]:
        return world_model.build_context(intent, etypes=etypes)


def run_agent(name: str, blackboard, ctx: AgentContext) -> AgentResult:
    """Dispatch to a registered handler, falling back to the generic runner."""
    handler = AGENT_HANDLERS.get(name) or AGENT_HANDLERS.get("generic")
    result = handler(blackboard, ctx)
    display = result.agent or name  # configured agent name (esp. for generic runner)
    blackboard.note_agent(display)
    # Persist a memory of this step and emit the trace.
    hmem.add(
        f"{display}: {result.summary}",
        mtype="procedural", layer="working", domain="hr",
        agent_id=display, run_id=ctx.run_id, task_id=ctx.node_id,
        tags=[result.action or "step"], confidence=result.confidence,
    )
    trace(
        trace_id=ctx.trace_id, run_id=ctx.run_id, node_id=ctx.node_id,
        agent_name=display, action=result.action or "execute",
        input_summary=str(blackboard.inputs)[:300],
        output_summary=result.summary, target_agent=result.target_agent,
        confidence=result.confidence, retry_count=ctx.retry_count, status=result.status,
    )
    return result
