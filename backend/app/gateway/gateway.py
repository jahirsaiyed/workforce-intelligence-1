"""Gateway — request routing + workstream execution (the orchestration entrypoint).

Resolves which workflow to run (explicit id → DB workstream → built-in default),
creates the run record, drives the engine over a Blackboard, finalizes the
structured result, and returns the Agentathon RunResponse.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

import app.agents  # noqa: F401  (registers agent handlers)
from app.config import settings
from app.observability.logger import new_trace_id, trace
from app.schemas import AgentCollaboration, RunRequest, RunResponse
from app.seeds.workflows_seed import WORKFORCE_INTELLIGENCE, all_workflows
from app.store.db import get_session
from app.store.models import WorkflowDef, WorkstreamRun
from app.workflow.blackboard import Blackboard
from app.workflow.engine import WorkflowEngine
from sqlmodel import select


def _resolve_workflow(workflow_id: Optional[str], workstream: Optional[str]) -> dict[str, Any]:
    with get_session() as s:
        if workflow_id:
            wf = s.get(WorkflowDef, workflow_id)
            if wf:
                return _wf_to_graph(wf)
        if workstream:
            wf = s.exec(
                select(WorkflowDef).where(
                    WorkflowDef.workstream == workstream, WorkflowDef.status == "published"
                )
            ).first()
            if wf:
                return _wf_to_graph(wf)
    # Built-in fallbacks (DB not seeded yet).
    if workstream:
        for g in all_workflows():
            if g["workstream"] == workstream:
                return g
    return WORKFORCE_INTELLIGENCE


def _wf_to_graph(wf: WorkflowDef) -> dict[str, Any]:
    return {"name": wf.name, "workstream": wf.workstream, "nodes": wf.nodes, "edges": wf.edges}


def run_workflow(req: RunRequest, *, trigger: str = "manual", auto_approve: Optional[bool] = None) -> RunResponse:
    # "auto"/"triage"/empty → classify the incoming item and route it.
    requested_ws = req.workstream
    if not req.workflow_id and requested_ws in (None, "", "auto", "triage"):
        requested_ws = "intake_triage"
    graph = _resolve_workflow(req.workflow_id, requested_ws)
    inputs = dict(req.inputs or {})
    if req.email_subject:
        inputs["email_subject"] = req.email_subject
    if req.text:
        inputs["text"] = req.text
    if req.resume_text:
        inputs["resume_text"] = req.resume_text
    if req.target_role:
        inputs["target_role"] = req.target_role
    if req.job_description:
        inputs["job_description"] = req.job_description
    if req.work_activity:
        inputs["work_activity"] = req.work_activity
    if req.growth_inputs:
        inputs["growth_inputs"] = req.growth_inputs
    if req.role_need:
        inputs["role_need"] = req.role_need
    if req.jd_type:
        inputs["jd_type"] = req.jd_type
    if req.candidate_count is not None:
        inputs["candidate_count"] = req.candidate_count
    inputs.setdefault("source", trigger)

    trace_id = new_trace_id("run")
    workstream = graph.get("workstream", req.workstream or "workforce_intelligence")

    with get_session() as s:
        run = WorkstreamRun(trace_id=trace_id, workflow_id=req.workflow_id or workstream,
                            workflow_name=graph.get("name", workstream), workstream=workstream,
                            trigger=trigger, inputs=inputs, status="running")
        s.add(run)
        s.commit()
        s.refresh(run)
        run_id = run.id

    trace(trace_id=trace_id, run_id=run_id, agent_name="Gateway", action="run_start",
          input_summary=f"workstream={workstream} trigger={trigger}",
          output_summary=graph.get("name", workstream))

    bb = Blackboard(run_id=run_id, trace_id=trace_id, inputs=inputs)
    auto = settings.sample_mode if auto_approve is None else auto_approve
    engine = WorkflowEngine(auto_approve=auto)
    outcome = engine.run(graph, bb)

    overall = bb.get("_overall_confidence", 0.0) or 0.0
    limitations = bb.get("_limitations", []) or []
    final = bb.artifact("final_report") or {k: v for k, v in bb.artifacts.items()}
    collab = AgentCollaboration(
        agents_invoked=bb.metrics["agents_invoked"],
        feedback_loops=bb.metrics["feedback_loops"],
        retries=bb.metrics["retries"],
        fallback_used=bb.metrics["fallback_used"],
        approvals=bb.metrics["approvals"],
        unsupported_claims_removed=bb.metrics["unsupported_claims_removed"],
    )
    status = "completed" if outcome["status"] == "completed" else outcome["status"]

    with get_session() as s:
        run = s.get(WorkstreamRun, run_id)
        run.status = status
        run.result = final
        run.blackboard = bb.snapshot()
        run.confidence = overall
        run.tokens_used = bb.metrics["tokens_used"]
        run.tokens_saved = bb.metrics["tokens_saved"]
        run.retries = bb.metrics["retries"]
        run.fallback_used = bb.metrics["fallback_used"]
        run.updated_at = datetime.now(timezone.utc)
        s.add(run)
        s.commit()

    trace(trace_id=trace_id, run_id=run_id, agent_name="Gateway", action="run_complete",
          output_summary=f"status={status} confidence={overall}", confidence=overall, status=status)

    return RunResponse(
        trace_id=trace_id, run_id=run_id, status=status, workstream=workstream,
        result=final, confidence=overall, limitations=limitations,
        agent_collaboration=collab, tokens_used=bb.metrics["tokens_used"],
        tokens_saved=bb.metrics["tokens_saved"],
    )
