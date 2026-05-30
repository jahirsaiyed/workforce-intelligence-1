"""Data governance & privacy (BRD NFR-05, AC-09, R-02).

A documented access model + a consent registry: employee-communication
(activity) sources must have a recorded data-access approval before the platform
processes them. Consent is persisted to data/consent.json. PII masking for
ingested text is provided via the resume_parser redactor.
"""
from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import settings

_PATH = Path(settings.data_dir) / "consent.json"
_LOCK = threading.Lock()


def _load() -> dict[str, Any]:
    if _PATH.exists():
        try:
            return json.loads(_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save(data: dict[str, Any]) -> None:
    _PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def record_consent(source: str, *, approver: str, scope: str = "task extraction",
                   approved: bool = True) -> dict[str, Any]:
    with _LOCK:
        data = _load()
        data[source] = {
            "approved": approved, "approver": approver, "scope": scope,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
        }
        _save(data)
    return data[source]


def is_source_approved(source: str) -> bool:
    rec = _load().get(source)
    return bool(rec and rec.get("approved"))


def list_consents() -> dict[str, Any]:
    return _load()


def privacy_policy() -> dict[str, Any]:
    """The documented privacy/access-control approach (AC-09)."""
    return {
        "access_model": "Role-based access (admin / hr_manager / recruiter / viewer) enforced on every "
                        "mutating and data endpoint; least privilege by default.",
        "consent_required_for": "Employee-communication sources (email, Teams, Slack, Jira, ServiceNow, "
                                "Monday) require a recorded data-access approval before processing.",
        "data_minimization": "Only role-relevant task and skill signals are extracted; raw messages are "
                            "not persisted beyond task derivation.",
        "pii_handling": "PII (emails, phone numbers) is redacted from logs; contact details excluded from "
                       "candidate profiles (contact_redacted).",
        "protected_attributes": "Never used in any automated decision; bias audits run separately.",
        "retention": "Run artifacts retained for the assessment + audit period; deletion on request (DSAR).",
        "human_oversight": "Approval gates route high-impact outputs to a human before any action.",
        "positioning": "Decision-support only; final people decisions remain human-led (R-05).",
    }
