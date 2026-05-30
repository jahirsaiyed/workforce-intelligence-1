"""Ingestion pipeline — connector documents → workstream runs (idempotent).

Tracks already-ingested document ids in data/ingested.json so re-polling a
source does not re-process the same resume (resumable, safe to retry).
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from app.config import settings
from app.connectors import get_connector
from app.gateway.gateway import run_workflow
from app.observability.logger import log
from app.schemas import RunRequest

_SEEN_PATH = Path(settings.data_dir) / "ingested.json"
_LOCK = threading.Lock()


def _load_seen() -> set[str]:
    if _SEEN_PATH.exists():
        try:
            return set(json.loads(_SEEN_PATH.read_text(encoding="utf-8")))
        except Exception:
            return set()
    return set()


def _save_seen(seen: set[str]) -> None:
    _SEEN_PATH.write_text(json.dumps(sorted(seen)), encoding="utf-8")


def ingest(connector_type: str, *, config: dict[str, Any] | None = None,
           workstream: str = "workforce_intelligence", limit: int = 25,
           trigger: str = "connector") -> dict[str, Any]:
    connector = get_connector(connector_type, config)

    # Privacy/consent gate (AC-09, R-02): activity (employee-communication) sources
    # require a recorded data-access approval BEFORE we even connect to them.
    from app.governance.data_governance import is_source_approved

    is_activity = connector.category == "activity"
    if is_activity and not is_source_approved(connector_type):
        return {"connector": connector_type, "status": "consent_required", "ingested": 0, "runs": [],
                "note": "Record a data-access consent for this source before ingesting employee communications."}

    if not connector.is_configured():
        return {"connector": connector_type, "status": "unconfigured", "ingested": 0, "runs": []}

    # Activity sources feed agentification (work_activity); document sources feed WI.
    # Document sources are triaged (could be resumes, JDs, questions, leave…) unless the
    # integration pins an explicit workstream. Activity sources go straight to agentification.
    pinned = workstream not in ("workforce_intelligence", "auto", "intake_triage", "", None)

    with _LOCK:
        seen = _load_seen()
        new_docs = [d for d in connector.list_documents(limit) if d.id not in seen]

    runs = []
    for doc in new_docs:
        meta = {"source": doc.source, "document": doc.name}
        if is_activity:
            req = RunRequest(workstream="agentification", work_activity=doc.text, inputs=meta)
        elif pinned:
            req = RunRequest(workstream=workstream, resume_text=doc.text, inputs=meta)
        else:
            # Triage & route by content.
            req = RunRequest(workstream="auto", email_subject=doc.name, text=doc.text, inputs=meta)
        resp = run_workflow(req, trigger=trigger)
        runs.append({"document": doc.name, "run_id": resp.run_id, "status": resp.status,
                     "confidence": resp.confidence})
        seen.add(doc.id)

    with _LOCK:
        _save_seen(seen)
    log.info("Ingested %d new document(s) from %s", len(new_docs), connector_type)
    return {"connector": connector_type, "status": "connected", "ingested": len(new_docs), "runs": runs}
