"""IMAP email connector — fetch resume attachments / message bodies from a mailbox."""
from __future__ import annotations

import hashlib
from typing import Iterable

from app.config import settings
from app.connectors.base import SourceConnector, SourceDocument


class EmailImapConnector(SourceConnector):
    type_name = "email_imap"

    def _cfg(self, key: str, default: str = "") -> str:
        return self.config.get(key) or getattr(settings, f"imap_{key}", default) or default

    def is_configured(self) -> bool:
        return bool(self._cfg("host") and self._cfg("user") and self._cfg("password"))

    def list_documents(self, limit: int = 25) -> Iterable[SourceDocument]:
        if not self.is_configured():
            return []
        try:
            import email
            import imaplib

            host = self._cfg("host")
            port = int(self.config.get("port") or settings.imap_port)
            box = imaplib.IMAP4_SSL(host, port)
            box.login(self._cfg("user"), self._cfg("password"))
            box.select("INBOX")
            _, ids = box.search(None, "ALL")
            docs: list[SourceDocument] = []
            for msg_id in ids[0].split()[-limit:]:
                _, data = box.fetch(msg_id, "(RFC822)")
                msg = email.message_from_bytes(data[0][1])
                body = ""
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body += part.get_payload(decode=True).decode(errors="ignore")
                if body.strip():
                    docs.append(SourceDocument(
                        id="email_" + hashlib.sha1(msg_id).hexdigest()[:12],
                        name=str(msg.get("Subject", "email")), text=body, source="email_imap",
                        metadata={"from": str(msg.get("From", ""))},
                    ))
            box.logout()
            return docs
        except Exception:
            return []
