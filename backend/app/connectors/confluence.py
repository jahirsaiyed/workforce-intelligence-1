"""Confluence connector via the Atlassian REST API (policy docs / knowledge base)."""
from __future__ import annotations

import hashlib
import re
from typing import Iterable

from app.config import settings
from app.connectors.base import SourceConnector, SourceDocument


def _strip_html(html: str) -> str:
    return re.sub(r"<[^>]+>", " ", html or "").strip()


class ConfluenceConnector(SourceConnector):
    type_name = "confluence"

    def _c(self, key: str, env_key: str) -> str:
        return self.config.get(key) or getattr(settings, env_key, "") or ""

    def is_configured(self) -> bool:
        return bool(self._c("url", "confluence_url") and self._c("user", "confluence_user")
                    and self._c("api_token", "confluence_api_token"))

    def list_documents(self, limit: int = 25) -> Iterable[SourceDocument]:
        if not self.is_configured():
            return []
        try:
            from atlassian import Confluence

            cf = Confluence(url=self._c("url", "confluence_url"), username=self._c("user", "confluence_user"),
                            password=self._c("api_token", "confluence_api_token"), cloud=True)
            space = self._c("space", "confluence_space") or None
            pages = cf.get_all_pages_from_space(space, start=0, limit=limit, expand="body.storage") \
                if space else cf.cql(f"type=page order by created desc", limit=limit).get("results", [])
            docs: list[SourceDocument] = []
            for p in pages:
                body = (((p.get("body") or {}).get("storage") or {}).get("value")) or ""
                docs.append(SourceDocument(
                    id="cf_" + hashlib.sha1(str(p.get("id", p.get("title"))).encode()).hexdigest()[:12],
                    name=p.get("title", "page"), text=_strip_html(body), source="confluence",
                ))
            return docs
        except Exception:
            return []
