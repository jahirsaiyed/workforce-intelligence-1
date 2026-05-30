"""H-MEM trust layer — append-only audit ledger (JSONL → logs/, evaluation evidence)."""
from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from app.config import settings

_PATH = Path(settings.logs_dir) / "hmem_ledger.jsonl"
_LOCK = threading.Lock()


def record(action: str, *, memory_id: str = "", actor: str = "hmem", details: Optional[dict[str, Any]] = None) -> None:
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "memoryId": memory_id,
        "action": action,
        "actor": actor,
        "details": details or {},
    }
    with _LOCK:
        with _PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def stats() -> dict[str, Any]:
    if not _PATH.exists():
        return {"entries": 0, "by_action": {}}
    by_action: dict[str, int] = {}
    n = 0
    with _PATH.open("r", encoding="utf-8") as fh:
        for ln in fh:
            ln = ln.strip()
            if not ln:
                continue
            try:
                a = json.loads(ln).get("action", "?")
            except json.JSONDecodeError:
                continue
            by_action[a] = by_action.get(a, 0) + 1
            n += 1
    return {"entries": n, "by_action": by_action}
