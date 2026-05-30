"""Scheduled / autonomous polling (scheduled_tasks).

Polls enabled integrations whose schedule_seconds > 0 and a folder watcher, so
the platform works on its own with minimal human-in-the-loop. Uses APScheduler
when available; otherwise a lightweight threading fallback.
"""
from __future__ import annotations

import threading
from typing import Optional

from app.config import settings
from app.ingestion.pipeline import ingest
from app.observability.logger import log
from app.store.db import get_session
from app.store.models import IntegrationConfig
from sqlmodel import select

_scheduler = None
_fallback_timer: Optional[threading.Timer] = None


def _poll_all() -> None:
    try:
        with get_session() as s:
            integrations = s.exec(
                select(IntegrationConfig).where(IntegrationConfig.enabled == True)  # noqa: E712
            ).all()
        for integ in integrations:
            if integ.schedule_seconds and integ.schedule_seconds > 0:
                ingest(integ.connector_type, config=integ.config,
                       workstream=integ.config.get("workstream", "workforce_intelligence"),
                       trigger="schedule")
        # Always poll the local inbox folder for drop-in resumes.
        ingest("folder", trigger="file-drop")
    except Exception as exc:  # never let the scheduler thread die
        log.warning("Scheduler poll error: %s", exc)


def start_scheduler(interval_seconds: int = 60) -> None:
    global _scheduler, _fallback_timer
    try:
        from apscheduler.schedulers.background import BackgroundScheduler

        _scheduler = BackgroundScheduler(daemon=True)
        _scheduler.add_job(_poll_all, "interval", seconds=interval_seconds, id="poll_sources",
                           replace_existing=True)
        _scheduler.start()
        log.info("APScheduler started (every %ss)", interval_seconds)
    except Exception:
        def _loop():
            _poll_all()
            global _fallback_timer
            _fallback_timer = threading.Timer(interval_seconds, _loop)
            _fallback_timer.daemon = True
            _fallback_timer.start()

        _fallback_timer = threading.Timer(interval_seconds, _loop)
        _fallback_timer.daemon = True
        _fallback_timer.start()
        log.info("Fallback scheduler started (every %ss)", interval_seconds)


def stop_scheduler() -> None:
    global _scheduler, _fallback_timer
    if _scheduler:
        _scheduler.shutdown(wait=False)
        _scheduler = None
    if _fallback_timer:
        _fallback_timer.cancel()
        _fallback_timer = None
