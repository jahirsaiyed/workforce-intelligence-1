"""FastAPI app — Agentathon POST /run, health, read APIs, and live SSE event stream.

Auth/RBAC, full registry CRUD, connectors, approvals-decide, and governance
endpoints are layered on in later modules; this exposes the core contract and
the read surface the admin UI needs.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse

from app import __version__
from app.config import settings
from app.engines.hmem.store import hmem
from app.engines.markovian.orchestrator import cumulative_stats
from app.engines.world_model.store import world_model
from app.gateway.gateway import run_workflow
from app.observability.logger import event_bus, log, read_trace
from app.schemas import RunRequest, RunResponse
from app.store.db import get_session, init_db
from app.store.models import ApprovalRequest, AuditEvent, WorkflowDef, WorkstreamRun
from sqlmodel import select


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    from app.seeds.seeder import seed_all
    from app.triggers.scheduler import start_scheduler, stop_scheduler

    seed_all()
    if not settings.sample_mode or settings.folder_watch_path:
        start_scheduler(interval_seconds=120)
    log.info("Ascend HR Platform v%s started (sample_mode=%s)", __version__, settings.sample_mode)
    try:
        yield
    finally:
        stop_scheduler()


app = FastAPI(title="Ascend HR Platform", version=__version__, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)

from app.api.admin import router as admin_router  # noqa: E402

app.include_router(admin_router)


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "version": __version__, "sample_mode": settings.sample_mode,
            "has_compass": settings.has_compass}


@app.post("/run", response_model=RunResponse)
def run(req: RunRequest) -> RunResponse:
    """Agentathon execution contract — run a workstream and return structured output."""
    return run_workflow(req, trigger="api")


@app.post("/triage")
def triage(body: dict) -> dict[str, Any]:
    """Classify an incoming email/document without executing — returns the routing decision."""
    from app.tools.triage import classify

    return classify(body.get("email_subject") or body.get("subject", ""),
                    body.get("text") or body.get("body", ""))


@app.get("/workflows")
def list_workflows() -> list[dict[str, Any]]:
    with get_session() as s:
        rows = s.exec(select(WorkflowDef)).all()
        return [{"id": w.id, "name": w.name, "workstream": w.workstream,
                 "description": w.description, "status": w.status,
                 "nodes": len(w.nodes), "edges": len(w.edges)} for w in rows]


@app.get("/workflows/{wid}")
def get_workflow(wid: str) -> dict[str, Any]:
    with get_session() as s:
        w = s.get(WorkflowDef, wid)
        if not w:
            raise HTTPException(404, "workflow not found")
        return w.model_dump()


@app.post("/workflows/{wid}/run", response_model=RunResponse)
def run_specific(wid: str, body: dict | None = None) -> RunResponse:
    req = RunRequest(workflow_id=wid, inputs=(body or {}).get("inputs", {}),
                     resume_text=(body or {}).get("resume_text"),
                     target_role=(body or {}).get("target_role"))
    return run_workflow(req, trigger="manual")


@app.get("/runs")
def list_runs(limit: int = 50) -> list[dict[str, Any]]:
    with get_session() as s:
        rows = s.exec(select(WorkstreamRun).order_by(WorkstreamRun.created_at.desc()).limit(limit)).all()
        return [{"id": r.id, "trace_id": r.trace_id, "workstream": r.workstream,
                 "workflow_name": r.workflow_name, "status": r.status, "confidence": r.confidence,
                 "tokens_used": r.tokens_used, "created_at": r.created_at.isoformat()} for r in rows]


@app.get("/runs/{run_id}")
def get_run(run_id: str) -> dict[str, Any]:
    with get_session() as s:
        r = s.get(WorkstreamRun, run_id)
        if not r:
            raise HTTPException(404, "run not found")
        data = r.model_dump()
        data["trace"] = read_trace(r.trace_id)
        return data


@app.get("/traces/{trace_id}")
def get_trace(trace_id: str) -> list[dict[str, Any]]:
    return read_trace(trace_id)


@app.get("/approvals")
def list_approvals(status: str = "pending") -> list[dict[str, Any]]:
    with get_session() as s:
        rows = s.exec(select(ApprovalRequest).where(ApprovalRequest.status == status)).all()
        return [r.model_dump() for r in rows]


@app.get("/world-model/entities")
def world_entities(etype: str | None = None) -> dict[str, Any]:
    return {"stats": world_model.stats(), "entities": world_model.list_entities(etype)}


@app.get("/memory")
def memory() -> dict[str, Any]:
    return {"stats": hmem.stats(), "memories": hmem.all(limit=100)}


@app.get("/metrics")
def metrics() -> dict[str, Any]:
    with get_session() as s:
        runs = s.exec(select(WorkstreamRun)).all()
        completed = [r for r in runs if r.status == "completed"]
    return {
        "runs_total": len(runs),
        "runs_completed": len(completed),
        "avg_confidence": round(sum(r.confidence for r in completed) / len(completed), 2) if completed else 0,
        "world_model": world_model.stats(),
        "memory": hmem.stats(),
        "markovian": cumulative_stats(),
    }


@app.get("/audit")
def audit_log(limit: int = 100) -> list[dict[str, Any]]:
    with get_session() as s:
        rows = s.exec(select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(limit)).all()
        return [r.model_dump() for r in rows]


@app.get("/agentification/enterprise")
def enterprise_agentification() -> dict[str, Any]:
    """Company-wide agentification rollup (FR-16, BO-04)."""
    from app.analytics.enterprise import compute_enterprise_agentification

    return compute_enterprise_agentification()


@app.get("/events")
async def events():
    """Server-sent events — live agent traces for the admin UI trace viewer."""
    queue = event_bus.subscribe()

    async def gen():
        try:
            while True:
                try:
                    ev = await asyncio.wait_for(queue.get(), timeout=15.0)
                    import json

                    yield {"event": ev.get("type", "trace"), "data": json.dumps(ev["data"])}
                except asyncio.TimeoutError:
                    yield {"event": "ping", "data": "{}"}
        finally:
            event_bus.unsubscribe(queue)

    return EventSourceResponse(gen())
