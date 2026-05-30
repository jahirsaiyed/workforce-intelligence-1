# Plan: Ascend — Autonomous HR Workforce-Intelligence Platform

## Context

Greenfield build (directory currently holds only spec/concept docs). We are building a **configurable, autonomous, pluggable, externally-triggerable multi-agent HR platform** for the G42 Agentathon **Workforce Intelligence** problem (use_case_id 9), expanded to a full enterprise HR automation platform.

The platform is **config-driven and no-code-operable**: an HR admin defines/modifies/disables **workflows (work streams), agents, skills, memory policies, permissions, integrations, and MCP servers** from a **Studio UI** — and a central **orchestration engine** executes those workflow definitions with delegation, critique/retry, branching, approvals, escalations, and audit trails. The **Workforce Intelligence** use case (resume → O*NET skill map → skill gap → career path → job match → retention) is the flagship seeded workstream; ~12 enterprise HR workstreams ship live on the same generic engine.

It satisfies three layered requirement sets from the attached docs:
1. **G42 Agentathon contract**: `POST /run` on `:8000`, UI on `:8001`, Compass (OpenAI-compatible) models, `/logs/*.jsonl` agent traces, `metadata.json`, `.env.example`, Docker, ≤15-min runs, CPU-only, sample mode, no committed secrets.
2. **Genuine multi-agent collaboration** (`agent_collab_guidelines.txt`): dynamic delegation, back-and-forth critique, retries, shared memory, branching on confidence/risk, fallback, traceable evidence.
3. **Architecture concepts** (`important_concepts.txt`) + **Meterless engines** (H-MEM memory, Markovian bounded-context reasoning, World Model shared state).

### Confirmed decisions
- **Scope**: All ~12 HR workstreams live on a generic engine + WI flagship; full vertical slice, demoable.
- **Orchestration**: Custom Python config-driven workflow engine (no LangGraph/CrewAI).
- **Workflow builder**: Visual drag-and-drop graph (React Flow) + side-panel node config forms, read/write; workflows stored as graph JSON and executed generically.
- **Tenancy/Auth**: Single-org with RBAC (Admin / HR Manager / Recruiter / Viewer), JWT, enforced by permission_system.
- **Admin UI**: Next.js + React + Tailwind on `:8001`.
- **Connectors**: Real API clients (Graph/Atlassian/Drive/IMAP/Folder) + enterprise adapters (ATS, Calendar, Payroll, ITSM, Provisioning); all degrade to **sample mode** when unconfigured; Sample connector guarantees offline demo.
- **Models**: Compass via injected OpenAI-compatible generator; `SAMPLE_MODE=true` default (deterministic stubs, runs with no key).

---

## Core Architectural Shift: Config-Driven Platform

Nothing about agents/workflows is hardcoded. Everything is a **DB-backed definition** edited from the Studio and executed by a generic engine.

### Registries (admin-editable, persisted)
- **AgentDef**: `{id, name, role, system_prompt, model, tools[], skills[], memory_policy, guardrails, enabled}`
- **SkillDef**: reusable capability/prompt-fragment + optional code hook; enable/disable; versioned
- **ToolDef**: registered tool (function/connector-action/MCP-tool) with schema
- **MemoryPolicy**: tier usage, retrieval top-N/threshold, what gets mined, retention
- **WorkflowDef**: graph `{nodes[], edges[], version, status}` (see node types) — the work stream
- **IntegrationConfig**: connector type + credentials ref + status + schedule
- **MCPServerConfig**: registered MCP servers; their tools surface as ToolDefs
- **Role/Permission/User**: RBAC matrix

### Generic Workflow Engine (`app/workflow/engine.py`)
Executes any WorkflowDef graph over a shared **Blackboard**, backed by H-MEM + World Model. Node types (`app/workflow/nodes.py`):
`start` · `end` · **`agent_step`** (run an AgentDef via the generic AgentRunner) · **`tool_step`/`connector_action`** (invoke tool/connector, incl. MCP) · **`branch`** (condition on blackboard/confidence/risk) · **`approval_gate`** (creates a human task in the Approvals inbox, blocks until approve/reject) · **`escalation`** (route to a role/queue) · **`subworkflow`** · **`parallel`** (fan-out to multiple agents) · **`evaluator`** (critic that can set the next node *back* to a prior node → retry/refine loop).

The engine itself provides the "strong collaboration pattern" generically: delegation (planner/parallel), back-and-forth (evaluator loop-back), validation (evaluator/risk nodes), retries (node retry policy + loop-back), shared memory (blackboard + H-MEM + World Model), branching (branch nodes on confidence/risk), fallback (node fallback edges), human-in-the-loop (approval_gate/escalation), traceable evidence (JSONL trace per node).

### AgentRunner (`app/workflow/runner.py`)
One generic runner instantiates any AgentDef: builds prompt (`prompts.py`) with H-MEM reinjection + World Model context, calls the injected Compass generator, parses structured output, mines memories, writes World Model entities, emits trace. Long-reasoning agents route through the **Markovian** engine.

### Meterless engines (headless, injected generator)
- **World Model** (`engines/world_model/`): canonical entities (candidates, employees, skills, occupations/O*NET nodes, roles, tickets, requisitions), contexts (sources/runs), relationships (`has_skill`, `fits_role`, `gap_to`, `reports_to`); content-hash IDs; idempotent/resumable ingest; provenance; context-builder feeds agents.
- **H-MEM** (`engines/hmem/`): tiered memory, runtime-event mining, hybrid retrieval+reinjection w/ trace metadata, append-only **trust ledger** (JSONL), auto conflict-resolution. Core services first; dreaming/sleep optional.
- **Markovian** (`engines/markovian/`): bounded-context chunked reasoning for long tasks (career paths, cohort/workforce analytics, exec summaries); marker protocol + compression cascade; logs efficiency % to `/logs`.

### important_concepts.txt → module map
agent_loop→workflow/engine.py · subagent_delegation→agent_step/parallel + AgentRunner · tool_system→tools/registry.py + platform/registries/tools.py · skill_system/skill_creation_loop/skill_evolution→skills/ + platform/registries/skills.py · session_store/memory_system/context_compression→memory/ + engines/hmem · prompt_builder→workflow/prompts.py · permission_system/configuration_system→auth/ + governance/ + config.py · gateway_architecture→gateway/ · platform_adapters→connectors/ · scheduled_tasks→triggers/scheduler.py · mcp→mcp/client_manager.py · browser_automation/voice_vision→documented non-goals · cli_and_web_interface→run.py + admin-ui · background_review→review/ · trajectory_and_rl→observability traces (RL future) · hook_system→hooks/ · evaluation_system→evaluation/ · optimization_and_deploy→Docker + Markovian.

---

## Repository Layout (key paths)

```
backend/
  run.py  requirements.txt  Dockerfile  metadata.json  .env.example
  data/   logs/  input_examples/  output_examples/
  app/
    main.py                       # FastAPI: POST /run, /health, full REST, SSE /events, auth
    config.py  schemas.py         # Pydantic + ORM models (see Data Model)
    gateway/gateway.py
    auth/{jwt.py, rbac.py, users.py}
    platform/registries/{agents.py, skills.py, tools.py, memory.py,
                         workflows.py, integrations.py, mcp.py, permissions.py}
    workflow/{engine.py, nodes.py, runner.py, conditions.py, prompts.py, blackboard.py, state.py}
    engines/world_model/{store.py, ingest.py, context_builder.py, schema.py}
    engines/hmem/{store.py, mining.py, retrieval.py, trust_ledger.py, conflict.py}
    engines/markovian/{orchestrator.py, carryover.py, config.py, report.py}
    memory/{session_store.py, compression.py}
    tools/{registry.py, compass_client.py, embeddings.py, onet.py, resume_parser.py, builtin_tools.py}
    skills/{registry.py, base.py}
    connectors/{base.py, registry.py, folder.py, email_imap.py, sharepoint.py, confluence.py,
                gdrive.py, ats.py, calendar.py, payroll.py, itsm.py, provisioning.py, sample.py}
    ingestion/pipeline.py
    triggers/{scheduler.py, webhooks.py}
    approvals/{inbox.py, escalations.py}
    audit/audit_log.py
    governance/{responsible_ai.py, pii.py, fairness.py}
    hooks/hook_system.py
    review/background_review.py
    evaluation/harness.py
    observability/logger.py        # JSONL trace + trace_id
    store/db.py                    # SQLite (SQLModel) + filesystem + in-memory vector index
    seeds/{agents_seed.py, skills_seed.py, workflows_seed.py, roles_seed.py, onet_seed.py}
admin-ui/                          # Next.js + React + Tailwind (:8001)
  app/
    (ops)/dashboard/page.tsx        workstreams/page.tsx   runs/[id]/page.tsx (live trace)
    approvals/page.tsx              audit/page.tsx          analytics/page.tsx
    studio/workflows/page.tsx       studio/workflows/[id]/builder/page.tsx  # React Flow
    studio/agents/page.tsx          studio/skills/page.tsx  studio/memory/page.tsx
    studio/integrations/page.tsx    studio/mcp/page.tsx     studio/permissions/page.tsx
    candidates/[id]/page.tsx        login/page.tsx
  components/{ReactFlowBuilder, NodeConfigPanel, TraceViewer, KpiCards, ...}
  lib/{api.ts, sse.ts, auth.ts}
docker-compose.yml  README.md  scripts/download_onet.py
```

### Backend API surface (RBAC-guarded)
`POST /run` (Agentathon contract: payload → run a workflow → structured result + trace_id) · `GET /health` · auth: `POST /auth/login` · registries CRUD: `/agents`, `/skills`, `/tools`, `/memory-policies`, `/workflows`, `/integrations`, `/mcp-servers`, `/roles`, `/users` · execution: `GET /runs[/{id}]`, `POST /workflows/{id}/run`, `GET /tasks` · approvals: `GET /approvals`, `POST /approvals/{id}/decide` · `GET /candidates[/{id}]`, `GET /world-model/entities`, `GET /memory` · `GET /traces/{trace_id}`, `GET /events` (SSE) · `POST /triggers/webhook/{source}`, `POST /integrations/{id}/sync` · `GET /audit`, `GET /metrics`.

---

## Data Model (SQLModel + JSON columns)
RBAC: `User, Role, Permission`. Registries: `AgentDef, SkillDef, ToolDef, MemoryPolicy, WorkflowDef, IntegrationConfig, MCPServerConfig`. Execution: `WorkstreamRun` (workflow instance), `TaskRun` (node execution), `ApprovalRequest`, `Escalation`, `AuditEvent`, `TraceEvent`. Domain artifacts stored as structured JSON attached to runs + mirrored into World Model entities: `CandidateProfile, SkillGapReport, JobMatch, CareerPlan, RetentionInsight`, plus generic `EmployeeRecord, Ticket, LeaveRequest, OnboardingPlan, ReviewCycle`.

---

## Seeded Content (so all 12 workstreams are live on day one)
- **Agents** (AgentDefs): WI flagship — Planner, ResumeAnalyzer, SkillGap, CareerAdvisor, JobMatcher, Retention, Evaluator, RiskSafety, Reporter. Enterprise — Recruiting/Sourcing, Screening, Scheduling, Onboarding, HelpDesk, Payroll, Benefits, Compliance, L&D, WorkforceAnalytics, Sentiment, ManagerAssistant, plus a meta **Orchestration** agent.
- **Workflow templates** (WorkflowDefs, editable in Studio): Workforce Intelligence (flagship), Candidate Screening, Interview Coordination, Employee Onboarding, HR Help Desk (ticket triage/route/SLA), Leave & Attendance, Payroll Validation, Benefits Enrollment, Performance Review, Learning & Development, Workforce Planning/Attrition, Compliance & Audit, Engagement Survey, Offboarding, HR Analytics & Reporting. Each is a real executable graph with agent/tool/approval/escalation nodes; "human-led" actions are `approval_gate` nodes.
- **Connectors**: folder, email, sharepoint, confluence, gdrive (real clients) + ats, calendar, payroll, itsm, provisioning (adapter shape, sample mode) + sample.
- **O*NET** subset for WI; sample resumes, roles, employees, tickets, leave requests for offline demos.

---

## Competitor Parity — Added Features

Benchmarked against talent-intelligence leaders (Eightfold, Gloat, Beamery), enterprise HR agent suites (Workday Illuminate, SAP Joule, Moveworks, Leena AI, ServiceNow HRSD), and agent-orchestration platforms (Copilot Studio, Agentforce, n8n). The following capabilities were missing from the first draft and are now in scope.

### A. Talent Intelligence (Eightfold / Gloat parity)
- **Skills inference engine** — infer skills *not* listed on a resume from role/experience context; assign 1–5 proficiency scores; build a proprietary **skills graph** in the World Model (beyond raw O*NET mapping).
- **Internal Talent Marketplace** — match employees to internal **gigs, stretch assignments, mentorships, and open roles**; mobility recommendations (Gloat-style). New workstream + agent.
- **Succession planning** — 9-box grid, successor readiness scoring, bench strength, key-role risk.
- **Talent CRM / pools** — candidate pipelines, passive-candidate pools, pool segmentation, nurture sequences.

### B. Conversational & Knowledge (Moveworks / Leena parity)
- **Multi-channel conversational HR assistant** — employee/candidate self-service chat over **web widget + Slack + MS Teams + inbound email + WhatsApp** adapters; backed by the HR Help Desk + L&D + Benefits workstreams. New `channels/` module.
- **Policy knowledge base + RAG** — ingest policy docs (SharePoint/Confluence/Drive/folder) into a retrievable KB; ground help-desk answers with citations; "answer from policy, escalate if uncertain."

### C. Platform / Studio parity (Copilot Studio / Agentforce / n8n)
- **Template gallery / marketplace** — browse, clone, and publish agent & workflow templates (the 15 seeded workstreams ship here).
- **Prompt & version management** — versioned prompts/agents/workflows with **rollback**; **A/B prompt testing**; offline **evaluation datasets** + regression scoring (extends evaluation harness).
- **Guardrails layer** — explicit input/output filters: tool allow/deny lists, topic/jailbreak limits, output schema validation, PII/secret blocking; hard boundaries independent of agent reasoning.
- **Cost & token tracking + spend caps** — per-run/per-agent token+cost accounting, budget caps that abort or downgrade; surfaced in dashboards.
- **OpenTelemetry export** — traces/metrics exportable via OTel (alongside JSONL `/logs`).
- **Sandbox test-run / simulation** — dry-run a workflow with sample data before publishing; step-through inspector.
- **Outbound webhooks / event bus** — emit events to external systems; subscribable triggers (`schedule | webhook | inbound-email | file-drop | event | manual`).
- **Unified HRIS/ATS connector** — abstraction (Merge/Finch-style) over Workday/BambooHR/Greenhouse/Lever, surfaced through the same connector interface (sample-mode adapters now).
- **A2A protocol** — agent-to-agent interop endpoint (complements MCP) so external agents can call our workstreams and vice-versa.

### D. Compliance & AI Governance (NYC LL144 / EU AI Act)
- **Bias / adverse-impact audit** — selection-rate analysis by demographic group, **four-fifths rule** check, annual audit report artifact (LL144).
- **Candidate notice & transparency** — auto-generate the required pre-use notice (what the AEDT evaluates, data collected/retained, alternative-process request).
- **Decision explainability / reconstruction** — per-candidate "how was this evaluated" report from World Model provenance + trace (LL144/EU AI Act high-risk logging).
- **AI governance pack** — model cards per agent, AI **risk register**, documented **human oversight** points (approval gates), data **retention/consent + DSAR** handling.

### E. Operations (standard enterprise HCM)
- **Notifications/alerts** (email/Slack/Teams), **SLA management** (help-desk/ticket timers + breach escalation), **reporting & exports** (CSV/PDF, scheduled reports), **analytics dashboards** (DEI, recruiting funnel, attrition-prediction model), **agent-performance + feedback dashboard** (thumbs/outcome → H-MEM feedback loop), **multi-language comms** (LLM-driven).

### New/updated repo paths
`app/talent/{skills_inference.py, marketplace.py, succession.py, talent_crm.py}` · `app/channels/{web.py, slack.py, teams.py, email_inbound.py, whatsapp.py, dispatcher.py}` · `app/knowledge/{kb.py, rag.py}` · `app/platform/registries/prompts.py` (versioning/AB) · `app/governance/{guardrails.py, bias_audit.py, candidate_notice.py, explainability.py, model_cards.py, risk_register.py, data_governance.py}` · `app/observability/{cost.py, otel.py}` · `app/workflow/{sandbox.py, versioning.py}` · `app/events/{event_bus.py, outbound_webhooks.py}` · `app/connectors/{unified_hris.py}` · `app/a2a/server.py` · `app/notifications/service.py` · `app/reporting/exports.py`. UI: `studio/templates`, `studio/prompts`, `studio/guardrails`, `studio/governance` (bias audit / model cards / risk register), `ops/costs`, `ops/sla`, `ops/reports`, `assistant` (chat console), plus channel webhook routes.

## Build Order (phases)
- **P0 — Scaffold**: structure, `config.py`+SAMPLE_MODE, `store/db.py` (SQLModel+SQLite), `schemas.py`, `tools/compass_client.py` (generator+stub), `observability/logger.py` (JSONL+trace_id), seed runner.
- **P1 — Engines**: World Model, H-MEM core (store/retrieval/trust_ledger/conflict), Markovian core.
- **P2 — Tools/data**: O*NET loader + bundled sample (`scripts/download_onet.py`, `tools/onet.py`), embeddings (Compass + local fallback), resume parser, builtin tools, tool registry.
- **P3 — Platform registries + workflow engine**: registries CRUD, generic `engine.py`/`nodes.py`/`runner.py`/`conditions.py`/`prompts.py`, blackboard. AgentRunner wired to H-MEM/World Model/Markovian. Evaluator loop-back, branch, approval_gate, escalation, parallel, fallback, retries.
- **P4 — Auth/RBAC + governance**: JWT, roles/permissions, responsible-AI/fairness/PII, audit log, approvals inbox + escalations, background_review, hook_system.
- **P5 — API**: `POST /run`, all REST registries/execution endpoints, SSE `/events`, gateway, validation.
- **P6 — Integrations + triggers**: SourceConnector ABC + all connectors + enterprise adapters; MCP client manager; ingestion pipeline; APScheduler polling + webhook triggers.
- **P7 — Talent intelligence**: skills inference + proficiency, skills graph in World Model, internal talent marketplace, succession/9-box/readiness, talent CRM/pools.
- **P8 — Channels + knowledge**: policy KB + RAG; multi-channel assistant dispatcher + web/Slack/Teams/email/WhatsApp adapters (sample-mode); notifications service.
- **P9 — Governance + guardrails + observability parity**: guardrails layer, bias/adverse-impact audit, candidate notice, decision explainability, model cards + risk register + data governance; cost/token tracking + spend caps, OpenTelemetry export; outbound webhooks/event bus; A2A endpoint; unified HRIS/ATS adapter; prompt versioning + A/B; workflow versioning/rollback + sandbox test-run.
- **P10 — Seeds**: all AgentDefs, SkillDefs, roles, prompt versions, and ~18 workflow templates (12 enterprise + WI + marketplace + succession + onboarding + analytics) → every workstream executable, published to the template gallery.
- **P11 — Evaluation**: harness + regression eval datasets scoring parse accuracy / skill-gap quality / job-match relevance / pathway coherence vs ground truth; A/B prompt comparison.
- **P12 — Admin/Studio UI (Next.js)**: login/RBAC; **Ops** (dashboard, workstreams, run detail + **live SSE trace viewer**, approvals inbox, audit, analytics incl. DEI/funnel/attrition, costs, SLA, reports); **Studio** (React Flow workflow builder + node config; agent/skill/memory editors; prompt+version manager w/ A/B; guardrails editor; integrations + MCP + unified-HRIS managers; permissions/users; **template gallery**; sandbox test-run); **Governance** (bias audit, candidate notice, model cards, risk register); **Assistant** chat console; candidate/skill-gap/retention/marketplace/succession pages.
- **P13 — Package**: Dockerfiles, `docker-compose.yml`, `metadata.json`, `.env.example`, 3 input/output examples, seeded `logs/agent_trace.jsonl`, README (mermaid architecture + parity matrix + run steps).

---

## Responsible / Fair People-Analytics (evaluation focus)
RiskSafety + fairness module block decisions driven by protected attributes and flag unsupported inferences; every output carries confidence + limitations + evidence; "human-led" actions (final hiring, terminations, payroll approval, disciplinary, comp) are enforced `approval_gate` nodes routed to the Approvals inbox; PII redaction in logs; RBAC gates all config/exec; audit trail on every action.

## Reused / standard components
One injected **generator** (compass_client) shared by all engines/agents/skills; one **SourceConnector** ABC for all connectors; one **WorkflowDef graph** schema executed by one engine; one JSONL **trace schema** (matches `strong-submission-examples.md`) everywhere.

---

## Verification (end-to-end)
1. **Offline run**: `cd backend && pip install -r requirements.txt && SAMPLE_MODE=true python run.py` → `GET /health` → `POST /run -d @input_examples/example_1.json` (runs the WI workflow) → structured result (profile, skill-gap, job matches, career plan, retention) with `trace_id`, confidence, limitations.
2. **Collaboration evidence**: `logs/agent_trace.jsonl` shows non-linear flow — Evaluator `needs_revision` → loop-back retry, a RiskSafety flag, an approval_gate pause, Reporter final approval.
3. **Config-driven proof**: via API/Studio, disable an agent and re-run → workflow adapts; edit a workflow graph and run a different workstream (e.g., HR Help Desk ticket) end-to-end.
4. **Engines**: H-MEM trust-ledger JSONL present; `GET /world-model/entities` returns canonical entities; Markovian efficiency report in `/logs`.
5. **Triggers/connectors**: drop a resume in the watched folder → scheduler auto-creates a run; `POST /triggers/webhook/sample` works; an unconfigured connector reports "not configured" and falls back to sample.
6. **RBAC**: Viewer token blocked from registry mutations; Admin allowed.
7. **Studio UI**: `cd admin-ui && npm install && npm run dev` (:8001) → login; build/edit a workflow in React Flow and run it; open a run → live SSE trace; approvals inbox approve/reject resumes a blocked run; analytics dashboards render.
8. **Eval harness**: `python -m app.evaluation.harness` prints parse-accuracy / gap-quality / match-relevance / pathway-coherence on the sample set.
9. **Parity features**: assistant chat answers a leave-policy question from the KB with a citation and escalates when uncertain; guardrails block a PII-leaking/out-of-scope output; bias-audit report generates four-fifths selection-rate analysis on the sample cohort; candidate-notice + decision-reconstruction reports render; cost/token totals + spend cap surface on the run; talent-marketplace returns internal gig/mentorship matches; prompt A/B + sandbox test-run work in Studio.
10. **Docker**: `docker-compose up --build` brings up both services; repeat steps 1 & 7 against containers.

## Explicit non-goals (documented)
Browser automation, voice/vision, RL training, multi-tenancy, and full H-MEM dreaming/sleep are noted as future work. "All 12 workstreams live" means each executes end-to-end on the generic engine with real agents; external enterprise systems (ATS/payroll/calendar/ITSM/IAM) run in sample mode until operator credentials are supplied; irreversible HR actions are always human-approval-gated.