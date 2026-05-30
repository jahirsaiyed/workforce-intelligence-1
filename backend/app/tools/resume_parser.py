"""Resume parsing tool — extract plain text from PDF/DOCX/TXT, plus a heuristic
fallback structured parse used when the model is unavailable."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"\+?\d[\d\s().-]{7,}\d")


def extract_text(path: str | Path) -> str:
    p = Path(path)
    suffix = p.suffix.lower()
    try:
        if suffix == ".pdf":
            from pypdf import PdfReader

            reader = PdfReader(str(p))
            return "\n".join((page.extract_text() or "") for page in reader.pages)
        if suffix in (".docx",):
            import docx  # python-docx

            d = docx.Document(str(p))
            return "\n".join(par.text for par in d.paragraphs)
        return p.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        try:
            return p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            return ""


# A small skill lexicon for the heuristic fallback (live mode uses the LLM).
_SKILL_LEXICON = [
    "python", "java", "javascript", "typescript", "sql", "machine learning", "statistics",
    "data visualization", "cloud computing", "aws", "azure", "docker", "kubernetes",
    "networking", "security", "linux", "communication", "leadership", "project management",
    "recruiting", "interviewing", "excel", "financial modeling", "product strategy",
    "agile", "api design", "programming", "react", "tableau", "powerbi", "git",
]


def heuristic_parse(text: str) -> dict[str, Any]:
    """Deterministic fallback parse — never raises, used when the model fails."""
    low = text.lower()
    skills = sorted({s for s in _SKILL_LEXICON if s in low})
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    name = lines[0][:80] if lines else "Unknown Candidate"
    years = 0.0
    m = re.search(r"(\d{1,2})\+?\s*years", low)
    if m:
        years = float(m.group(1))
    education = [ln for ln in lines if re.search(r"(bachelor|master|phd|b\.s\.|m\.s\.|degree|university)", ln.lower())][:3]
    return {
        "name": name,
        "skills": [s.title() for s in skills],
        "years_experience": years,
        "education": education,
        "has_contact": bool(_EMAIL.search(text) or _PHONE.search(text)),
    }


def redact_pii(text: str) -> str:
    text = _EMAIL.sub("[email-redacted]", text)
    text = _PHONE.sub("[phone-redacted]", text)
    return text
