"""H-MEM — hierarchical, auditable memory shared across the agent graph.

Tiered (short/working/long), with runtime-event mining, hybrid retrieval +
structured reinjection, an append-only trust ledger, and auto conflict
resolution. Persists to data/hmem.json; ledger streams to logs/.
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from app.config import settings
from app.engines.hmem import trust_ledger
from app.tools.embeddings import cosine, embed_one

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _keywords(text: str) -> set[str]:
    return set(_TOKEN_RE.findall(text.lower()))


@dataclass
class Memory:
    id: str
    content: str
    type: str = "general"  # personal | factual | preference | general | procedural
    layer: str = "short_term"  # short_term | working | long_term
    timestamp: str = field(default_factory=_now)
    last_accessed: str = field(default_factory=_now)
    access_count: int = 0
    tags: list[str] = field(default_factory=list)
    confidence: float = 0.7
    source: str = ""
    domain: str = "general"
    entities: list[str] = field(default_factory=list)
    related_to: list[str] = field(default_factory=list)
    agent_id: str = ""
    run_id: str = ""
    task_id: str = ""
    embedding: list[float] = field(default_factory=list)


_LAYER_WEIGHT = {"long_term": 1.0, "working": 0.8, "short_term": 0.6}


class HMemStore:
    def __init__(self) -> None:
        self._path = Path(settings.data_dir) / "hmem.json"
        self._lock = threading.RLock()
        self.memories: dict[str, Memory] = {}
        self._load()

    def _load(self) -> None:
        if self._path.exists():
            try:
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                for m in raw.get("memories", []):
                    self.memories[m["id"]] = Memory(**m)
            except Exception:
                self.memories = {}

    def _persist(self) -> None:
        data = {"memories": [asdict(m) for m in self.memories.values()], "saved_at": _now()}
        self._path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    # --------------------------------------------------------------- write
    def add(
        self,
        content: str,
        *,
        mtype: str = "general",
        layer: str = "short_term",
        tags: Optional[list[str]] = None,
        confidence: float = 0.7,
        source: str = "",
        domain: str = "general",
        entities: Optional[list[str]] = None,
        agent_id: str = "",
        run_id: str = "",
        task_id: str = "",
    ) -> Memory:
        mid = "mem_" + hashlib.sha1(f"{content}:{run_id}:{agent_id}".encode()).hexdigest()[:14]
        with self._lock:
            if mid in self.memories:
                return self.memories[mid]
            mem = Memory(
                id=mid, content=content, type=mtype, layer=layer, tags=sorted(set(tags or [])),
                confidence=confidence, source=source, domain=domain, entities=entities or [],
                agent_id=agent_id, run_id=run_id, task_id=task_id, embedding=embed_one(content),
            )
            self.memories[mid] = mem
            self._persist()
        trust_ledger.record("create", memory_id=mid, actor=agent_id or "hmem",
                            details={"type": mtype, "layer": layer, "domain": domain})
        return mem

    def feedback(self, memory_id: str, signal: str) -> None:
        """signal: helpful | not_helpful | wrong (closes the retrieval→ranking loop)."""
        with self._lock:
            m = self.memories.get(memory_id)
            if not m:
                return
            if signal == "helpful":
                m.access_count += 1
                m.confidence = min(1.0, m.confidence + 0.05)
            elif signal == "not_helpful":
                m.confidence = max(0.0, m.confidence - 0.05)
            elif signal == "wrong":
                m.confidence = max(0.0, m.confidence - 0.2)
                if "review" not in m.tags:
                    m.tags.append("review")
            self._persist()
        trust_ledger.record("feedback", memory_id=memory_id, details={"signal": signal})

    # --------------------------------------------------------------- read
    def retrieve(
        self, query: str, *, top_n: int = 5, threshold: float = 0.35,
        run_id: str = "", domain: Optional[str] = None,
    ) -> dict[str, Any]:
        """Hybrid ranking → structured reinjection payload with trace metadata."""
        q_emb = embed_one(query)
        q_kw = _keywords(query)
        scored: list[tuple[float, Memory]] = []
        for m in self.memories.values():
            sem = cosine(q_emb, m.embedding)
            kw = len(q_kw & _keywords(m.content)) / (len(q_kw) or 1)
            score = 0.6 * sem + 0.25 * kw
            score *= _LAYER_WEIGHT.get(m.layer, 0.6)
            if run_id and m.run_id == run_id:
                score += 0.1
            if domain and m.domain == domain:
                score += 0.05
            if "review" in m.tags:
                score -= 0.1
            scored.append((score, m))
        scored.sort(key=lambda x: x[0], reverse=True)
        picked = [(s, m) for s, m in scored if s >= threshold][:top_n]
        for _, m in picked:
            m.access_count += 1
            m.last_accessed = _now()
            trust_ledger.record("read", memory_id=m.id)
        strategy = "comprehensive" if len(picked) >= 4 else ("task_focused" if picked else "minimal")
        return {
            "memories": [
                {"id": m.id, "content": m.content, "type": m.type, "layer": m.layer,
                 "relevance": round(s, 3), "confidence": m.confidence, "source": m.source}
                for s, m in picked
            ],
            "trace": {"retrievalReason": query[:120], "strategy": strategy,
                       "scanned": len(self.memories)},
        }

    def all(self, limit: int = 500) -> list[dict[str, Any]]:
        items = sorted(self.memories.values(), key=lambda m: m.timestamp, reverse=True)
        return [{k: v for k, v in asdict(m).items() if k != "embedding"} for m in items[:limit]]

    def stats(self) -> dict[str, Any]:
        by_layer: dict[str, int] = {}
        for m in self.memories.values():
            by_layer[m.layer] = by_layer.get(m.layer, 0) + 1
        return {"total": len(self.memories), "by_layer": by_layer, "ledger": trust_ledger.stats()}


hmem = HMemStore()
