"""SharePoint connector via Microsoft Graph (app-only auth with msal)."""
from __future__ import annotations

import hashlib
from typing import Iterable

from app.config import settings
from app.connectors.base import SourceConnector, SourceDocument


class SharePointConnector(SourceConnector):
    type_name = "sharepoint"

    # Per-integration config overrides global env settings (so the UI can configure it).
    def _c(self, key: str, env_key: str) -> str:
        return self.config.get(key) or getattr(settings, env_key, "") or ""

    def is_configured(self) -> bool:
        return bool(self._c("tenant_id", "ms_tenant_id") and self._c("client_id", "ms_client_id")
                    and self._c("client_secret", "ms_client_secret")
                    and self._c("site_id", "sharepoint_site_id"))

    def _token(self) -> str | None:
        try:
            import msal

            app = msal.ConfidentialClientApplication(
                self._c("client_id", "ms_client_id"),
                authority=f"https://login.microsoftonline.com/{self._c('tenant_id', 'ms_tenant_id')}",
                client_credential=self._c("client_secret", "ms_client_secret"),
            )
            res = app.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])
            return res.get("access_token")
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

            site = self._c("site_id", "sharepoint_site_id")
            url = f"https://graph.microsoft.com/v1.0/sites/{site}/drive/root/children"
            headers = {"Authorization": f"Bearer {token}"}
            r = httpx.get(url, headers=headers, timeout=15)
            items = r.json().get("value", [])[:limit]
            docs: list[SourceDocument] = []
            for it in items:
                if "file" not in it:
                    continue
                content = httpx.get(it["@microsoft.graph.downloadUrl"], timeout=20).text
                docs.append(SourceDocument(
                    id="sp_" + hashlib.sha1(it["id"].encode()).hexdigest()[:12],
                    name=it.get("name", "file"), text=content, source="sharepoint",
                ))
            return docs
        except Exception:
            return []
