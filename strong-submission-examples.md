# Strong Submission Examples

Use this resource as the **quality bar** for your G42 Agentathon submission. A strong submission is not just a polished UI or a clever prompt. It is a working, reproducible, multi-agent system that demonstrates **real collaboration**, uses **Compass**, exposes the required execution interface, and is easy for judges to run and understand.

The examples below are **anonymised composite examples** based on the expected submission standard. They are designed to show what “strong” looks like for:

- Architecture diagrams
- Multi-agent log traces
- README documentation
- Demo video structure
- Agent collaboration evidence
- Reproducible execution

---

## 1. What Strong Looks Like at a Glance

A strong submission should make it obvious that your system is:

| Area | Strong Submission Evidence |
|---|---|
| **Problem relevance** | The README and demo clearly explain the selected use case, user need, and real-world value. |
| **Agent design** | Agents have distinct roles, decision authority, and interdependence. |
| **Collaboration** | Logs show delegation, critique, retries, feedback loops, and shared context. |
| **Technical implementation** | `run.py` starts a server on port `8000`; `POST /run` works; Docker build succeeds. |
| **Compass integration** | Uses `OPENAI_API_KEY` and `OPENAI_BASE_URL=https://compass.core42.ai/v1`. |
| **Reproducibility** | Includes `metadata.json`, `.env.example`, `input_examples/`, `output_examples/`, and `/logs/`. |
| **Robustness** | Handles API failures, empty data, quota limits, malformed input, and timeout risks. |
| **Demo quality** | Shows a real run, agent collaboration moment, final output, and impact in 2–3 minutes. |

---

## 2. Strong Architecture Diagram Example

### Example Use Case

**Use Case ID:** `16`  
**Problem Statement:** Autonomous Research Assistant  
**Goal:** Given a research question, autonomously plan sub-questions, retrieve relevant papers, summarise evidence, critique gaps, and produce a cited research brief.

### Why This Architecture Is Strong

This is strong because it is **not** a simple chain:

```text
Planner → Retriever → Summarizer → Writer
```

Instead, the agents interact through a shared state, critique each other, retry when evidence is weak, and escalate to fallback search when retrieval confidence is low.

### Strong Architecture Diagram

```mermaid
flowchart TD
    User[User / Evaluator POST /run] --> API[FastAPI Server<br/>run.py on port 8000]

    API --> Orchestrator[Agent Orchestrator<br/>LangGraph / Custom State Machine]

    Orchestrator --> Memory[(Shared Working Memory<br/>question, sub-queries, evidence, scores, decisions)]
    Orchestrator --> Logs[(logs/agent_trace.jsonl<br/>stdout + file logs)]

    Orchestrator --> Planner[Planner Agent<br/>Decomposes research question]
    Planner --> Memory
    Planner --> Retriever[Paper Retriever Agent<br/>Semantic Scholar API + fallback samples]

    Retriever --> Tool1[Semantic Scholar API]
    Retriever --> Tool2[Local Sample Corpus<br/>SAMPLE_MODE=true]
    Retriever --> Memory

    Retriever --> Evaluator[Evidence Evaluator Agent<br/>Checks relevance, coverage, citation quality]
    Evaluator --> Memory

    Evaluator -- "coverage too low" --> Planner
    Planner -- "generate revised query" --> Retriever

    Evaluator -- "paper abstract unclear" --> Summarizer[Summarizer Agent<br/>Compass GPT-4.1]
    Summarizer --> Memory

    Summarizer --> Insight[Insight Agent<br/>Finds themes, contradictions, open questions]
    Insight --> Evaluator

    Evaluator -- "insight unsupported" --> Retriever
    Evaluator -- "approved" --> Writer[Report Writer Agent<br/>Structured cited brief]

    Writer --> FinalReview[Final Reviewer Agent<br/>Checks completeness, caveats, output schema]
    FinalReview -- "needs revision" --> Writer
    FinalReview -- "pass" --> API

    API --> Output[JSON Response<br/>answer, citations, confidence, trace_id]
```

### What Judges Can See Immediately

A judge can look at this diagram and understand:

- **Where agent decisions happen**
- **Which agents use tools**
- **How agents share state**
- **Where retries and feedback loops occur**
- **How failures are handled**
- **Where logs are generated**
- **How the final response is produced**

---

## 3. Strong Multi-Agent Collaboration Pattern

A strong system usually includes at least three of the following patterns:

| Pattern | Example |
|---|---|
| **Dynamic delegation** | Planner asks Retriever for more papers only if coverage is weak. |
| **Critique loop** | Evaluator rejects a summary because it lacks evidence. |
| **Retry logic** | Retriever retries with a broader query after no results. |
| **Shared memory** | All agents read/write to a common run state. |
| **Escalation** | Agent switches from live API to fallback sample mode if public API fails. |
| **Role authority** | Evaluator can block Report Writer until quality threshold is met. |
| **Non-linear workflow** | Agents branch based on confidence, missing data, or risk. |

---

## 4. Strong Agent Trace Example

Your logs are one of the most important pieces of evidence. They prove that your system is genuinely multi-agent.

A strong trace should be saved to:

```text
logs/agent_trace.jsonl
```

It should also be printed to stdout during execution.

### Required Trace Fields

Use the shared trace pattern from the Agent Trace Template:

```json
{
  "timestamp": "2026-05-24T10:15:31.420Z",
  "trace_id": "run_abc123",
  "agent_name": "PlannerAgent",
  "action": "decompose_question",
  "input_summary": "User asked for evidence on heat stress impact on Gulf construction productivity.",
  "output_summary": "Generated 4 sub-questions covering health risk, productivity, interventions, and regional evidence.",
  "target_agent": "PaperRetrieverAgent",
  "confidence": 0.87,
  "retry_count": 0,
  "status": "success"
}
```

---

## 5. Strong JSONL Log Trace Example

Below is a strong example showing `planner ↔ retriever ↔ evaluator ↔ summarizer ↔ writer` interaction.

Notice the following:

- Agents interact more than once.
- The Evaluator rejects insufficient evidence.
- Planner revises the query.
- Retriever uses fallback logic.
- Writer is blocked until quality improves.
- Final Reviewer checks the final output before response.

```jsonl
{"timestamp":"2026-05-24T10:15:31.420Z","trace_id":"run_research_001","agent_name":"PlannerAgent","action":"receive_task","input_summary":"Research question: What is the evidence that heat stress reduces construction productivity in Gulf climates?","output_summary":"Task accepted. Need evidence on heat exposure, productivity effects, regional climate relevance, and mitigation strategies.","target_agent":"PlannerAgent","confidence":0.92,"retry_count":0,"status":"success"}
{"timestamp":"2026-05-24T10:15:32.108Z","trace_id":"run_research_001","agent_name":"PlannerAgent","action":"decompose_question","input_summary":"User research question and requested output format: cited research brief.","output_summary":"Created 4 sub-queries: occupational heat stress productivity, Gulf construction heat exposure, worker safety interventions, climate adaptation construction sites.","target_agent":"PaperRetrieverAgent","confidence":0.88,"retry_count":0,"status":"success"}
{"timestamp":"2026-05-24T10:15:33.640Z","trace_id":"run_research_001","agent_name":"PaperRetrieverAgent","action":"retrieve_papers","input_summary":"4 sub-queries from PlannerAgent.","output_summary":"Retrieved 7 candidate papers from Semantic Scholar. 3 appear highly relevant; 4 are weak matches.","target_agent":"EvidenceEvaluatorAgent","confidence":0.74,"retry_count":0,"status":"success"}
{"timestamp":"2026-05-24T10:15:34.991Z","trace_id":"run_research_001","agent_name":"EvidenceEvaluatorAgent","action":"evaluate_relevance","input_summary":"7 candidate papers with titles, abstracts, years, and citation metadata.","output_summary":"Coverage insufficient for Gulf-specific evidence. Productivity evidence is strong, regional relevance weak. Requested revised search focused on GCC/UAE/Qatar/Saudi heat stress.","target_agent":"PlannerAgent","confidence":0.61,"retry_count":0,"status":"needs_revision"}
{"timestamp":"2026-05-24T10:15:35.662Z","trace_id":"run_research_001","agent_name":"PlannerAgent","action":"revise_search_strategy","input_summary":"Evaluator reported weak regional coverage.","output_summary":"Generated revised queries with region-specific terms: Gulf construction heat stress, UAE outdoor worker heat productivity, Qatar construction heat illness, GCC heat mitigation labour productivity.","target_agent":"PaperRetrieverAgent","confidence":0.86,"retry_count":1,"status":"success"}
{"timestamp":"2026-05-24T10:15:37.204Z","trace_id":"run_research_001","agent_name":"PaperRetrieverAgent","action":"retrieve_papers","input_summary":"Region-specific revised search queries.","output_summary":"Semantic Scholar API timeout after 8 seconds. Switching to cached sample corpus and retrying one lightweight query.","target_agent":"PaperRetrieverAgent","confidence":0.53,"retry_count":1,"status":"retrying"}
{"timestamp":"2026-05-24T10:15:39.777Z","trace_id":"run_research_001","agent_name":"PaperRetrieverAgent","action":"fallback_retrieval","input_summary":"Cached sample corpus plus lightweight public API retry.","output_summary":"Recovered 5 additional region-relevant sources. Total candidate evidence set now 12 documents.","target_agent":"EvidenceEvaluatorAgent","confidence":0.79,"retry_count":1,"status":"success"}
{"timestamp":"2026-05-24T10:15:41.119Z","trace_id":"run_research_001","agent_name":"EvidenceEvaluatorAgent","action":"evaluate_relevance","input_summary":"12 candidate documents after revised retrieval.","output_summary":"Approved 8 sources. Coverage now sufficient across productivity, worker health risk, heat index exposure, and mitigation interventions.","target_agent":"SummarizerAgent","confidence":0.84,"retry_count":0,"status":"success"}
{"timestamp":"2026-05-24T10:15:45.882Z","trace_id":"run_research_001","agent_name":"SummarizerAgent","action":"summarize_evidence","input_summary":"8 approved sources with abstracts and metadata.","output_summary":"Generated source-level summaries with key findings, limitations, and relevance labels. Flagged 2 sources as indirect evidence.","target_agent":"InsightAgent","confidence":0.81,"retry_count":0,"status":"success"}
{"timestamp":"2026-05-24T10:15:49.023Z","trace_id":"run_research_001","agent_name":"InsightAgent","action":"extract_insights","input_summary":"Summaries of 8 approved sources.","output_summary":"Identified 4 themes: productivity decline under high WBGT, schedule-shifting interventions, hydration/rest protocols, and regional policy relevance. One claim lacks direct citation.","target_agent":"EvidenceEvaluatorAgent","confidence":0.78,"retry_count":0,"status":"needs_validation"}
{"timestamp":"2026-05-24T10:15:50.448Z","trace_id":"run_research_001","agent_name":"EvidenceEvaluatorAgent","action":"validate_claims","input_summary":"4 extracted themes and supporting citation map.","output_summary":"Rejected claim: 'cooling vests are cost-effective in Gulf construction' due to insufficient evidence. Approved other 3 themes.","target_agent":"InsightAgent","confidence":0.89,"retry_count":0,"status":"partial_success"}
{"timestamp":"2026-05-24T10:15:51.902Z","trace_id":"run_research_001","agent_name":"InsightAgent","action":"revise_insights","input_summary":"Evaluator rejected unsupported cooling vest cost-effectiveness claim.","output_summary":"Removed unsupported cost-effectiveness claim. Reframed as 'potential intervention requiring local validation'.","target_agent":"ReportWriterAgent","confidence":0.91,"retry_count":1,"status":"success"}
{"timestamp":"2026-05-24T10:15:56.670Z","trace_id":"run_research_001","agent_name":"ReportWriterAgent","action":"draft_report","input_summary":"Validated themes, citation map, source summaries, user requested cited research brief.","output_summary":"Drafted structured brief with executive summary, evidence table, confidence ratings, recommendations, and limitations.","target_agent":"FinalReviewerAgent","confidence":0.86,"retry_count":0,"status":"success"}
{"timestamp":"2026-05-24T10:15:58.914Z","trace_id":"run_research_001","agent_name":"FinalReviewerAgent","action":"review_output","input_summary":"Draft research brief and citation map.","output_summary":"Found missing caveat on observational evidence and one citation formatting issue. Requested minor revision.","target_agent":"ReportWriterAgent","confidence":0.83,"retry_count":0,"status":"needs_revision"}
{"timestamp":"2026-05-24T10:16:01.140Z","trace_id":"run_research_001","agent_name":"ReportWriterAgent","action":"revise_report","input_summary":"Reviewer requested caveat and citation formatting correction.","output_summary":"Added limitations section and corrected citation format. Final brief ready.","target_agent":"FinalReviewerAgent","confidence":0.94,"retry_count":1,"status":"success"}
{"timestamp":"2026-05-24T10:16:02.511Z","trace_id":"run_research_001","agent_name":"FinalReviewerAgent","action":"approve_final","input_summary":"Revised research brief.","output_summary":"Final output approved. Response includes answer, citations, confidence score, limitations, and trace_id.","target_agent":"APIResponse","confidence":0.93,"retry_count":0,"status":"success"}
```

### Why This Trace Is Strong

This trace demonstrates:

- **Back-and-forth communication**
- **A failed retrieval event and fallback**
- **Evaluator authority**
- **Planner revision**
- **Unsupported claim removal**
- **Final quality review**
- **Traceability through `trace_id`**
- **Confidence and retry tracking**

This is the kind of evidence judges are looking for.

---

## 6. Strong `metadata.json` Example

A strong `metadata.json` is simple, valid, and aligned with the actual system.

```json
{
  "use_case_id": "16",
  "agents": [
    {
      "name": "PlannerAgent",
      "role": "Decomposes the research question, creates sub-queries, and revises strategy based on evaluator feedback."
    },
    {
      "name": "PaperRetrieverAgent",
      "role": "Retrieves papers from Semantic Scholar or local fallback corpus and returns structured source metadata."
    },
    {
      "name": "EvidenceEvaluatorAgent",
      "role": "Scores source relevance, coverage, and evidence sufficiency. Can request retries or block unsupported claims."
    },
    {
      "name": "SummarizerAgent",
      "role": "Summarises approved sources using Compass GPT-4.1 and extracts key findings and limitations."
    },
    {
      "name": "InsightAgent",
      "role": "Synthesises evidence into themes, contradictions, and open questions."
    },
    {
      "name": "ReportWriterAgent",
      "role": "Produces the final cited research brief in the required output schema."
    },
    {
      "name": "FinalReviewerAgent",
      "role": "Reviews the final answer for completeness, caveats, citation quality, and formatting."
    }
  ],
  "tools_used": [
    "fastapi",
    "langgraph",
    "openai-sdk",
    "compass-api",
    "semantic-scholar-api",
    "local-sample-mode"
  ],
  "data_sources": [
    "https://www.semanticscholar.org/",
    "/data/sample_papers.json"
  ],
  "output_type": "text"
}
```

---

## 7. Strong README Example

Your README should allow a judge to understand and run your project quickly.

A strong README is not long for the sake of being long. It is complete, specific, and practical.

---

# README Example: GulfHeat Research Agent

> **Use Case ID:** 16 — Autonomous Research Assistant  
> **Submission Type:** Multi-agent research assistant  
> **Compass Models Used:** GPT-4.1, GPT-5.1, text-embedding-3-large  
> **Execution:** FastAPI server on port `8000` with `POST /run`

---

## 1. Problem

Outdoor construction work in Gulf climates is increasingly affected by heat stress. Project leaders need rapid, evidence-backed summaries of how heat exposure affects productivity, what interventions are supported by research, and where evidence is uncertain.

Manual literature review is slow. This project builds a multi-agent research assistant that can:

- Break a research question into sub-questions
- Retrieve relevant literature
- Evaluate evidence quality
- Summarise findings
- Critique unsupported claims
- Generate a cited research brief

---

## 2. Selected Agentathon Use Case

| Field | Value |
|---|---|
| Use Case ID | `16` |
| Problem Statement | Autonomous Research Assistant |
| Domain | Research / Knowledge |
| Difficulty | High |
| Primary Users | Research analysts, strategy teams, operations leaders |
| Output Type | Structured text research brief |

---

## 3. Agent Architecture

The system uses seven specialised agents coordinated by a state-machine orchestrator.

```mermaid
flowchart TD
    A[POST /run] --> B[PlannerAgent]
    B --> C[PaperRetrieverAgent]
    C --> D[EvidenceEvaluatorAgent]
    D -- insufficient evidence --> B
    D -- approved sources --> E[SummarizerAgent]
    E --> F[InsightAgent]
    F --> D
    D -- unsupported claim --> F
    F -- validated insights --> G[ReportWriterAgent]
    G --> H[FinalReviewerAgent]
    H -- revision required --> G
    H -- approved --> I[Final JSON Response]
```

---

## 4. Agents and Responsibilities

| Agent | Responsibility | Can Block or Retry? |
|---|---|---|
| `PlannerAgent` | Decomposes user question and revises search strategy | Yes |
| `PaperRetrieverAgent` | Retrieves papers from public API or sample corpus | Yes |
| `EvidenceEvaluatorAgent` | Scores source relevance and evidence coverage | Yes |
| `SummarizerAgent` | Summarises approved sources | No |
| `InsightAgent` | Extracts themes, contradictions, and gaps | Yes |
| `ReportWriterAgent` | Writes final cited research brief | No |
| `FinalReviewerAgent` | Checks final quality, caveats, and formatting | Yes |

---

## 5. What Makes This Multi-Agent

This is not a linear pipeline. The system includes:

- Planner ↔ Evaluator feedback loop
- Retriever retry and fallback path
- Evaluator blocking unsupported claims
- Insight revision after critique
- Final Reviewer → Writer revision loop
- Shared memory across all agents
- Structured trace logs for every agent decision

---

## 6. Tech Stack

| Component | Technology |
|---|---|
| API | FastAPI |
| Orchestration | LangGraph-style state machine |
| LLM Provider | Compass |
| Models | GPT-4.1, GPT-5.1, text-embedding-3-large |
| Retrieval | Semantic Scholar API + local fallback corpus |
| Logging | JSONL logs in `/logs/` and stdout |
| Container | Docker |
| Runtime | CPU-only |

---

## 7. Compass Configuration

This project uses Compass through OpenAI-compatible environment variables.

Create a local `.env` file:

```bash
OPENAI_API_KEY=your-compass-api-key
OPENAI_BASE_URL=https://compass.core42.ai/v1
MODEL_FAST=gpt-4.1
MODEL_REASONING=gpt-5.1
EMBEDDING_MODEL=text-embedding-3-large
SAMPLE_MODE=false
```

Do **not** commit `.env`.

A safe `.env.example` is included.

---

## 8. Local Run Instructions

Install dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Start the API server:

```bash
source .env
python run.py
```

The server runs on:

```text
http://localhost:8000
```

Health check:

```bash
curl http://localhost:8000/health
```

Run an example request:

```bash
curl -X POST http://localhost:8000/run \
  -H "Content-Type: application/json" \
  -d @input_examples/example_1.json
```

---

## 9. Docker Run Instructions

Build:

```bash
docker build -t gulfheat-research-agent .
```

Run:

```bash
docker run -p 8000:8000 \
  -e OPENAI_API_KEY=$OPENAI_API_KEY \
  -e OPENAI_BASE_URL=https://compass.core42.ai/v1 \
  -e SAMPLE_MODE=true \
  gulfheat-research-agent
```

Test:

```bash
curl -X POST http://localhost:8000/run \
  -H "Content-Type: application/json" \
  -d @input_examples/example_1.json
```

---

## 10. API Contract

### Endpoint

```text
POST /run
```

### Request

```json
{
  "question": "What is the evidence that heat stress reduces construction productivity in Gulf climates?",
  "max_sources": 8,
  "region_focus": "Gulf",
  "output_format": "research_brief"
}
```

### Response

```json
{
  "trace_id": "run_research_001",
  "answer": {
    "executive_summary": "Evidence indicates that heat stress can reduce construction productivity, especially during high heat-index periods...",
    "key_findings": [
      {
        "finding": "High heat exposure is associated with reduced work pace and increased rest requirements.",
        "confidence": "high",
        "citations": ["S1", "S3", "S4"]
      },
      {
        "finding": "Schedule shifting and hydration/rest protocols are better supported than equipment-heavy interventions.",
        "confidence": "medium",
        "citations": ["S2", "S6"]
      }
    ],
    "limitations": [
      "Some Gulf-specific sources are observational rather than experimental.",
      "Productivity impacts vary by job type, site controls, and acclimatisation."
    ],
    "recommended_next_steps": [
      "Run local site-level analysis using heat index and productivity logs.",
      "Pilot schedule-shifting interventions during peak summer months."
    ]
  },
  "citations": [
    {
      "id": "S1",
      "title": "Occupational heat stress and productivity loss in outdoor labour",
      "year": 2021,
      "source": "Semantic Scholar"
    }
  ],
  "confidence": 0.86,
  "agent_summary": {
    "agents_used": 7,
    "retries": 2,
    "fallback_used": true
  }
}
```

---

## 11. Sample Inputs and Outputs

Included files:

```text
input_examples/
├── example_1.json
├── example_2.json
└── example_3.json

output_examples/
├── example_1_output.json
├── example_2_output.json
└── example_3_output.json
```

---

## 12. Logs

Agent traces are saved to:

```text
logs/agent_trace.jsonl
```

Each line includes:

- `timestamp`
- `trace_id`
- `agent_name`
- `action`
- `input_summary`
- `output_summary`
- `target_agent`
- `confidence`
- `retry_count`
- `status`

Example:

```json
{
  "timestamp": "2026-05-24T10:15:34.991Z",
  "trace_id": "run_research_001",
  "agent_name": "EvidenceEvaluatorAgent",
  "action": "evaluate_relevance",
  "input_summary": "7 candidate papers with titles, abstracts, years, and citation metadata.",
  "output_summary": "Coverage insufficient for Gulf-specific evidence. Requested revised search.",
  "target_agent": "PlannerAgent",
  "confidence": 0.61,
  "retry_count": 0,
  "status": "needs_revision"
}
```

---

## 13. Failure Handling

The system handles:

| Failure | Behaviour |
|---|---|
| Compass quota error | Returns structured error and suggests retry; sample mode available |
| Public API timeout | Retries once, then switches to `/data/sample_papers.json` |
| Empty retrieval result | Planner broadens search query |
| Unsupported claim | Evaluator blocks claim and requests revision |
| Malformed input | API returns `400` with validation message |
| Long execution | Internal timeout prevents exceeding 15-minute limit |

---

## 14. Limitations

- This is a research assistant, not a replacement for expert review.
- Citation quality depends on available metadata from public APIs.
- Sample mode uses a small cached corpus for reproducibility.
- The system currently supports English-language research questions.

---

## 15. Future Work

- Add multilingual paper retrieval
- Add PDF full-text parsing
- Add human-in-the-loop approval for high-risk recommendations
- Add persistent project memory across research sessions
- Integrate deployment-grade monitoring for incubation

---

## 16. Repository Structure

```text
/project-root
│── app/
│   ├── agents/
│   ├── orchestration/
│   ├── tools/
│   └── schemas.py
│── data/
│   └── sample_papers.json
│── scripts/
│   └── download_sample_data.py
│── run.py
│── requirements.txt
│── Dockerfile
│── metadata.json
│── input_examples/
│── output_examples/
│── logs/
│── .env.example
│── README.md
```

---

## 8. Strong Demo Video Example

Your demo video should be **2–3 minutes**. It should prove that the system works, not just describe the idea.

### Strong Demo Structure

| Time | Segment | What to Show |
|---:|---|---|
| 0:00–0:20 | Problem | State the use case and why it matters. |
| 0:20–0:45 | Architecture | Show the agent diagram and explain the feedback loop. |
| 0:45–1:30 | Live run | Submit a real input to `POST /run` or UI backed by API. |
| 1:30–2:05 | Agent collaboration | Show logs where agents critique, retry, or revise. |
| 2:05–2:35 | Output | Show final structured result and why it is useful. |
| 2:35–3:00 | Robustness and impact | Mention fallback handling, Compass, and deployment potential. |

---

## 9. Strong Demo Script Example

Use this as a model for your own narration.

### 0:00–0:20 — Problem

> “This submission addresses Use Case 16: Autonomous Research Assistant. Strategy and operations teams often need fast evidence reviews, but manual research takes hours or days. Our agent system turns a research question into a cited, quality-checked research brief.”

### 0:20–0:45 — Agent Architecture

> “The system uses seven agents: Planner, Retriever, Evidence Evaluator, Summarizer, Insight Agent, Report Writer, and Final Reviewer. The important point is that this is not a linear chain. The Evaluator can reject weak evidence, send the task back to the Planner, and block unsupported claims before the report is written.”

Show architecture diagram.

### 0:45–1:30 — Live Run

> “Here I’m submitting a research question through the required `POST /run` endpoint on port 8000. The app is running in Docker and uses Compass through the OpenAI-compatible base URL.”

Show terminal:

```bash
curl -X POST http://localhost:8000/run \
  -H "Content-Type: application/json" \
  -d @input_examples/example_1.json
```

Show that a real response is generated.

### 1:30–2:05 — Agent Collaboration Moment

> “Now I’ll open the agent trace. You can see the Retriever initially found weak Gulf-specific coverage. The Evidence Evaluator rejected it, the Planner revised the query, and the Retriever switched to fallback mode after a public API timeout. Later, the Evaluator removed an unsupported claim before the final report was approved.”

Show `logs/agent_trace.jsonl` with highlighted lines:

```json
"status": "needs_revision"
"target_agent": "PlannerAgent"
"action": "revise_search_strategy"
"status": "retrying"
"action": "fallback_retrieval"
"action": "validate_claims"
```

### 2:05–2:35 — Final Output

> “The final output includes an executive summary, key findings, citations, limitations, confidence score, and recommended next steps. It is suitable for an analyst to review and refine, rather than a generic answer.”

Show final JSON or UI output.

### 2:35–3:00 — Robustness and Impact

> “The system handles Compass and public API failures, supports sample mode for reproducibility, and completes within the 15-minute evaluation window. With more data connectors and persistent memory, this could become a reusable research capability for G42 teams.”

---

## 10. Strong Demo Recording Checklist

Before submitting your demo video, confirm:

- [ ] Video is **2–3 minutes**
- [ ] Shows the selected **use case ID**
- [ ] Shows the **agent architecture**
- [ ] Shows a real execution through `POST /run` or a UI backed by that endpoint
- [ ] Shows the system running on port `8000`
- [ ] Mentions **Compass integration**
- [ ] Shows at least one agent collaboration moment in logs
- [ ] Shows the final output
- [ ] Explains business, societal, or strategic value
- [ ] Does **not** expose API keys, secrets, or private credentials

---

## 11. Additional Strong Architecture Mini-Examples

Use these as inspiration if your selected use case is different.

---

### Example A: Customer Experience Intelligence

**Use Case ID:** `18`  
**Agents:** Feedback Aggregator, Sentiment Agent, Journey Mapper, Pain Detector, Recommender, Evaluator

```mermaid
flowchart TD
    A[Customer Reviews / Feedback] --> B[Feedback Aggregator]
    B --> C[Sentiment Agent]
    C --> D[Journey Mapper]
    D --> E[Pain Detector]
    E --> F[Recommendation Agent]
    F --> G[Evaluator Agent]

    G -- "recommendation too generic" --> F
    G -- "journey stage unclear" --> D
    E -- "low confidence cluster" --> B

    B --> M[(Shared Memory)]
    C --> M
    D --> M
    E --> M
    F --> M
    G --> M

    G -- approved --> H[CX Improvement Plan]
```

Strong collaboration signals:

- Evaluator rejects generic recommendations.
- Journey Mapper revises unclear journey stages.
- Pain Detector asks Aggregator for more examples.
- Shared memory stores customer topics, sentiment, journey stage, and confidence.

---

### Example B: Supply Chain Prediction

**Use Case ID:** `22`  
**Agents:** Supply Mapper, Risk Monitor, Disruption Predictor, Simulator, Mitigation Agent, Critic

```mermaid
flowchart TD
    A[Input: Product + Source Country + Destination] --> B[Supply Mapper]
    B --> C[Risk Monitor]
    C --> D[Disruption Predictor]
    D --> E[Scenario Simulator]
    E --> F[Mitigation Agent]
    F --> G[Critic Agent]

    G -- "route risk still high" --> E
    G -- "missing supplier alternative" --> B
    D -- "confidence below threshold" --> C

    C --> T1[UN Comtrade / Public Risk Data]
    B --> T2[Static Sample Trade Data]
    E --> M[(Shared Scenario State)]
    F --> M
    G --> M

    G -- approved --> H[Mitigation Plan]
```

Strong collaboration signals:

- Predictor requests more risk signals if confidence is low.
- Critic challenges the mitigation plan.
- Simulator reruns a scenario after critique.
- Supply Mapper identifies alternative suppliers.

---

### Example C: Legal Intelligence

**Use Case ID:** `21`  
**Agents:** Clause Extractor, Risk Analyzer, Compliance Checker, Summarizer, Recommender, Legal Reviewer

```mermaid
flowchart TD
    A[Input Legal Document] --> B[Clause Extractor]
    B --> C[Risk Analyzer]
    C --> D[Compliance Checker]
    D --> E[Summarizer]
    E --> F[Recommender]
    F --> G[Legal Reviewer]

    G -- "risk unsupported" --> C
    G -- "missing compliance reference" --> D
    C -- "ambiguous clause" --> B

    B --> M[(Shared Clause Store)]
    C --> M
    D --> M
    E --> M
    F --> M
    G --> M

    G -- approved --> H[Risk Summary + Recommended Actions]
```

Strong collaboration signals:

- Risk Analyzer sends ambiguous clauses back to Clause Extractor.
- Legal Reviewer blocks unsupported risk claims.
- Compliance Checker revises missing references.
- Final recommendations are traceable to clauses.

---

## 12. Strong Output Example

Strong outputs are structured, useful, and include confidence and limitations.

### Example Response

```json
{
  "trace_id": "run_research_001",
  "status": "success",
  "use_case_id": "16",
  "result": {
    "title": "Evidence Brief: Heat Stress and Construction Productivity in Gulf Climates",
    "executive_summary": "Available evidence suggests that high heat exposure can materially reduce outdoor construction productivity, especially during peak heat-index periods. The strongest evidence supports schedule adjustments, hydration/rest protocols, and heat monitoring as practical interventions.",
    "key_findings": [
      {
        "finding": "Heat stress is associated with slower work pace, increased fatigue, and greater need for recovery breaks.",
        "confidence": "high",
        "supporting_sources": ["S1", "S2", "S4"]
      },
      {
        "finding": "Gulf-specific evidence exists but is less comprehensive than global occupational heat literature.",
        "confidence": "medium",
        "supporting_sources": ["S3", "S5"]
      },
      {
        "finding": "Administrative controls such as schedule shifting and rest protocols are better supported than claims about specific cooling equipment cost-effectiveness.",
        "confidence": "medium",
        "supporting_sources": ["S2", "S6"]
      }
    ],
    "recommended_actions": [
      "Pilot heat-index-based shift scheduling during high-risk months.",
      "Collect local productivity and heat exposure data to validate site-level impact.",
      "Use hydration, rest, and shaded recovery protocols as baseline controls."
    ],
    "limitations": [
      "Several sources are observational.",
      "Productivity impact varies by role, acclimatisation, site controls, and measurement method.",
      "The system does not provide occupational health advice; expert review is recommended."
    ]
  },
  "agent_collaboration": {
    "agents_invoked": [
      "PlannerAgent",
      "PaperRetrieverAgent",
      "EvidenceEvaluatorAgent",
      "SummarizerAgent",
      "InsightAgent",
      "ReportWriterAgent",
      "FinalReviewerAgent"
    ],
    "feedback_loops": 3,
    "retries": 2,
    "fallback_used": true,
    "unsupported_claims_removed": 1
  },
  "confidence": 0.86
}
```

---

## 13. Strong Repository Structure Example

A strong repository is easy to evaluate automatically.

```text
/project-root
│── app/
│   │── __init__.py
│   │── config.py
│   │── schemas.py
│   │── agents/
│   │   │── planner.py
│   │   │── retriever.py
│   │   │── evaluator.py
│   │   │── summarizer.py
│   │   │── insight.py
│   │   │── writer.py
│   │   └── reviewer.py
│   │── orchestration/
│   │   │── graph.py
│   │   └── state.py
│   │── tools/
│   │   │── compass_client.py
│   │   │── semantic_scholar.py
│   │   └── fallback_corpus.py
│   └── logging_utils.py
│── data/
│   └── sample_papers.json
│── scripts/
│   └── validate_local.sh
│── input_examples/
│   │── example_1.json
│   │── example_2.json
│   └── example_3.json
│── output_examples/
│   │── example_1_output.json
│   │── example_2_output.json
│   └── example_3_output.json
│── logs/
│   └── agent_trace.jsonl
│── run.py
│── run_ui.py
│── requirements.txt
│── Dockerfile
│── metadata.json
│── .env.example
└── README.md
```

---

## 14. Strong `.env.example`

Your `.env.example` should include all variables but no real secrets.

```bash
# Compass configuration
OPENAI_API_KEY=your-compass-api-key-here
OPENAI_BASE_URL=https://compass.core42.ai/v1

# Model selection
MODEL_FAST=gpt-4.1
MODEL_REASONING=gpt-5.1
EMBEDDING_MODEL=text-embedding-3-large

# Runtime behaviour
SAMPLE_MODE=true
LOG_LEVEL=INFO
MAX_EXECUTION_SECONDS=900

# Optional public API settings
PUBLIC_API_TIMEOUT_SECONDS=8
MAX_RETRIES=2
```

Strong because:

- No real keys
- Uses standard Compass variables
- Supports sample mode
- Documents runtime limits
- Makes evaluation predictable

---

## 15. Strong `POST /run` Input Examples

Include at least three files in `input_examples/`.

### `input_examples/example_1.json`

```json
{
  "question": "What is the evidence that heat stress reduces construction productivity in Gulf climates?",
  "max_sources": 8,
  "region_focus": "Gulf",
  "output_format": "research_brief"
}
```

### `input_examples/example_2.json`

```json
{
  "question": "Which interventions are best supported for reducing heat-related productivity loss in outdoor work?",
  "max_sources": 6,
  "region_focus": "global",
  "output_format": "evidence_table"
}
```

### `input_examples/example_3.json`

```json
{
  "question": "What evidence gaps remain in occupational heat stress research for construction workers in the UAE?",
  "max_sources": 10,
  "region_focus": "UAE",
  "output_format": "gap_analysis"
}
```

---

## 16. Strong Collaboration Evidence Checklist

Before submitting, inspect your own logs and ask:

- [ ] Do at least two agents interact more than once?
- [ ] Does one agent critique or validate another agent’s output?
- [ ] Is there a retry, branch, fallback, or escalation?
- [ ] Is there shared context or memory across agents?
- [ ] Can the Evaluator, Reviewer, or Critic block poor output?
- [ ] Are agent roles clearly distinct?
- [ ] Are traces saved in `/logs/`?
- [ ] Are traces also visible in stdout?
- [ ] Are trace fields structured and machine-readable?
- [ ] Would a judge understand the agent workflow from the logs alone?

If most answers are “no”, your submission may look like a weak linear pipeline.

---

## 17. Strong vs Weak Comparison

| Weak Submission | Strong Submission |
|---|---|
| “We have three agents: A, B, and C.” | Agents have clear roles, authority, and interaction rules. |
| A sends output to B, B sends output to C. | Agents loop, critique, retry, branch, and revise. |
| Logs only say “Agent started” and “Agent finished.” | Logs show decisions, targets, confidence, retries, and status. |
| README says “run the app” but lacks details. | README includes exact commands, API schema, examples, and limitations. |
| Demo shows only UI screens. | Demo shows API run, logs, final output, and architecture. |
| Uses hardcoded sample answers. | Uses Compass calls, tools, fallback sample mode, and real logic. |
| No error handling. | Handles API timeout, quota issues, empty data, and malformed input. |

---

## 18. Final Strong Submission Pre-Flight Check

A strong submission should pass this checklist before upload:

### Required Files

- [ ] `run.py`
- [ ] `requirements.txt`
- [ ] `Dockerfile`
- [ ] `metadata.json`
- [ ] `.env.example`
- [ ] `README.md`
- [ ] `input_examples/` with at least 3 examples
- [ ] `output_examples/` with at least 3 examples
- [ ] `logs/` with agent trace examples
- [ ] `app/` containing agent logic

### Required Behaviour

- [ ] Runs on port `8000`
- [ ] Provides `POST /run`
- [ ] Uses Compass via environment variables
- [ ] Does not commit API keys
- [ ] Completes within 15 minutes
- [ ] Runs on CPU
- [ ] Has no manual setup steps
- [ ] Handles failures gracefully
- [ ] Produces structured logs
- [ ] Demonstrates real multi-agent collaboration

### Recommended Extras

- [ ] Architecture diagram in README
- [ ] Sample mode for reproducibility
- [ ] Health check endpoint
- [ ] Clear limitations section
- [ ] Human-readable and JSON outputs
- [ ] Optional UI on port `8001`

---

## 19. What Judges Should Be Able to Say About Your Submission

After reviewing a strong submission, judges should be able to say:

> “I understand the problem this solves.”

> “I can run it without manual setup.”

> “The system clearly connects to Compass.”

> “The agents have distinct responsibilities.”

> “The logs prove real collaboration, not a linear chain.”

> “The output is useful and in the system’s workflow.”

> “The team made thoughtful trade-offs.”

> “This could plausibly be improved into a deployable G42 capability.”

That is the bar.