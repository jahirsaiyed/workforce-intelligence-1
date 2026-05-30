"""O*NET ontology — skill/occupation taxonomy + embedding-based matching.

Loads the bundled O*NET subset (or a fuller download placed in data/onet.json),
builds an embedding index over occupations and the distinct skill vocabulary,
and exposes: map_skill (free-text → canonical O*NET skill), match_roles
(profile skills → ranked occupations), and role requirements lookup.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from app.config import settings
from app.tools.embeddings import cosine, embed, embed_one


@lru_cache
def _load() -> dict[str, Any]:
    # Prefer a full download if present, else the bundled sample.
    for fname in ("onet.json", "onet_sample.json"):
        p = Path(settings.data_dir) / fname
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    return {"occupations": []}


class OnetOntology:
    def __init__(self) -> None:
        data = _load()
        self.occupations: list[dict[str, Any]] = data.get("occupations", [])
        # distinct skill vocabulary
        skills: dict[str, dict[str, Any]] = {}
        for occ in self.occupations:
            for s in occ.get("skills", []):
                skills.setdefault(s["name"], {"name": s["name"], "occupations": []})
                skills[s["name"]]["occupations"].append(occ["code"])
        self.skills = list(skills.values())
        self._skill_names = [s["name"] for s in self.skills]
        self._skill_emb = embed(self._skill_names) if self._skill_names else []
        self._occ_text = [f"{o['title']}. {o.get('description','')} Skills: " +
                          ", ".join(s["name"] for s in o.get("skills", [])) for o in self.occupations]
        self._occ_emb = embed(self._occ_text) if self._occ_text else []

    # ---------------------------------------------------------- skill map
    def map_skill(self, skill: str, threshold: float = 0.5) -> Optional[dict[str, Any]]:
        if not self._skill_emb:
            return None
        q = embed_one(skill)
        best_i, best = -1, 0.0
        for i, emb in enumerate(self._skill_emb):
            sim = cosine(q, emb)
            if sim > best:
                best, best_i = sim, i
        if best_i < 0 or best < threshold:
            return {"input": skill, "onet_id": None, "onet_name": None, "similarity": round(best, 3)}
        s = self.skills[best_i]
        return {"input": skill, "onet_id": s["name"], "onet_name": s["name"],
                "similarity": round(best, 3)}

    # --------------------------------------------------------- role match
    def match_roles(self, profile_skills: list[str], top_n: int = 5) -> list[dict[str, Any]]:
        if not self._occ_emb or not profile_skills:
            return []
        q = embed_one(", ".join(profile_skills))
        profile_set = {s.lower() for s in profile_skills}
        ranked = []
        for i, occ in enumerate(self.occupations):
            sim = cosine(q, self._occ_emb[i])
            req = [s["name"] for s in occ.get("skills", [])]
            covered = sum(1 for r in req if r.lower() in profile_set)
            coverage = covered / (len(req) or 1)
            score = 0.6 * sim + 0.4 * coverage
            ranked.append({
                "role": occ["title"], "onet_id": occ["code"],
                "score": round(score, 3), "coverage_pct": round(coverage * 100, 1),
                "rationale": f"{covered}/{len(req)} required skills matched; semantic fit {sim:.2f}",
            })
        ranked.sort(key=lambda x: x["score"], reverse=True)
        return ranked[:top_n]

    def role_requirements(self, role: str) -> Optional[dict[str, Any]]:
        rl = role.strip().lower()
        for occ in self.occupations:
            if occ["title"].lower() == rl or occ["code"] == role:
                return occ
        # fuzzy by embedding
        if self._occ_emb:
            q = embed_one(role)
            best_i, best = -1, 0.0
            for i, emb in enumerate(self._occ_emb):
                sim = cosine(q, emb)
                if sim > best:
                    best, best_i = sim, i
            if best_i >= 0 and best > 0.45:
                return self.occupations[best_i]
        return None

    def titles(self) -> list[str]:
        return [o["title"] for o in self.occupations]


@lru_cache
def get_onet() -> OnetOntology:
    return OnetOntology()
