"""Entrypoint — starts the Ascend HR Platform API on port 8000 (Agentathon contract)."""
from __future__ import annotations

import uvicorn

from app.config import settings

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=settings.app_port, reload=False)
