"""Observability — structured agent trace logging (background_review / evidence).

Emits the canonical trace schema used across the whole platform (matches the
G42 "strong submission" agent_trace.jsonl format). Every node/agent step appends
one JSONL line to logs/agent_trace.jsonl AND publishes to an in-memory event bus
so the admin UI can stream it live over SSE.
"""
from __future__ import annotations

import asyncio
import json
import logging
import sys
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from app.config import settings

_LOG_PATH = Path(settings.logs_dir) / "agent_trace.jsonl"
_LOCK = threading.Lock()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("ascend")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_trace_id(prefix: str = "run") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class EventBus:
    """Tiny async pub/sub for live trace streaming (SSE) — no external infra."""

    def __init__(self) -> None:
        self._subscribers: list[asyncio.Queue] = []
        self._lock = threading.Lock()

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=1000)
        with self._lock:
            self._subscribers.append(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def publish(self, event: dict[str, Any]) -> None:
        with self._lock:
            subs = list(self._subscribers)
        for q in subs:
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass


event_bus = EventBus()


def trace(
    *,
    trace_id: str,
    agent_name: str,
    action: str,
    input_summary: str = "",
    output_summary: str = "",
    target_agent: str = "",
    confidence: float = 1.0,
    retry_count: int = 0,
    status: str = "success",
    run_id: Optional[str] = None,
    node_id: Optional[str] = None,
    extra: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Write one canonical trace event to JSONL + stdout + event bus."""
    record: dict[str, Any] = {
        "timestamp": now_iso(),
        "trace_id": trace_id,
        "agent_name": agent_name,
        "action": action,
        "input_summary": input_summary[:600],
        "output_summary": output_summary[:600],
        "target_agent": target_agent,
        "confidence": round(float(confidence), 3),
        "retry_count": retry_count,
        "status": status,
    }
    if run_id:
        record["run_id"] = run_id
    if node_id:
        record["node_id"] = node_id
    if extra:
        record["extra"] = extra

    line = json.dumps(record, ensure_ascii=False)
    with _LOCK:
        with _LOG_PATH.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    log.info("[%s] %s.%s -> %s (%s)", trace_id, agent_name, action, target_agent or "-", status)
    event_bus.publish({"type": "trace", "data": record})
    return record


def read_trace(trace_id: str) -> list[dict[str, Any]]:
    """Return all trace lines for a given trace_id (judge/UI inspection)."""
    if not _LOG_PATH.exists():
        return []
    out: list[dict[str, Any]] = []
    with _LOG_PATH.open("r", encoding="utf-8") as fh:
        for ln in fh:
            ln = ln.strip()
            if not ln:
                continue
            try:
                rec = json.loads(ln)
            except json.JSONDecodeError:
                continue
            if rec.get("trace_id") == trace_id:
                out.append(rec)
    return out
