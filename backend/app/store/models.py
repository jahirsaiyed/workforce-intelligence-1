"""Persistent data model (SQLModel + SQLite).

Covers RBAC, the config-driven registries (agents/skills/tools/memory/workflows/
integrations/mcp/prompts), and execution records (runs/tasks/approvals/audit).
Domain artifacts (candidate profiles, skill-gap reports, etc.) are stored as JSON
attached to a WorkstreamRun and mirrored into the World Model store.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import Column
from sqlalchemy.types import JSON
from sqlmodel import Field, SQLModel


def _uid(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _now() -> datetime:
    return datetime.now(timezone.utc)


# --------------------------------------------------------------------------- #
# RBAC
# --------------------------------------------------------------------------- #
class User(SQLModel, table=True):
    id: str = Field(default_factory=lambda: _uid("usr"), primary_key=True)
    email: str = Field(index=True, unique=True)
    name: str = ""
    password_hash: str = ""
    role: str = "viewer"  # admin | hr_manager | recruiter | viewer
    enabled: bool = True
    created_at: datetime = Field(default_factory=_now)


# --------------------------------------------------------------------------- #
# Registries (config-driven platform)
# --------------------------------------------------------------------------- #
class AgentDef(SQLModel, table=True):
    id: str = Field(default_factory=lambda: _uid("agt"), primary_key=True)
    name: str = Field(index=True)
    role: str = ""
    description: str = ""
    system_prompt: str = ""
    model: str = "fast"  # fast | reasoning
    tools: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    skills: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    memory_policy_id: Optional[str] = None
    guardrails: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    output_schema: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    can_block: bool = False  # evaluator/critic authority
    enabled: bool = True
    version: int = 1
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)


class SkillDef(SQLModel, table=True):
    id: str = Field(default_factory=lambda: _uid("skl"), primary_key=True)
    name: str = Field(index=True)
    description: str = ""
    prompt_fragment: str = ""
    code_hook: str = ""  # optional dotted path to a python callable
    enabled: bool = True
    version: int = 1
    created_at: datetime = Field(default_factory=_now)


class ToolDef(SQLModel, table=True):
    id: str = Field(default_factory=lambda: _uid("tool"), primary_key=True)
    name: str = Field(index=True, unique=True)
    kind: str = "function"  # function | connector_action | mcp_tool
    description: str = ""
    input_schema: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    handler: str = ""  # dotted path or connector:action / mcp_server:tool
    enabled: bool = True


class MemoryPolicy(SQLModel, table=True):
    id: str = Field(default_factory=lambda: _uid("mem"), primary_key=True)
    name: str = Field(index=True)
    retrieval_top_n: int = 5
    retrieval_threshold: float = 0.35
    mine_events: list[str] = Field(
        default_factory=lambda: ["tool_result", "handoff", "node_complete", "verdict", "outcome"],
        sa_column=Column(JSON),
    )
    use_long_term: bool = True
    enabled: bool = True


class WorkflowDef(SQLModel, table=True):
    id: str = Field(default_factory=lambda: _uid("wf"), primary_key=True)
    name: str = Field(index=True)
    workstream: str = ""  # category, e.g. "workforce_intelligence", "help_desk"
    description: str = ""
    nodes: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))
    edges: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))
    trigger_types: list[str] = Field(default_factory=lambda: ["manual"], sa_column=Column(JSON))
    status: str = "published"  # draft | published | disabled
    is_template: bool = True
    version: int = 1
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)


class WorkflowVersion(SQLModel, table=True):
    """Immutable snapshots for versioning / rollback."""
    id: str = Field(default_factory=lambda: _uid("wfv"), primary_key=True)
    workflow_id: str = Field(index=True)
    version: int = 1
    snapshot: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=_now)


class PromptVersion(SQLModel, table=True):
    """Versioned prompts for an agent (supports A/B testing)."""
    id: str = Field(default_factory=lambda: _uid("pv"), primary_key=True)
    agent_id: str = Field(index=True)
    label: str = "v1"
    system_prompt: str = ""
    variant: str = "A"  # A | B
    active: bool = True
    created_at: datetime = Field(default_factory=_now)


class IntegrationConfig(SQLModel, table=True):
    id: str = Field(default_factory=lambda: _uid("int"), primary_key=True)
    name: str = Field(index=True)
    connector_type: str = ""  # folder | email_imap | sharepoint | confluence | gdrive | unified_hris | sample
    config: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    schedule_seconds: int = 0  # 0 = no auto-poll
    status: str = "unconfigured"  # unconfigured | connected | error
    enabled: bool = True
    last_sync_at: Optional[datetime] = None


class MCPServerConfig(SQLModel, table=True):
    id: str = Field(default_factory=lambda: _uid("mcp"), primary_key=True)
    name: str = Field(index=True)
    url: str = ""
    transport: str = "http"  # http | stdio
    enabled: bool = True
    tools: list[str] = Field(default_factory=list, sa_column=Column(JSON))


# --------------------------------------------------------------------------- #
# Execution records
# --------------------------------------------------------------------------- #
class WorkstreamRun(SQLModel, table=True):
    id: str = Field(default_factory=lambda: _uid("run"), primary_key=True)
    trace_id: str = Field(index=True)
    workflow_id: str = Field(index=True)
    workflow_name: str = ""
    workstream: str = ""
    status: str = "running"  # running | awaiting_approval | completed | failed | aborted
    trigger: str = "manual"
    inputs: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    blackboard: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    result: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    confidence: float = 0.0
    tokens_used: int = 0
    tokens_saved: int = 0
    cost: float = 0.0
    retries: int = 0
    fallback_used: bool = False
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)


class TaskRun(SQLModel, table=True):
    id: str = Field(default_factory=lambda: _uid("task"), primary_key=True)
    run_id: str = Field(index=True)
    node_id: str = ""
    node_type: str = ""
    agent_name: str = ""
    status: str = "pending"  # pending | running | success | needs_revision | failed | skipped
    input_summary: str = ""
    output_summary: str = ""
    output: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    confidence: float = 1.0
    retry_count: int = 0
    created_at: datetime = Field(default_factory=_now)


class ApprovalRequest(SQLModel, table=True):
    id: str = Field(default_factory=lambda: _uid("apr"), primary_key=True)
    run_id: str = Field(index=True)
    node_id: str = ""
    title: str = ""
    summary: str = ""
    payload: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    required_role: str = "hr_manager"
    status: str = "pending"  # pending | approved | rejected
    decided_by: Optional[str] = None
    decision_note: str = ""
    created_at: datetime = Field(default_factory=_now)
    decided_at: Optional[datetime] = None


class AuditEvent(SQLModel, table=True):
    id: str = Field(default_factory=lambda: _uid("aud"), primary_key=True)
    actor: str = "system"
    action: str = ""
    entity_type: str = ""
    entity_id: str = ""
    details: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=_now)
