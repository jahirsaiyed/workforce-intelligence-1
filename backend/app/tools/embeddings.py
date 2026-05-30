"""Embeddings — Compass text-embedding-3-large with a deterministic local fallback.

The local fallback hashes token n-grams into a fixed-dimension L2-normalized
vector so cosine similarity is meaningful offline (used for O*NET skill/role
matching in SAMPLE_MODE).
"""
from __future__ import annotations

import hashlib
import math
import re
from typing import Iterable

from app.config import settings
from app.observability.logger import log
from app.tools.compass_client import _client

_DIM = 256
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _local_embed(text: str) -> list[float]:
    vec = [0.0] * _DIM
    toks = _tokens(text)
    if not toks:
        return vec
    # unigrams + bigrams for a little structure
    grams = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]
    for g in grams:
        idx = int(hashlib.md5(g.encode()).hexdigest(), 16) % _DIM
        vec[idx] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def embed(texts: Iterable[str]) -> list[list[float]]:
    texts = list(texts)
    if not texts:
        return []
    if settings.has_compass and _client is not None:
        try:
            resp = _client.embeddings.create(model=settings.embedding_model, input=texts)
            return [d.embedding for d in resp.data]
        except Exception as exc:  # graceful fallback
            log.warning("Embedding call failed (%s); using local fallback", exc)
    return [_local_embed(t) for t in texts]


def embed_one(text: str) -> list[float]:
    return embed([text])[0]


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b:
        return 0.0
    n = min(len(a), len(b))
    dot = sum(a[i] * b[i] for i in range(n))
    na = math.sqrt(sum(x * x for x in a[:n])) or 1.0
    nb = math.sqrt(sum(x * x for x in b[:n])) or 1.0
    return dot / (na * nb)
