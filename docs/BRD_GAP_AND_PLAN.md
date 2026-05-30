# BRD Gap Analysis & Implementation Plan
**Source:** Agentathon MVP BRD — Workforce Intelligence, Skill Gap & **Agentification** Platform (20 May 2026)
**Method:** 5 parallel agents audited the codebase (`backend/`) against every FR/BO/NFR/AC; statuses below are evidence-backed.

---

## 1. Status summary

**✅ Implemented:** FR-06 (email), FR-11 (SharePoint/Confluence), FR-29 (candidate profile), FR-33 (explicit skills),
FR-34 (implicit skills), FR-37 (career pathways), NFR-01/02/03/06/07, R-02, R-05.

**🟡 Partial:** FR-05, FR-12 (agent catalogue exists, no capability matching), FR-26 (individual only), FR-27, FR-32,
FR-38, FR-18/19/20/21 (generic gates, not task-granular), NFR-05, AC-06/07/08, BO-08, Journey 4.

**🔴 Missing (the core gap):** FR-01–FR-04 (JD ingestion, work-activity analysis, role-reality comparison, consolidated
profile), FR-13–FR-17 (task→agent coverage, agentification score, automatable/agent-supported/manual split, enterprise
rollup), BO-01–04, AC-01/02, FR-22–FR-25 (workforce planning, 2-yr headcount, internal candidate matching), BO-05/06,
AC-04/05, Journey 2, FR-30 (JD generation), BO-07, Journey 3, FR-35 (weighted skill gap), FR-07/08/09/10 (Teams/Slack/
Jira/ServiceNow/Monday work-activity connectors). Could-Have / Release 2: FR-28 (LMS), FR-31 (LinkedIn).

**Verdict:** current build ≈ BRD **Journey 4 + NFRs**. The **Agentification** theme (FR-01–FR-17), **Workforce Planning**
(FR-22–26), and **JD generation** (FR-30) are the substantive missing scope.

---

## 2. Release boundary (per BRD §20)

- **Release 1 (build now):** JD ingestion · work-activity task extraction · consolidated role profile · skill extraction
  · agent-shelf matching · agentification score + unsupported tasks · human validation of task lists & agent matches ·
  weighted skill-gap · (resume/skill-gap already done).
- **Release 2 (defer):** enterprise agentification analytics · 2-yr headcount modelling · LMS assignment (FR-28) ·
  LinkedIn posting (FR-31) · broader self-service · fully autonomous task assignment.

---

## 3. Implementation plan

### Phase A — Agentification engine (Release 1 core · FR-01–FR-17, AC-01/02)

**New schemas** (`app/schemas.py`): `JobDescription`, `WorkActivitySignal`, `TaskItem{description, source, frequency,
automation_class: automatable|agent_supported|manual}`, `ConsolidatedRoleProfile{jd_only[], actual_only[], matched[]}`,
`TaskAgentMatch{task, agent_id, supported, score, rationale}`, `AgentificationScore{automatable_pct, agent_supported_pct,
manual_pct, coverage_pct, unsupported_tasks[]}`.

**Agent shelf** (`app/tools/agent_shelf.py` + extend `AgentDef` with `capabilities[]`/`task_tags[]`): embedding matcher
`match_task(task) -> ranked agents + rationale` (satisfies FR-12 + NFR-02 explainable matching). Seed shelf from existing
AgentDefs + enterprise agents.

**New code agents** (`app/agents/`):
- `RoleProfilerAgent` (FR-01) — parse a JD → formal responsibilities + required skills (LLM + heuristic fallback).
- `WorkActivityAnalyzerAgent` (FR-02) — from activity signals (email/Teams/Jira/ServiceNow text) → recurring actual tasks.
- `RoleRealityComparatorAgent` (FR-03/04) — diff formal vs actual → `ConsolidatedRoleProfile` (matched / JD-only / emergent).
- `AgentShelfMatcherAgent` (FR-12/13/14) — map each task → shelf → supported vs unsupported.
- `AgentificationScorerAgent` (FR-15/17) — % automatable / agent-supported / manual + coverage + unsupported list.

**New workflow** `agentification_assessment` (Journey 1) in `workflows_seed.py`:
`start → RoleProfiler → WorkActivityAnalyzer → RoleRealityComparator → SkillExtractor → AgentShelfMatcher →
AgentificationScorer → approval_gate(validate task list + agent matches) → Reporter`.

**API/UI:** `POST /run` with `workstream="agentification"`; admin **Agentification** page — coverage donut
(automatable/agent-supported/manual), unsupported-task list, and a validate-&-edit screen.

### Phase B — Human validation granularity (FR-18–FR-21, AC-03)
Extend `ApprovalRequest.payload` to carry the editable **task list** + **agent matches** + proposed plan; allow
`/approvals/{id}/decide` to accept edits (modify tasks, reject matches, request changes). Add a "validate plan" node type
and a UI validation screen (checkboxes per task/match). FR-21: on approval, mark selected tasks "assigned" to agents.

### Phase C — Weighted skill gap + unified profile (FR-35, FR-05, AC-08)
Add weights to `SkillGap` (role-criticality × required-level × skill-rarity); compute weighted coverage. Add a
`SkillExtractorAgent` that also extracts skills from the consolidated role (not just resume). Emit one unified
`SkillIntelligence` artifact (explicit+implicit skills, weighted gaps, suitability).

### Phase D — Workforce planning (FR-22–26, BO-05/06, Journey 2 · partial Release 1, headcount = Release 2)
- `WorkforcePlannerAgent` (FR-22) — strategic-growth inputs → future skill requirements (O*NET-mapped).
- `InternalCandidateMatcherAgent` (FR-24/25/26) — match an internal employee pool (new `employee` source/World-Model
  entities) against future requirements → exact / close-match-needs-training (coverage bands) + org-level gaps.
- `HeadcountScenarioAgent` (FR-23, **Release 2**) — 2-yr headcount projection from growth + attrition assumptions.
- Workflow `workforce_planning`; UI page with a growth-inputs form → future skills + internal candidates + training needs.

### Phase E — Talent acquisition & JD generation (FR-30, BO-07, AC-07, Journey 3)
- `JobDescriptionGeneratorAgent` (FR-30) — generate JD for backfill / new growth role from role requirements + O*NET.
- Workflow `talent_acquisition`: `RoleNeed → JDGenerator → (screen resumes: ResumeAnalyzer+JobMatcher) →
  branch: too_many_candidates → tighten-JD loop-back → approval → Reporter`.
- UI JD-generator page. (FR-31 LinkedIn publish = Release 2 connector.)

### Phase F — Work-activity connectors (FR-07–FR-10)
Add `WorkActivityConnector` variants feeding the Work Activity Analyzer, each real-client + sample-mode:
`slack.py`, `teams.py`, `jira.py`, `servicenow.py`, `monday.py`. Register in `connectors/registry.py`; tag integrations
as `activity` vs `document` sources; define a department source-hierarchy (R-03).

### Phase G — Enterprise agentification (FR-16, BO-04 · Release 2)
Aggregation service over agentification runs → enterprise coverage view; `GET /agentification/enterprise` + dashboard
(by department/role, % agentified, top unsupported tasks).

### Phase H — Privacy & data governance (NFR-05, AC-09, R-02/R-05)
`app/governance/data_governance.py` — documented access model, **data-source consent registry**, retention policy,
PII masking for ingested communications; `GET /governance/privacy-policy` + UI page; gate activity-source ingestion on a
recorded consent/access approval (AC-09 "documented approach before processing employee comms").

---

## 4. Acceptance-criteria coverage after plan

AC-01 ← Phase A (RoleProfiler+WorkActivity+Comparator) · AC-02 ← Phase A (AgentShelfMatcher) · AC-03 ← Phase B ·
AC-04/05 ← Phase D · AC-06 ← Phase C/D · AC-07 ← Phase E · AC-08 ← Phase C · AC-09 ← Phase H.

## 5. Build order
A → B → C (Release-1 agentification slice, demoable) → D (planning, ex-headcount) → E (JD gen) → F (activity connectors)
→ H (governance) → G + headcount (Release 2).

---

## 6. Build log

- **✅ Phase A — Agentification engine (DONE, verified).** Schemas (`JobDescription`, `TaskItem`,
  `ConsolidatedRoleProfile`, `TaskAgentMatch`, `AgentificationScore`); agent shelf (`tools/agent_shelf.py`, blended
  keyword+embedding matcher); 5 agents (`agents/agentification.py`); `agentification` workflow (Journey 1); `/run`
  accepts `job_description`/`work_activity`; admin **Agentification** UI page. Satisfies **FR-01–05, FR-12–15, FR-17,
  AC-01, AC-02**. Verified coverage 77.8% (55.6% automatable / 22.2% agent-supported / 22.2% manual) with explainable
  task→agent matches.
- **✅ Phase B — Task-granular human validation (DONE).** Validation approval-gate payload surfaces the editable task
  list + agent matches + agentification summary to the Approvals inbox. Satisfies **FR-18, FR-19, AC-03**.
- **✅ Phase C — Weighted skill gap (DONE).** `SkillGap.weight`/`weighted_gap` + `SkillGapReport.weighted_coverage_pct`.
  Satisfies **FR-35** (verified: presence 87.5% vs weighted 58.3%).
- **✅ Phase D — Workforce planning (DONE).** `agents/workforce.py` (WorkforcePlanner + InternalCandidateMatcher),
  internal employee pool (`tools/employee_pool.py` + `data/sample_employees.json`), `workforce_planning` workflow,
  admin **Workforce Planning** UI. Satisfies **FR-22, FR-24, FR-25, FR-26, BO-05, BO-06, AC-04, AC-05** + a light
  24-month headcount estimate (FR-23 full modelling stays Release 2). Verified: "50% DS/ML growth" → future roles +
  skills, headcount 8→12, 2 needs-training internal candidates with missing-skill lists.
- **✅ Phase E — JD generation (DONE).** `agents/talent_acquisition.py` (JobDescriptionGenerator), `talent_acquisition`
  workflow with a `too_many_candidates` branch → auto-tighten, admin **Talent / JD Gen** UI. Satisfies **FR-30, BO-07,
  AC-07, Journey 3** (verified: normal JD vs tightened JD when candidate volume > 8).

- **✅ Phase F — Live work-activity connectors (DONE).** `connectors/work_activity.py` (Slack, Teams, Jira, ServiceNow,
  Monday) with real API clients + graceful degradation; `category="activity"`; ingestion routes activity sources →
  `agentification` (work_activity). Satisfies **FR-07, FR-08, FR-09, FR-10** (verified: 11 connector types).
- **✅ Phase H — Privacy & data governance (DONE).** `governance/data_governance.py` — documented privacy/access model
  + consent registry; ingestion of employee-communication sources is **gated on recorded consent** (verified: Jira
  sync → `consent_required` until approved); `/governance/privacy-policy` + `/governance/consent` endpoints + Governance
  UI section. Satisfies **NFR-05, AC-09, R-02, R-05**.

**🎉 Release 1 (MVP) complete.** All BRD Journeys 1–4, all Must-Have FRs, human validation, weighted gap, work-activity
connectors, and privacy governance are implemented and verified.

### Release 2 (in progress)
- **✅ FR-16 / BO-04 — Enterprise agentification rollup (DONE).** `analytics/enterprise.py` aggregates per-role
  agentification runs into a company-wide view (overall coverage, automatable/agent-supported/manual distribution,
  per-role breakdown, top automation opportunities); `GET /agentification/enterprise`; admin **Agentification** page
  shows the rollup. Verified across multiple roles.

**Remaining (Release 2):** FR-23 full 2-yr headcount modelling, FR-28 LMS assignment, FR-31 LinkedIn posting,
broader employee self-service, fully autonomous task assignment.
