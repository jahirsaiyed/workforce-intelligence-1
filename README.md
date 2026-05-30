# Ascend — Autonomous HR Workforce Intelligence Platform

> **G42 Agentathon · Use Case #9 — Workforce Intelligence (HR / People)**
> A configurable, pluggable, externally-triggerable **multi-agent HR platform**. The flagship
> Workforce-Intelligence workstream (resume → O*NET skill map → skill gap → job match → career
> path → retention) runs alongside 15 enterprise HR workstreams on a single **config-driven
> workflow engine**, with hierarchical memory (H-MEM), bounded-context reasoning (Markovian),
> and a shared World Model — all operable from a no-code **Studio UI**.

---

## Why this is a *strong* multi-agent system (not a pipeline)

The generic engine produces genuine collaboration on every run:

- **Dynamic delegation** — Planner decomposes and delegates.
- **Back-and-forth critique** — an **Evaluator** can send work *back* (loop-back edge on `needs_revision`).
- **Retries & fallback** — heuristic resume parser when the model is unavailable; per-node retry budget.
- **Risk/safety branch** — a **Responsible-AI** agent flags protected-attribute usage and strips unsupported claims.
- **Human-in-the-loop** — `approval_gate` nodes route to an Approvals inbox.
- **Shared memory** — Blackboard + H-MEM + World Model, queryable by every agent.
- **Traceable evidence** — every node appends a JSONL trace (`logs/agent_trace.jsonl`) + live SSE stream.

Example trace (real, from sample mode): `Planner → ResumeAnalyzer → Evaluator (needs_revision) → ResumeAnalyzer → Evaluator (approve) → SkillGap → JobMatcher → CareerAdvisor → Retention → RiskSafety → ApprovalGate → Reporter`.

---

## Architecture

```
                         ┌──────────────────────────────┐
 triggers (api/webhook/  │   Gateway  (routing)          │
 schedule/file-drop) ───►│   POST /run · workstream      │
                         └───────────────┬──────────────┘
                                         ▼
                        ┌────────────────────────────────┐
                        │  Generic Workflow Engine         │  ← WorkflowDef graph (Studio-editable)
                        │  agent_step · evaluator(loop) ·  │
                        │  branch · approval_gate ·        │
                        │  escalation · parallel · tool    │
                        └───────┬──────────────┬──────────┘
                  Blackboard ◄──┤  AgentRunner │──► JSONL trace → logs/ + SSE
                                ▼              ▼
                  ┌───────────────┐  ┌──────────────┐  ┌──────────────┐
                  │  World Model  │  │    H-MEM     │  │   Markovian  │
                  │ entities/rel/ │  │ tiered mem + │  │ bounded long │
                  │ provenance    │  │ trust ledger │  │ reasoning    │
                  └───────────────┘  └──────────────┘  └──────────────┘
                                         ▲
                  Connectors (folder·email·SharePoint·Confluence·Drive·sample) + O*NET ontology
```

Backend = **FastAPI** (`:8000`). Admin/Studio = **Next.js + React Flow** (`:8001`). Models via **Compass**
(OpenAI-compatible) with a deterministic **sample mode** so everything runs offline with no key.

---

## Quick start

### Backend (`:8000`)
```bash
cd backend
python -m venv .venv && .venv/Scripts/activate   # (Windows) ;  source .venv/bin/activate (mac/linux)
pip install -r requirements.txt
python run.py                                     # SAMPLE_MODE=true by default
```
```bash
curl http://localhost:8000/health
curl -X POST http://localhost:8000/run -H "Content-Type: application/json" -d @input_examples/example_1.json
```

### Admin / Studio UI (`:8001`)
```bash
cd admin-ui
npm install
npm run dev          # open http://localhost:8001
```

### Docker (both services)
```bash
docker compose up --build
```

### Enable live Compass models
Copy `backend/.env.example` → `backend/.env`, set `OPENAI_API_KEY`, and `SAMPLE_MODE=false`.

---

## API contract

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/run` | **Agentathon contract** — run a workstream, return structured result + `trace_id` |
| `GET` | `/health` | health + mode |
| `POST` | `/auth/login` | JWT (RBAC: admin/hr_manager/recruiter/viewer) |
| `GET` | `/workflows`, `/runs`, `/runs/{id}`, `/traces/{id}` | execution + evidence |
| `GET/PUT/POST` | `/agents`, `/workflows`, `/integrations`, `/mcp-servers` | config-driven registries |
| `POST` | `/integrations/{id}/sync`, `/triggers/webhook/{source}` | ingestion + external triggers |
| `POST` | `/approvals/{id}/decide` | human-in-the-loop |
| `POST/GET` | `/governance/bias-audit`, `/governance/explain/{run}`, `/governance/candidate-notice` | compliance |
| `GET` | `/events` | live SSE agent trace |

---

## Workstreams (all executable on the generic engine)

Workforce Intelligence (flagship) · Candidate Screening · Interview Coordination · Employee Onboarding ·
HR Help Desk · Leave & Attendance · Payroll Validation · Benefits Enrollment · Performance Review ·
Learning & Development · Workforce Planning · Compliance & Audit · Engagement Survey · Offboarding ·
HR Analytics & Reporting · Internal Talent Marketplace. Clone & edit any of them in the **Studio**.

---

## Responsible & fair people-analytics

- Protected attributes are **never** used in decisions; the Risk/Safety agent flags & strips them.
- **Bias / adverse-impact audit** (NYC LL144 four-fifths rule) as a separate measurement.
- **Decision explainability** reconstructs how a candidate was evaluated (EU AI Act high-risk logging).
- Every output carries **confidence + limitations + evidence**; irreversible actions are human-approval-gated.

---

## Project structure

```
backend/   FastAPI app, engines (world_model/hmem/markovian), agents, workflow engine,
           connectors, governance, auth, seeds, O*NET data, run.py, Dockerfile, metadata.json
admin-ui/  Next.js + React Flow Studio (dashboard, workstreams, run trace, builder, governance)
docker-compose.yml
```

See `backend/metadata.json` for the agent/tool/model manifest, and the plan in
`docs`/the approved plan file for the full design rationale and judging-criteria mapping.
