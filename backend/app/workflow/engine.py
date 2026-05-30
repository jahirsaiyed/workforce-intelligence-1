"""Generic workflow engine — executes any WorkflowDef graph over a Blackboard.

This is the config-driven orchestrator. The graph (nodes + edges) provides the
"strong collaboration pattern" generically: delegation (agent_step/parallel),
back-and-forth (evaluator → loop-back edge on `needs_revision`), branching
(branch nodes), human-in-the-loop (approval_gate), escalation, retries
(per-node visit budget), and a JSONL trace per node.
"""
from __future__ import annotations

from typing import Any, Callable, Optional

from app.agents.base import AgentContext, run_agent
from app.observability.logger import trace
from app.schemas import AgentResult
from app.store.db import audit, get_session
from app.store.models import ApprovalRequest, TaskRun, WorkstreamRun
from app.workflow.blackboard import Blackboard

_MAX_STEPS = 60
_MAX_NODE_VISITS = 4

# Branch predicates (extend as needed). Each: (blackboard) -> bool.
PREDICATES: dict[str, Callable[[Blackboard], bool]] = {
    "retention_high": lambda bb: (bb.artifact("retention_insight", {}) or {}).get("risk_level") == "high",
    "low_confidence": lambda bb: bb.get("_overall_confidence", 1.0) < 0.6,
    # BRD Journey 3: tighten the JD if too many candidates would match.
    "too_many_candidates": lambda bb: int(bb.inputs.get("candidate_count", 0) or 0) > 8,
    # Intake triage: route low-confidence classifications to human review first.
    "triage_low_confidence": lambda bb: bool((bb.artifact("triage", {}) or {}).get("escalated")),
}


class WorkflowEngine:
    def __init__(self, *, auto_approve: bool = True) -> None:
        self.auto_approve = auto_approve

    def run(
        self,
        workflow: dict[str, Any],
        blackboard: Blackboard,
        *,
        on_pause: Optional[Callable[[ApprovalRequest], None]] = None,
    ) -> dict[str, Any]:
        nodes = {n["id"]: n for n in workflow.get("nodes", [])}
        edges = workflow.get("edges", [])
        trace_id, run_id = blackboard.trace_id, blackboard.run_id

        current = self._start_node(nodes, edges)
        visits: dict[str, int] = {}
        steps = 0
        status = "completed"

        while current and steps < _MAX_STEPS:
            steps += 1
            node = nodes.get(current)
            if node is None:
                break
            visits[current] = visits.get(current, 0) + 1
            if visits[current] > _MAX_NODE_VISITS:
                trace(trace_id=trace_id, run_id=run_id, node_id=current, agent_name="engine",
                      action="loop_guard", status="skipped",
                      output_summary=f"Node {current} exceeded visit budget.")
                current = self._next(edges, current, "success")
                continue

            ntype = node.get("type", "agent_step")
            result_status = "success"

            if ntype in ("start", "end"):
                if ntype == "end":
                    break
            elif ntype in ("agent_step", "evaluator"):
                result = self._run_agent_node(node, blackboard, trace_id, run_id, visits[current] - 1)
                result_status = result.status
                self._record_task(run_id, node, result)
            elif ntype == "parallel":
                result_status = self._run_parallel(node, blackboard, trace_id, run_id)
            elif ntype == "branch":
                nxt = self._run_branch(node, blackboard, edges, trace_id, run_id)
                current = nxt
                continue
            elif ntype == "approval_gate":
                paused = self._run_approval(node, blackboard, run_id, trace_id, on_pause)
                if paused:
                    return {"status": "awaiting_approval", "blackboard": blackboard.snapshot()}
            elif ntype == "escalation":
                blackboard.flag(node.get("agent", "escalation"), "high",
                                node.get("config", {}).get("reason", "Escalated for human review."))
                trace(trace_id=trace_id, run_id=run_id, node_id=current, agent_name="EscalationAgent",
                      action="escalate", status="success",
                      output_summary=node.get("config", {}).get("reason", "escalated"))
            elif ntype in ("tool_step", "connector_action"):
                self._run_tool(node, blackboard, trace_id, run_id)
            elif ntype == "subworkflow":
                self._run_subworkflow(node, blackboard, trace_id, run_id)
            else:
                trace(trace_id=trace_id, run_id=run_id, node_id=current, agent_name="engine",
                      action="unknown_node", status="skipped", output_summary=f"type={ntype}")

            current = self._next(edges, current, result_status)

        if steps >= _MAX_STEPS:
            status = "failed"
        return {"status": status, "blackboard": blackboard.snapshot()}

    # ------------------------------------------------------------- helpers
    def _start_node(self, nodes: dict, edges: list) -> Optional[str]:
        for nid, n in nodes.items():
            if n.get("type") == "start":
                return self._next(edges, nid, "success") or nid
        return next(iter(nodes), None)

    def _run_agent_node(self, node, blackboard, trace_id, run_id, retry_count) -> AgentResult:
        agent = node.get("agent", "generic")
        cfg = dict(node.get("config", {}))
        cfg.setdefault("agent_name", agent)
        ctx = AgentContext(run_id=run_id, trace_id=trace_id, node_id=node["id"],
                           agent_name=agent, config=cfg, retry_count=retry_count)
        if retry_count > 0:
            blackboard.metrics["retries"] += 1
        return run_agent(agent, blackboard, ctx)

    def _run_parallel(self, node, blackboard, trace_id, run_id) -> str:
        agents = node.get("config", {}).get("agents", [])
        statuses = []
        for agent in agents:
            cfg = {"agent_name": agent}
            ctx = AgentContext(run_id=run_id, trace_id=trace_id, node_id=node["id"],
                               agent_name=agent, config=cfg)
            res = run_agent(agent, blackboard, ctx)
            statuses.append(res.status)
            self._record_task(run_id, {**node, "agent": agent}, res)
        return "needs_revision" if "needs_revision" in statuses else "success"

    def _run_branch(self, node, blackboard, edges, trace_id, run_id) -> Optional[str]:
        for case in node.get("config", {}).get("cases", []):
            pred = PREDICATES.get(case.get("when", ""))
            if pred and pred(blackboard):
                trace(trace_id=trace_id, run_id=run_id, node_id=node["id"], agent_name="engine",
                      action="branch", status="success", output_summary=f"-> {case.get('to')}")
                return case.get("to")
        # default edge
        return self._next(edges, node["id"], "success")

    def _run_approval(self, node, blackboard, run_id, trace_id, on_pause) -> bool:
        cfg = node.get("config", {})
        payload: dict[str, Any] = {"artifacts": list(blackboard.artifacts.keys())}
        # Task-granular validation (FR-18/19, AC-03): surface the editable task list
        # and the proposed agent matches so a human can validate/adjust them.
        if cfg.get("validation"):
            consolidated = blackboard.artifact("consolidated_role") or {}
            matches = blackboard.artifact("task_agent_matches") or {}
            score = blackboard.artifact("agentification_score") or {}
            payload["validation"] = {
                "tasks": consolidated.get("tasks", []),
                "agent_matches": matches.get("matches", []),
                "agentification": {k: score.get(k) for k in
                                   ("coverage_pct", "automatable_pct", "agent_supported_pct",
                                    "manual_pct", "unsupported_tasks")},
                "editable": True,
            }
        with get_session() as s:
            req = ApprovalRequest(
                run_id=run_id, node_id=node["id"],
                title=cfg.get("title", "Human approval required"),
                summary=cfg.get("summary", "Approve to continue this workstream."),
                payload=payload,
                required_role=cfg.get("required_role", "hr_manager"),
            )
            if self.auto_approve:
                req.status = "approved"
                req.decided_by = "auto-policy"
                req.decision_note = "Auto-approved (sample/demo policy); recorded for audit."
            s.add(req)
            s.commit()
            s.refresh(req)
        blackboard.metrics["approvals"] += 1
        audit("approval_created", entity_type="approval", entity_id=req.id,
              details={"auto": self.auto_approve, "node": node["id"]})
        trace(trace_id=trace_id, run_id=run_id, node_id=node["id"], agent_name="ApprovalGate",
              action="approval", status="success" if self.auto_approve else "paused",
              output_summary=req.decision_note or "awaiting human decision")
        if not self.auto_approve:
            if on_pause:
                on_pause(req)
            return True
        return False

    def _run_tool(self, node, blackboard, trace_id, run_id) -> None:
        cfg = node.get("config", {})
        trace(trace_id=trace_id, run_id=run_id, node_id=node["id"],
              agent_name=node.get("agent", "ToolAgent"), action="tool_step", status="success",
              output_summary=f"tool={cfg.get('handler', 'noop')}")

    def _run_subworkflow(self, node, blackboard, trace_id, run_id) -> None:
        """Dispatch into another workstream's graph on the same blackboard.

        The target is taken from config.workstream or a blackboard key
        (default 'route_workstream', set by the TriageRouterAgent)."""
        from app.gateway.gateway import _resolve_workflow  # lazy import avoids cycle

        cfg = node.get("config", {})
        ws = cfg.get("workstream") or blackboard.get(cfg.get("workstream_from", "route_workstream"))
        if not ws or ws == "intake_triage":  # guard against self-recursion / no route
            trace(trace_id=trace_id, run_id=run_id, node_id=node["id"], agent_name="engine",
                  action="subworkflow", status="skipped", output_summary=f"no dispatch target ({ws})")
            return
        graph = _resolve_workflow(None, ws)
        trace(trace_id=trace_id, run_id=run_id, node_id=node["id"], agent_name="engine",
              action="subworkflow", status="success", target_agent=ws,
              output_summary=f"dispatching → {graph.get('name', ws)}")
        # Run nested on the SAME blackboard so artifacts/metrics accumulate.
        self.run(graph, blackboard)

    def _record_task(self, run_id: str, node: dict, result: AgentResult) -> None:
        with get_session() as s:
            s.add(TaskRun(
                run_id=run_id, node_id=node.get("id", ""), node_type=node.get("type", ""),
                agent_name=result.agent, status=result.status,
                output_summary=result.summary, output=result.output,
                confidence=result.confidence,
            ))
            s.commit()

    def _next(self, edges: list, current: str, status: str) -> Optional[str]:
        outgoing = [e for e in edges if e.get("from") == current]
        if not outgoing:
            return None
        # 1) exact status-condition match (e.g., 'needs_revision' loop-back)
        for e in outgoing:
            if e.get("condition") == status:
                return e.get("to")
        # 2) default/always edge
        for e in outgoing:
            if e.get("condition") in (None, "", "always", "default", "success"):
                return e.get("to")
        # 3) first edge
        return outgoing[0].get("to")
