"""Internal employee pool (BRD FR-24/25) — the workforce we match against future needs.

Loads a bundled sample roster (or `data/employees.json` if provided). In a real
deployment this is fed by an HRIS connector; here it stays offline-friendly.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import settings


@lru_cache
def load_employees() -> list[dict[str, Any]]:
    for fname in ("employees.json", "sample_employees.json"):
        p = Path(settings.data_dir) / fname
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8")).get("employees", [])
            except Exception:
                return []
    return []
