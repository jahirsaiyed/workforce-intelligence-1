"""Local folder connector — watch a directory for resumes/documents."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Iterable

from app.config import settings
from app.connectors.base import SourceConnector, SourceDocument
from app.tools.resume_parser import extract_text

_EXTS = {".txt", ".md", ".pdf", ".docx"}


class FolderConnector(SourceConnector):
    type_name = "folder"

    def _path(self) -> Path:
        return Path(self.config.get("path") or settings.folder_watch_path)

    def is_configured(self) -> bool:
        return self._path().exists()

    def list_documents(self, limit: int = 25) -> Iterable[SourceDocument]:
        root = self._path()
        if not root.exists():
            return []
        docs = []
        for p in sorted(root.glob("**/*"))[:limit]:
            if p.is_file() and p.suffix.lower() in _EXTS:
                text = extract_text(p)
                if text.strip():
                    docs.append(SourceDocument(
                        id="doc_" + hashlib.sha1(str(p).encode()).hexdigest()[:12],
                        name=p.name, text=text, source="folder",
                        metadata={"path": str(p)},
                    ))
        return docs
