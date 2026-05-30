"""Admin / Studio API — auth, registry CRUD, integrations, approvals, governance.

Mutations require a role (RBAC); reads stay open for evaluators and the UI.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException

from app.auth.security import authenticate, create_token, require
from app.connectors import CONNECTOR_TYPES, get_connector
from app.governance import bias_audit, data_governance, explainability
from app.ingestion.pipeline import ingest
from app.observability.logger import log
from app.schemas import RunRequest
from app.store.db import audit, get_session
from app.store.models import AgentDef, ApprovalRequest, IntegrationConfig, MCPServerConfig, User, WorkflowDef
from sqlmodel import select

router = APIRouter()


# --------------------------------------------------------------------- auth
@router.post("/auth/login")
def login(body: dict) -> dict[str, Any]:
    user = authenticate(body.get("email", ""), body.get("password", ""))
    if not user:
        raise HTTPException(401, "invalid credentials")
    return {"token": create_token(user), "user": {"email": user.email, "name": user.name, "role": user.role}}


@router.get("/me")
def me(user: dict = Depends(require("viewer"))) -> dict[str, Any]:
    return user


# ------------------------------------------------------------------ agents
@router.get("/agents")
def list_agents() -> list[dict[str, Any]]:
    with get_session() as s:
        return [a.model_dump() for a in s.exec(select(AgentDef)).all()]


@router.post("/agents")
def create_agent(body: dict, user: dict = Depends(require("hr_manager"))) -> dict[str, Any]:
    with get_session() as s:
        a = AgentDef(**{k: v for k, v in body.items() if k in AgentDef.model_fields})
        s.add(a); s.commit(); s.refresh(a)
    audit("agent_created", actor=user["email"], entity_type="agent", entity_id=a.id)
    return a.model_dump()


@router.put("/agents/{aid}")
def update_agent(aid: str, body: dict, user: dict = Depends(require("hr_manager"))) -> dict[str, Any]:
    with get_session() as s:
        a = s.get(AgentDef, aid)
        if not a:
            raise HTTPException(404, "agent not found")
        for k, v in body.items():
            if k in AgentDef.model_fields and k != "id":
                setattr(a, k, v)
        a.updated_at = datetime.now(timezone.utc)
        a.version += 1
        s.add(a); s.commit(); s.refresh(a)
    audit("agent_updated", actor=user["email"], entity_type="agent", entity_id=aid)
    return a.model_dump()


@router.post("/agents/{aid}/toggle")
def toggle_agent(aid: str, user: dict = Depends(require("hr_manager"))) -> dict[str, Any]:
    with get_session() as s:
        a = s.get(AgentDef, aid)
        if not a:
            raise HTTPException(404, "agent not found")
        a.enabled = not a.enabled
        s.add(a); s.commit(); s.refresh(a)
    audit("agent_toggled", actor=user["email"], entity_type="agent", entity_id=aid,
          details={"enabled": a.enabled})
    return {"id": aid, "enabled": a.enabled}


# --------------------------------------------------------------- workflows
@router.post("/workflows")
def create_workflow(body: dict, user: dict = Depends(require("hr_manager"))) -> dict[str, Any]:
    with get_session() as s:
        wf = WorkflowDef(**{k: v for k, v in body.items() if k in WorkflowDef.model_fields})
        s.add(wf); s.commit(); s.refresh(wf)
    audit("workflow_created", actor=user["email"], entity_type="workflow", entity_id=wf.id)
    return wf.model_dump()


@router.put("/workflows/{wid}")
def save_workflow(wid: str, body: dict, user: dict = Depends(require("hr_manager"))) -> dict[str, Any]:
    from app.store.models import WorkflowVersion

    with get_session() as s:
        wf = s.get(WorkflowDef, wid)
        if not wf:
            raise HTTPException(404, "workflow not found")
        # snapshot previous version for rollback
        s.add(WorkflowVersion(workflow_id=wid, version=wf.version,
                              snapshot={"nodes": wf.nodes, "edges": wf.edges, "name": wf.name}))
        for k in ("name", "description", "nodes", "edges", "status", "trigger_types", "workstream"):
            if k in body:
                setattr(wf, k, body[k])
        wf.version += 1
        wf.updated_at = datetime.now(timezone.utc)
        s.add(wf); s.commit(); s.refresh(wf)
    audit("workflow_saved", actor=user["email"], entity_type="workflow", entity_id=wid,
          details={"version": wf.version})
    return wf.model_dump()


@router.post("/workflows/{wid}/test-run")
def sandbox_run(wid: str, body: dict | None = None, user: dict = Depends(require("recruiter"))) -> dict[str, Any]:
    """Sandbox / dry-run a workflow with sample data before publishing."""
    from app.gateway.gateway import run_workflow

    body = body or {}
    resp = run_workflow(
        RunRequest(workflow_id=wid, inputs=body.get("inputs", {}),
                   resume_text=body.get("resume_text"), target_role=body.get("target_role")),
        trigger="sandbox",
    )
    return {"sandbox": True, "result": resp.model_dump()}


# ------------------------------------------------------------- integrations
@router.get("/connectors/types")
def connector_types() -> list[str]:
    return list(CONNECTOR_TYPES.keys())


@router.get("/integrations")
def list_integrations() -> list[dict[str, Any]]:
    with get_session() as s:
        rows = s.exec(select(IntegrationConfig)).all()
        out = []
        for i in rows:
            live = get_connector(i.connector_type, i.config).is_configured()
            d = i.model_dump()
            d["live"] = live
            out.append(d)
        return out


@router.post("/integrations")
def create_integration(body: dict, user: dict = Depends(require("hr_manager"))) -> dict[str, Any]:
    with get_session() as s:
        integ = IntegrationConfig(**{k: v for k, v in body.items() if k in IntegrationConfig.model_fields})
        integ.status = get_connector(integ.connector_type, integ.config).status()
        s.add(integ); s.commit(); s.refresh(integ)
    audit("integration_created", actor=user["email"], entity_type="integration", entity_id=integ.id)
    return integ.model_dump()


@router.post("/integrations/{iid}/sync")
def sync_integration(iid: str, user: dict = Depends(require("recruiter"))) -> dict[str, Any]:
    with get_session() as s:
        integ = s.get(IntegrationConfig, iid)
        if not integ:
            raise HTTPException(404, "integration not found")
        ctype, cfg, ws = integ.connector_type, integ.config, integ.config.get("workstream", "workforce_intelligence")
    result = ingest(ctype, config=cfg, workstream=ws, trigger="manual-sync")
    with get_session() as s:
        integ = s.get(IntegrationConfig, iid)
        integ.last_sync_at = datetime.now(timezone.utc)
        integ.status = result["status"]
        s.add(integ); s.commit()
    audit("integration_synced", actor=user["email"], entity_type="integration", entity_id=iid, details=result)
    return result


# ------------------------------------------------------------------- mcp
@router.get("/mcp-servers")
def list_mcp() -> list[dict[str, Any]]:
    with get_session() as s:
        return [m.model_dump() for m in s.exec(select(MCPServerConfig)).all()]


@router.post("/mcp-servers")
def add_mcp(body: dict, user: dict = Depends(require("admin"))) -> dict[str, Any]:
    with get_session() as s:
        m = MCPServerConfig(**{k: v for k, v in body.items() if k in MCPServerConfig.model_fields})
        s.add(m); s.commit(); s.refresh(m)
    audit("mcp_added", actor=user["email"], entity_type="mcp", entity_id=m.id)
    return m.model_dump()


# ------------------------------------------------------------- approvals
@router.post("/approvals/{aid}/decide")
def decide_approval(aid: str, body: dict, user: dict = Depends(require("hr_manager"))) -> dict[str, Any]:
    decision = body.get("decision", "approved")
    with get_session() as s:
        req = s.get(ApprovalRequest, aid)
        if not req:
            raise HTTPException(404, "approval not found")
        req.status = "approved" if decision == "approved" else "rejected"
        req.decided_by = user["email"]
        req.decision_note = body.get("note", "")
        req.decided_at = datetime.now(timezone.utc)
        s.add(req); s.commit(); s.refresh(req)
    audit("approval_decided", actor=user["email"], entity_type="approval", entity_id=aid,
          details={"decision": req.status})
    return req.model_dump()


# ------------------------------------------------------------- triggers
@router.post("/triggers/webhook/{source}")
def webhook(source: str, body: dict | None = None) -> dict[str, Any]:
    """External trigger: ingest a posted document or run a workstream."""
    body = body or {}
    if body.get("resume_text") or body.get("text"):
        from app.gateway.gateway import run_workflow

        resp = run_workflow(
            RunRequest(workstream=body.get("workstream", "workforce_intelligence"),
                       resume_text=body.get("resume_text") or body.get("text"),
                       inputs=body.get("inputs", {})),
            trigger=f"webhook:{source}",
        )
        return {"triggered": True, "run_id": resp.run_id, "status": resp.status}
    # else poll the named connector
    return ingest(source, trigger=f"webhook:{source}")


# ------------------------------------------------------------- governance
@router.post("/governance/bias-audit")
def run_bias_audit(body: dict | None = None) -> dict[str, Any]:
    records = (body or {}).get("records") or bias_audit.SAMPLE_AUDIT
    return bias_audit.compute_bias_audit(records)


@router.get("/governance/candidate-notice")
def get_candidate_notice() -> dict[str, Any]:
    return explainability.candidate_notice()


@router.get("/governance/explain/{run_id}")
def explain(run_id: str) -> dict[str, Any]:
    return explainability.reconstruct(run_id)


@router.get("/governance/privacy-policy")
def privacy_policy() -> dict[str, Any]:
    return data_governance.privacy_policy()


@router.get("/governance/consent")
def list_consent() -> dict[str, Any]:
    return data_governance.list_consents()


@router.post("/governance/consent")
def record_consent(body: dict, user: dict = Depends(require("hr_manager"))) -> dict[str, Any]:
    rec = data_governance.record_consent(
        body.get("source", ""), approver=user["email"],
        scope=body.get("scope", "task extraction"), approved=body.get("approved", True))
    audit("consent_recorded", actor=user["email"], entity_type="consent",
          entity_id=body.get("source", ""), details=rec)
    return rec


@router.get("/users")
def list_users(user: dict = Depends(require("admin"))) -> list[dict[str, Any]]:
    with get_session() as s:
        return [{"id": u.id, "email": u.email, "name": u.name, "role": u.role, "enabled": u.enabled}
                for u in s.exec(select(User)).all()]
