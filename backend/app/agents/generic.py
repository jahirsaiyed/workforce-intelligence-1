"""Generic prompt-only agent runner — backs the ~12 enterprise HR agents.

Driven entirely by the AgentDef system prompt (config-driven). Builds an H-MEM +
World Model context block, calls Compass (strict JSON), and stores the structured
output. In SAMPLE_MODE it returns a deterministic, role-aware stub.
"""
from __future__ import annotations

from typing import Any

from app.agents.base import AgentContext, register_agent
from app.schemas import AgentResult
from app.tools.compass_client import generate_json

_SYS_TMPL = (
    "{system_prompt}\n\nReturn strict JSON with keys: summary (string), "
    "output (object), confidence (0-1), status (success|needs_revision|flagged)."
)


def _sample(prompt: str, system: str) -> dict[str, Any]:
    role = system.split(".")[0][:80] if system else "HR agent"
    return {"summary": f"[sample] {role} completed its step.",
            "output": {"note": "sample-mode deterministic output"}, "confidence": 0.75,
            "status": "success"}


@register_agent("generic")
def run(blackboard, ctx: AgentContext) -> AgentResult:
    cfg = ctx.config or {}
    agent_name = cfg.get("agent_name", ctx.agent_name or "GenericAgent")
    system_prompt = cfg.get("system_prompt", f"You are {agent_name}, an enterprise HR agent.")
    intent = cfg.get("intent", agent_name)

    mem = ctx.memory_context(intent)
    world = ctx.world_context(intent)
    prompt = (
        f"{mem}\n\nWORLD CONTEXT: {world['entities'][:5]}\n\n"
        f"INPUTS: {blackboard.inputs}\n\nUpstream artifacts: {list(blackboard.artifacts.keys())}\n\n"
        f"Perform your role: {intent}"
    )
    data, res = generate_json(prompt, system=_SYS_TMPL.format(system_prompt=system_prompt),
                              sample_fn=_sample)
    blackboard.add_tokens(res.total_tokens)

    output = data.get("output", {}) if isinstance(data.get("output"), dict) else {}
    summary = data.get("summary", f"{agent_name} step complete.")
    blackboard.put_artifact(cfg.get("artifact_key", agent_name.lower()), {
        "summary": summary, "output": output, "confidence": data.get("confidence", 0.75),
    })
    return AgentResult(
        agent=agent_name, action=cfg.get("action", "execute"),
        output=output, summary=summary,
        confidence=float(data.get("confidence", 0.75) or 0.75),
        status=data.get("status", "success"),
    )
