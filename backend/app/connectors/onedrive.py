"""OneDrive connector via Microsoft Graph (app-only auth).

Reads files from a user's OneDrive (`user` UPN) or a specific drive (`drive_id`).
Uses the same Microsoft app credentials as SharePoint/Teams; per-integration
config overrides global env. Degrades gracefully when unconfigured.
"""
from __future__ import annotations

import hashlib
from typing import Iterable

from app.config import settings
from app.connectors.base import SourceConnector, SourceDocument


class OneDriveConnector(SourceConnector):
    type_name = "onedrive"

    def _c(self, key: str, env_key: str = "") -> str:
        return self.config.get(key) or (getattr(settings, env_key, "") if env_key else "") or ""

    def is_configured(self) -> bool:
        return bool(self._c("tenant_id", "ms_tenant_id") and self._c("client_id", "ms_client_id")
                    and self._c("client_secret", "ms_client_secret")
                    and (self._c("user") or self._c("drive_id")))

    def _token(self) -> str | None:
        try:
            import msal

            app = msal.ConfidentialClientApplication(
                self._c("client_id", "ms_client_id"),
                authority=f"https://login.microsoftonline.com/{self._c('tenant_id', 'ms_tenant_id')}",
                client_credential=self._c("client_secret", "ms_client_secret"),
            )
            return app.acquire_token_for_client(
                scopes=["https://graph.microsoft.com/.default"]).get("access_token")
        except Exception:
            return None

    def list_documents(self, limit: int = 25) -> Iterable[SourceDocument]:
        if not self.is_configured():
            return []
        token = self._token()
        if not token:
            return []
        try:
            import httpx

            drive_id = self._c("drive_id")
            user = self._c("user")
            base = (f"https://graph.microsoft.com/v1.0/drives/{drive_id}"
                    if drive_id else f"https://graph.microsoft.com/v1.0/users/{user}/drive")
            r = httpx.get(f"{base}/root/children", headers={"Authorization": f"Bearer {token}"}, timeout=15)
            docs: list[SourceDocument] = []
            for it in r.json().get("value", [])[:limit]:
                if "file" not in it:
                    continue
                content = httpx.get(it["@microsoft.graph.downloadUrl"], timeout=20).text
                docs.append(SourceDocument(
                    id="od_" + hashlib.sha1(it["id"].encode()).hexdigest()[:12],
                    name=it.get("name", "file"), text=content, source="onedrive",
                ))
            return docs
        except Exception:
            return []
