"""Compass client — the single injected, provider-agnostic generator.

Every engine, agent, and skill calls models *only* through this module (the
Meterless "one rule that makes them portable"). In SAMPLE_MODE it returns
deterministic stubs so the whole platform runs offline with no API key and
without consuming shared quota.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from app.config import settings
from app.observability.logger import log

try:  # openai is optional at import time (sample mode needs no key)
    from openai import OpenAI

    _client: Optional[OpenAI] = (
        OpenAI(api_key=settings.openai_api_key, base_url=settings.openai_base_url)
        if settings.has_compass
        else None
    )
except Exception as exc:  # pragma: no cover
    log.warning("OpenAI SDK unavailable (%s); forcing sample mode", exc)
    _client = None


@dataclass
class GenResult:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    model: str = ""
    sample: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


def _resolve_model(model: str) -> str:
    if model in ("fast", ""):
        return settings.model_fast
    if model == "reasoning":
        return settings.model_reasoning
    return model


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def generate(
    prompt: str,
    *,
    system: str = "",
    model: str = "fast",
    json_mode: bool = False,
    temperature: float = 0.2,
    max_tokens: int = 1500,
    on_stream: Optional[Callable[[str], None]] = None,
    sample_fn: Optional[Callable[[str, str], str]] = None,
) -> GenResult:
    """Generate text. `sample_fn(prompt, system) -> str` supplies a deterministic
    offline answer; without one we return a generic stub."""
    if not settings.has_compass:
        text = sample_fn(prompt, system) if sample_fn else _generic_stub(prompt, json_mode)
        if on_stream:
            on_stream(text)
        return GenResult(
            text=text,
            prompt_tokens=_estimate_tokens(system + prompt),
            completion_tokens=_estimate_tokens(text),
            model="sample",
            sample=True,
        )

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    kwargs: dict[str, Any] = {
        "model": _resolve_model(model),
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    try:
        resp = _client.chat.completions.create(**kwargs)  # type: ignore[union-attr]
        text = resp.choices[0].message.content or ""
        if on_stream:
            on_stream(text)
        usage = getattr(resp, "usage", None)
        return GenResult(
            text=text,
            prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            completion_tokens=getattr(usage, "completion_tokens", 0) or 0,
            model=kwargs["model"],
        )
    except Exception as exc:  # graceful degradation under quota / transport errors
        log.warning("Compass call failed (%s); falling back to sample output", exc)
        text = sample_fn(prompt, system) if sample_fn else _generic_stub(prompt, json_mode)
        return GenResult(
            text=text,
            prompt_tokens=_estimate_tokens(system + prompt),
            completion_tokens=_estimate_tokens(text),
            model="sample-fallback",
            sample=True,
            metadata={"error": str(exc)},
        )


def generate_json(
    prompt: str,
    *,
    system: str = "",
    model: str = "fast",
    sample_fn: Optional[Callable[[str, str], dict]] = None,
    **kwargs: Any,
) -> tuple[dict[str, Any], GenResult]:
    """Generate and robustly parse a JSON object."""
    _sample_str: Optional[Callable[[str, str], str]] = None
    if sample_fn is not None:
        _sample_str = lambda p, s: json.dumps(sample_fn(p, s))  # noqa: E731
    res = generate(prompt, system=system, model=model, json_mode=True, sample_fn=_sample_str, **kwargs)
    return _parse_json(res.text), res


def _parse_json(text: str) -> dict[str, Any]:
    """Tolerant JSON extraction (strip code fences, find first object)."""
    if not text:
        return {}
    text = text.strip()
    text = re.sub(r"^```(?:json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                return {}
    return {}


def _generic_stub(prompt: str, json_mode: bool) -> str:
    h = hashlib.sha256(prompt.encode()).hexdigest()[:8]
    if json_mode:
        return json.dumps({"summary": f"[sample-mode stub {h}]", "confidence": 0.7})
    return f"[sample-mode response {h}] " + prompt[:160]
