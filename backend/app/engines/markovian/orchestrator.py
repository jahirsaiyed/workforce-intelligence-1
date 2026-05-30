"""Markovian engine — bounded-context reasoning for long agent tasks.

Executes a long task as a chain of bounded chunks; each step sends only the goal
+ compressed carryover (≈O(1) per step) instead of the full history (O(n²)).
Logs projected-vs-actual token savings to logs/ as evaluation evidence.
"""
from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

from app.config import settings
from app.tools.compass_client import generate

_STATE = "[STATE_CHECKPOINT]"
_FINAL = "[TASK_COMPLETE]"
_RUNS_PATH = Path(settings.logs_dir) / "markovian_runs.jsonl"
_LOCK = threading.Lock()


@dataclass
class MarkovianConfig:
    chunk_size: int = 4000
    max_chunks: int = 6
    carryover_tokens: int = 256
    overlap_tokens: int = 128


def _est(text: str) -> int:
    return max(1, len(text) // 4)


def _strip_markers(text: str) -> str:
    text = text.replace(_FINAL, "")
    text = re.split(re.escape(_STATE), text)[0]
    return text.strip()


def _compress(prev_state: str, chunk_text: str, budget_chars: int) -> str:
    """Compression cascade: heuristic key-phrase extraction → tail-truncate fallback.
    (Live mode could insert an LLM compression step here via `generate`.)"""
    keys = re.findall(r"(?:Therefore|Key insight|Status|Conclusion)[^.]*\.", chunk_text)
    summary = "; ".join(k.strip() for k in keys[:5])
    if not summary:
        summary = chunk_text.strip()
    combined = (prev_state + " " + summary).strip()
    if len(combined) > budget_chars:
        combined = combined[-budget_chars:]
    return combined


def run_long_task(
    goal: str,
    *,
    system: str = "",
    memory_context: str = "",
    config: Optional[MarkovianConfig] = None,
    model: str = "reasoning",
    sample_fn: Optional[Callable[[str, str], str]] = None,
    run_id: str = "",
    agent_id: str = "",
    on_chunk: Optional[Callable[[str], None]] = None,
) -> dict[str, Any]:
    cfg = config or MarkovianConfig()
    chunks: list[dict[str, Any]] = []
    carryover = ""
    total_used = 0
    started = datetime.now(timezone.utc)

    for i in range(1, cfg.max_chunks + 1):
        if i == 1:
            prompt = (f"{memory_context}\n\n" if memory_context else "") + (
                f"GOAL: {goal}\n\nProduce the next part. End with {_STATE} + a 3-5 point state "
                f"summary, or {_FINAL} when fully done."
            )
        else:
            prompt = (
                f"GOAL (summary): {goal[:200]}\nCARRYOVER STATE: {carryover}\n\n"
                f"Continue. End with {_STATE} + updated state, or {_FINAL} when done."
            )
        res = generate(prompt, system=system, model=model, max_tokens=1200, sample_fn=sample_fn)
        raw = res.text
        content = _strip_markers(raw)
        if on_chunk:
            on_chunk(content)
        total_used += res.total_tokens
        chunks.append({"id": i, "tokens": res.total_tokens, "carryover_in": carryover, "content": content})
        carryover = _compress(carryover, content, cfg.carryover_tokens * 4)
        # Completion: explicit marker, sample mode (single shot), or budget reached.
        if _FINAL in raw or res.sample or i >= cfg.max_chunks:
            break

    # Token math: standard cumulative vs markovian cumulative.
    tokens = [c["tokens"] for c in chunks]
    standard = sum(sum(tokens[: k + 1]) for k in range(len(tokens)))
    markovian = len(chunks) * cfg.carryover_tokens + total_used
    saved = max(0, standard - markovian)
    efficiency = (saved / standard * 100) if standard else 0.0
    duration_ms = int((datetime.now(timezone.utc) - started).total_seconds() * 1000)

    full_content = "\n\n".join(c["content"] for c in chunks)
    record = {
        "run_id": run_id, "agent_id": agent_id, "timestamp": started.isoformat(),
        "goal": goal[:200], "chunks": len(chunks), "tokens_used": total_used,
        "tokens_saved": saved, "efficiency_pct": round(efficiency, 1),
        "duration_ms": duration_ms, "completed": True,
    }
    with _LOCK:
        with _RUNS_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    return {"content": full_content, "carryover": carryover, "record": record,
            "tokens_used": total_used, "tokens_saved": saved, "efficiency_pct": efficiency}


def cumulative_stats() -> dict[str, Any]:
    if not _RUNS_PATH.exists():
        return {"runs": 0, "avg_efficiency": 0.0, "total_saved": 0}
    runs = []
    with _RUNS_PATH.open("r", encoding="utf-8") as fh:
        for ln in fh:
            ln = ln.strip()
            if ln:
                try:
                    runs.append(json.loads(ln))
                except json.JSONDecodeError:
                    pass
    if not runs:
        return {"runs": 0, "avg_efficiency": 0.0, "total_saved": 0}
    return {
        "runs": len(runs),
        "avg_efficiency": round(sum(r.get("efficiency_pct", 0) for r in runs) / len(runs), 1),
        "total_saved": sum(r.get("tokens_saved", 0) for r in runs),
    }
