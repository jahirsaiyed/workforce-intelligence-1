"""World Model — shared, queryable, grounded state for the whole agent graph.

Canonical entities (candidates, employees, skills, occupations, roles, tickets…),
contexts (sources/runs), and relationships. Content-hash IDs let independent
agents converge on identity without coordination. Append-only log + canonical
store give provenance and make ingest idempotent/resumable.
"""
from __future__ import annotations

import hashlib
import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from app.config import settings
from app.tools.embeddings import cosine, embed_one


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def stable_entity_id(etype: str, name: str) -> str:
    h = hashlib.sha1(f"{etype}:{name.strip().lower()}".encode()).hexdigest()[:16]
    return f"ent_{h}"


class WorldModel:
    def __init__(self) -> None:
        self._path = Path(settings.data_dir) / "world_model.json"
        self._append = Path(settings.data_dir) / "world_model_append.jsonl"
        self._lock = threading.RLock()
        self.entities: dict[str, dict[str, Any]] = {}
        self.relationships: dict[str, dict[str, Any]] = {}
        self._load()

    # ----------------------------------------------------------------- I/O
    def _load(self) -> None:
        if self._path.exists():
            try:
                data = json.loads(self._path.read_text(encoding="utf-8"))
                self.entities = data.get("entities", {})
                self.relationships = data.get("relationships", {})
            except Exception:
                self.entities, self.relationships = {}, {}

    def _persist(self) -> None:
        tmp = {"entities": self.entities, "relationships": self.relationships, "saved_at": _now()}
        self._path.write_text(json.dumps(tmp, ensure_ascii=False, indent=2), encoding="utf-8")

    def _log_append(self, kind: str, record: dict[str, Any]) -> None:
        with self._append.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"kind": kind, "at": _now(), "record": record}, ensure_ascii=False) + "\n")

    # ------------------------------------------------------------- entities
    def upsert_entity(
        self,
        *,
        etype: str,
        name: str,
        properties: Optional[dict[str, Any]] = None,
        description: str = "",
        tags: Optional[list[str]] = None,
        aliases: Optional[list[str]] = None,
        confidence: float = 0.8,
        agent_id: str = "",
        run_id: str = "",
        source: str = "",
        embed_text: Optional[str] = None,
    ) -> str:
        """Idempotent merge: latest-wins atomic fields, union set fields,
        longest-text-wins description. Returns the stable entity id."""
        eid = stable_entity_id(etype, name)
        with self._lock:
            ent = self.entities.get(eid)
            prov = {"source": source, "agent_id": agent_id, "run_id": run_id, "at": _now()}
            if ent is None:
                ent = {
                    "id": eid,
                    "type": etype,
                    "name": name,
                    "description": description,
                    "properties": properties or {},
                    "tags": sorted(set(tags or [])),
                    "aliases": sorted(set(aliases or [])),
                    "mention_count": 1,
                    "first_seen": _now(),
                    "last_seen": _now(),
                    "confidence": confidence,
                    "state": "active",
                    "provenance": [prov],
                    "embedding": embed_one(embed_text or f"{name} {description}"),
                }
            else:
                ent["mention_count"] += 1
                ent["last_seen"] = _now()
                ent["confidence"] = max(ent.get("confidence", 0.0), confidence)
                if len(description) > len(ent.get("description", "")):
                    ent["description"] = description
                ent["properties"].update(properties or {})
                ent["tags"] = sorted(set(ent.get("tags", [])) | set(tags or []))
                ent["aliases"] = sorted(set(ent.get("aliases", [])) | set(aliases or []))
                ent["provenance"].append(prov)
                if embed_text:
                    ent["embedding"] = embed_one(embed_text)
            self.entities[eid] = ent
            self._log_append("entity", {"id": eid, "type": etype, "name": name, "prov": prov})
            self._persist()
        return eid

    def add_relationship(
        self, from_id: str, to_id: str, rtype: str, *, properties: Optional[dict] = None,
        confidence: float = 0.8, run_id: str = "", agent_id: str = "",
    ) -> str:
        rid = f"rel_{hashlib.sha1(f'{from_id}:{rtype}:{to_id}'.encode()).hexdigest()[:16]}"
        with self._lock:
            self.relationships[rid] = {
                "id": rid, "from": from_id, "to": to_id, "type": rtype,
                "properties": properties or {}, "confidence": confidence,
                "run_id": run_id, "agent_id": agent_id, "at": _now(),
            }
            self._log_append("relationship", self.relationships[rid])
            self._persist()
        return rid

    def get_entity(self, eid: str) -> Optional[dict[str, Any]]:
        return self.entities.get(eid)

    def list_entities(self, etype: Optional[str] = None, limit: int = 200) -> list[dict[str, Any]]:
        items = [e for e in self.entities.values() if etype is None or e["type"] == etype]
        items.sort(key=lambda e: e.get("last_seen", ""), reverse=True)
        return [self._public(e) for e in items[:limit]]

    def neighbors(self, eid: str) -> list[dict[str, Any]]:
        out = []
        for r in self.relationships.values():
            if r["from"] == eid and r["to"] in self.entities:
                out.append({"relation": r["type"], "entity": self._public(self.entities[r["to"]])})
            elif r["to"] == eid and r["from"] in self.entities:
                out.append({"relation": f"{r['type']}_of", "entity": self._public(self.entities[r["from"]])})
        return out

    # --------------------------------------------------------- context build
    def build_context(self, intent: str, *, etypes: Optional[list[str]] = None, top_n: int = 8) -> dict[str, Any]:
        """Return a structured context payload (not a pre-rendered string) +
        trace metadata, for any consuming agent to format."""
        q = embed_one(intent)
        scored = []
        for e in self.entities.values():
            if etypes and e["type"] not in etypes:
                continue
            sim = cosine(q, e.get("embedding", []))
            recency = 0.1 if e.get("state") == "active" else 0.0
            scored.append((sim + recency, e))
        scored.sort(key=lambda x: x[0], reverse=True)
        chosen = [self._public(e) for _, e in scored[:top_n]]
        return {
            "intent": intent,
            "entities": chosen,
            "trace": {
                "selectionReason": "embedding similarity + active-state boost",
                "strategy": "task_focused",
                "candidates": len(scored),
            },
        }

    @staticmethod
    def _public(e: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in e.items() if k != "embedding"}

    def stats(self) -> dict[str, Any]:
        by_type: dict[str, int] = {}
        for e in self.entities.values():
            by_type[e["type"]] = by_type.get(e["type"], 0) + 1
        return {
            "entities": len(self.entities),
            "relationships": len(self.relationships),
            "by_type": by_type,
        }


world_model = WorldModel()
