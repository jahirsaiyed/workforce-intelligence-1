"""Shared Blackboard — the cross-agent working memory for one workstream run.

Agents read upstream outputs and write their own; the engine persists it to the
WorkstreamRun so the UI and downstream agents see a single source of truth.
"""
from __future__ import annotations

from typing import Any, Optional


class Blackboard:
    def __init__(self, run_id: str, trace_id: str, inputs: Optional[dict[str, Any]] = None) -> None:
        self.run_id = run_id
        self.trace_id = trace_id
        self.inputs: dict[str, Any] = inputs or {}
        self.data: dict[str, Any] = {}          # node_id -> output
        self.artifacts: dict[str, Any] = {}      # named domain artifacts (profile, gaps, ...)
        self.messages: list[dict[str, Any]] = [] # agent-to-agent messages
        self.flags: list[dict[str, Any]] = []     # risk/safety flags
        self.metrics: dict[str, Any] = {
            "retries": 0, "feedback_loops": 0, "fallback_used": False,
            "approvals": 0, "unsupported_claims_removed": 0,
            "tokens_used": 0, "tokens_saved": 0, "agents_invoked": [],
        }

    def set(self, key: str, value: Any) -> None:
        self.data[key] = value

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)

    def put_artifact(self, name: str, value: Any) -> None:
        self.artifacts[name] = value

    def artifact(self, name: str, default: Any = None) -> Any:
        return self.artifacts.get(name, default)

    def message(self, frm: str, to: str, content: str) -> None:
        self.messages.append({"from": frm, "to": to, "content": content})

    def flag(self, source: str, severity: str, detail: str) -> None:
        self.flags.append({"source": source, "severity": severity, "detail": detail})

    def note_agent(self, name: str) -> None:
        if name not in self.metrics["agents_invoked"]:
            self.metrics["agents_invoked"].append(name)

    def add_tokens(self, used: int, saved: int = 0) -> None:
        self.metrics["tokens_used"] += used
        self.metrics["tokens_saved"] += saved

    def snapshot(self) -> dict[str, Any]:
        return {
            "inputs": self.inputs,
            "artifacts": self.artifacts,
            "messages": self.messages[-50:],
            "flags": self.flags,
            "metrics": self.metrics,
        }
