"""SourceConnector ABC (platform_adapters).

One interface for every source. Real connectors call live APIs when credentials
are present and report `not configured` otherwise, degrading gracefully so the
platform always runs. Each connector yields documents with stable ids + text.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Iterable


@dataclass
class SourceDocument:
    id: str
    name: str
    text: str
    source: str
    metadata: dict[str, Any] = field(default_factory=dict)


class SourceConnector(ABC):
    type_name: str = "base"
    # "document" sources carry resumes/JDs/policies; "activity" sources carry
    # work signals (messages/tickets) used for agentification (FR-02).
    category: str = "document"

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        self.config = config or {}

    @abstractmethod
    def is_configured(self) -> bool:
        """True when credentials/paths are available for live use."""

    @abstractmethod
    def list_documents(self, limit: int = 25) -> Iterable[SourceDocument]:
        """Yield documents to ingest (resumes, policy docs, tickets…)."""

    def status(self) -> str:
        return "connected" if self.is_configured() else "unconfigured"
