"""Connector registry — type name → connector class."""
from __future__ import annotations

from typing import Any

from app.connectors.base import SourceConnector
from app.connectors.confluence import ConfluenceConnector
from app.connectors.email_imap import EmailImapConnector
from app.connectors.folder import FolderConnector
from app.connectors.gdrive import GDriveConnector
from app.connectors.onedrive import OneDriveConnector
from app.connectors.sample import SampleConnector
from app.connectors.sharepoint import SharePointConnector
from app.connectors.work_activity import (
    JiraConnector,
    MondayConnector,
    ServiceNowConnector,
    SlackConnector,
    TeamsConnector,
)

CONNECTOR_TYPES: dict[str, type[SourceConnector]] = {
    # document sources (resumes / JDs / policies)
    "folder": FolderConnector,
    "email_imap": EmailImapConnector,
    "sharepoint": SharePointConnector,
    "onedrive": OneDriveConnector,
    "confluence": ConfluenceConnector,
    "gdrive": GDriveConnector,
    "sample": SampleConnector,
    # work-activity sources (messages / tickets) → agentification (FR-07..FR-10)
    "slack": SlackConnector,
    "teams": TeamsConnector,
    "jira": JiraConnector,
    "servicenow": ServiceNowConnector,
    "monday": MondayConnector,
}


def get_connector(connector_type: str, config: dict[str, Any] | None = None) -> SourceConnector:
    cls = CONNECTOR_TYPES.get(connector_type, SampleConnector)
    return cls(config or {})
