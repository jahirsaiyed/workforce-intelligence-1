"""Google Drive connector (service-account auth)."""
from __future__ import annotations

import hashlib
from typing import Iterable

from app.config import settings
from app.connectors.base import SourceConnector, SourceDocument


class GDriveConnector(SourceConnector):
    type_name = "gdrive"

    def _c(self, key: str, env_key: str) -> str:
        return self.config.get(key) or getattr(settings, env_key, "") or ""

    def is_configured(self) -> bool:
        return bool(self._c("credentials_json", "gdrive_credentials_json")
                    and self._c("folder_id", "gdrive_folder_id"))

    def list_documents(self, limit: int = 25) -> Iterable[SourceDocument]:
        if not self.is_configured():
            return []
        try:
            from google.oauth2 import service_account
            from googleapiclient.discovery import build

            creds = service_account.Credentials.from_service_account_file(
                self._c("credentials_json", "gdrive_credentials_json"),
                scopes=["https://www.googleapis.com/auth/drive.readonly"],
            )
            svc = build("drive", "v3", credentials=creds)
            q = f"'{self._c('folder_id', 'gdrive_folder_id')}' in parents and trashed=false"
            files = svc.files().list(q=q, pageSize=limit, fields="files(id,name,mimeType)").execute().get("files", [])
            docs: list[SourceDocument] = []
            for f in files:
                try:
                    data = svc.files().export(fileId=f["id"], mimeType="text/plain").execute()
                    text = data.decode(errors="ignore") if isinstance(data, bytes) else str(data)
                except Exception:
                    text = ""
                docs.append(SourceDocument(
                    id="gd_" + hashlib.sha1(f["id"].encode()).hexdigest()[:12],
                    name=f.get("name", "file"), text=text, source="gdrive",
                ))
            return docs
        except Exception:
            return []
