"""Database engine + session helpers + audit shortcut."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator, Optional

from sqlmodel import Session, SQLModel, create_engine, select

from app.config import settings
from app.store import models  # noqa: F401  (register tables)
from app.store.models import AuditEvent

_connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, echo=False, connect_args=_connect_args)


def init_db() -> None:
    SQLModel.metadata.create_all(engine)


@contextmanager
def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session


def session_scope() -> Session:
    """For FastAPI Depends."""
    with Session(engine) as session:
        yield session


def audit(
    action: str,
    *,
    actor: str = "system",
    entity_type: str = "",
    entity_id: str = "",
    details: Optional[dict[str, Any]] = None,
) -> None:
    with get_session() as s:
        s.add(
            AuditEvent(
                actor=actor,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                details=details or {},
            )
        )
        s.commit()
