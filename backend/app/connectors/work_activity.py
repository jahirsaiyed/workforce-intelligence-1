"""Work-activity connectors (BRD FR-07..FR-10) — Slack, Teams, Jira, ServiceNow, Monday.

These are `category = "activity"` sources: they yield recent messages/tickets as
text that the WorkActivityAnalyzer turns into actual tasks. Each uses a real API
client when credentials are present and degrades to empty (graceful) otherwise.
"""
from __future__ import annotations

import hashlib
from typing import Iterable

from app.config import settings
from app.connectors.base import SourceConnector, SourceDocument


def _doc(prefix: str, key: str, name: str, text: str, source: str) -> SourceDocument:
    return SourceDocument(id=f"{prefix}_" + hashlib.sha1(key.encode()).hexdigest()[:12],
                          name=name, text=text, source=source)


class SlackConnector(SourceConnector):
    type_name = "slack"
    category = "activity"

    def is_configured(self) -> bool:
        return bool(settings.slack_bot_token)

    def list_documents(self, limit: int = 25) -> Iterable[SourceDocument]:
        if not self.is_configured():
            return []
        try:
            import httpx

            channel = self.config.get("channel", "")
            r = httpx.get("https://slack.com/api/conversations.history",
                          params={"channel": channel, "limit": limit},
                          headers={"Authorization": f"Bearer {settings.slack_bot_token}"}, timeout=15)
            msgs = [m.get("text", "") for m in r.json().get("messages", []) if m.get("text")]
            if not msgs:
                return []
            return [_doc("slack", channel + str(len(msgs)), f"Slack #{channel}",
                         "\n".join(msgs), "slack")]
        except Exception:
            return []


class TeamsConnector(SourceConnector):
    type_name = "teams"
    category = "activity"

    def is_configured(self) -> bool:
        return bool(settings.ms_tenant_id and settings.ms_client_id and settings.ms_client_secret)

    def list_documents(self, limit: int = 25) -> Iterable[SourceDocument]:
        # Uses the same Microsoft Graph app credentials as SharePoint; channel
        # message read requires Graph ChannelMessage.Read.All. Degrades gracefully.
        if not self.is_configured():
            return []
        try:
            import msal
            import httpx

            app = msal.ConfidentialClientApplication(
                settings.ms_client_id,
                authority=f"https://login.microsoftonline.com/{settings.ms_tenant_id}",
                client_credential=settings.ms_client_secret)
            tok = app.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"]).get("access_token")
            team = self.config.get("team_id", "")
            chan = self.config.get("channel_id", "")
            if not (tok and team and chan):
                return []
            url = f"https://graph.microsoft.com/v1.0/teams/{team}/channels/{chan}/messages?$top={limit}"
            r = httpx.get(url, headers={"Authorization": f"Bearer {tok}"}, timeout=15)
            msgs = [(m.get("body") or {}).get("content", "") for m in r.json().get("value", [])]
            msgs = [m for m in msgs if m]
            return [_doc("teams", team + chan, "Teams channel", "\n".join(msgs), "teams")] if msgs else []
        except Exception:
            return []


class JiraConnector(SourceConnector):
    type_name = "jira"
    category = "activity"

    def is_configured(self) -> bool:
        return bool(settings.jira_url and settings.jira_user and settings.jira_token)

    def list_documents(self, limit: int = 25) -> Iterable[SourceDocument]:
        if not self.is_configured():
            return []
        try:
            import httpx

            r = httpx.get(f"{settings.jira_url}/rest/api/2/search",
                          params={"jql": self.config.get("jql", settings.jira_jql), "maxResults": limit},
                          auth=(settings.jira_user, settings.jira_token), timeout=15)
            issues = r.json().get("issues", [])
            lines = [f"jira: {i['key']} {i['fields'].get('summary','')}" for i in issues]
            return [_doc("jira", "".join(lines)[:64], "Jira tasks", "\n".join(lines), "jira")] if lines else []
        except Exception:
            return []


class ServiceNowConnector(SourceConnector):
    type_name = "servicenow"
    category = "activity"

    def is_configured(self) -> bool:
        return bool(settings.servicenow_instance and settings.servicenow_user and settings.servicenow_password)

    def list_documents(self, limit: int = 25) -> Iterable[SourceDocument]:
        if not self.is_configured():
            return []
        try:
            import httpx

            r = httpx.get(f"{settings.servicenow_instance}/api/now/table/incident",
                          params={"sysparm_limit": limit, "sysparm_fields": "number,short_description"},
                          auth=(settings.servicenow_user, settings.servicenow_password),
                          headers={"Accept": "application/json"}, timeout=15)
            rows = r.json().get("result", [])
            lines = [f"servicenow: {x.get('number','')} {x.get('short_description','')}" for x in rows]
            return [_doc("snow", "".join(lines)[:64], "ServiceNow incidents", "\n".join(lines), "servicenow")] if lines else []
        except Exception:
            return []


class MondayConnector(SourceConnector):
    type_name = "monday"
    category = "activity"

    def is_configured(self) -> bool:
        return bool(settings.monday_token and settings.monday_board_id)

    def list_documents(self, limit: int = 25) -> Iterable[SourceDocument]:
        if not self.is_configured():
            return []
        try:
            import httpx

            q = ('{ boards(ids: %s) { items_page(limit: %d) { items { name } } } }'
                 % (settings.monday_board_id, limit))
            r = httpx.post("https://api.monday.com/v2", json={"query": q},
                           headers={"Authorization": settings.monday_token}, timeout=15)
            boards = r.json().get("data", {}).get("boards", [])
            names = [it["name"] for b in boards for it in b.get("items_page", {}).get("items", [])]
            lines = [f"monday: {n}" for n in names]
            return [_doc("monday", "".join(lines)[:64], "Monday items", "\n".join(lines), "monday")] if lines else []
        except Exception:
            return []
