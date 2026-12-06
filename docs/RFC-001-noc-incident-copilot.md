# RFC-001: NOC Incident Copilot

Status: Accepted, retrospective (written after v0.1 was built) · Version 1.0 · 2026-12-05

This RFC records why the system is designed the way it is. [README.md](../README.md) covers setup and usage; [DESIGN.md](../DESIGN.md) holds the measured trade-offs; [evals/results.md](../evals/results.md) is the dated log of every eval run.

## 1. Problem

When a circuit alarm fires, a NOC engineer has to look up the customer and contract, find the right runbook among many similar ones, and write a customer notice within the contract's update window. Doing this by hand is slow and error-prone under pressure: the wrong runbook, a missed SLA cadence, or another customer's name in the email.

**Users:** NOC operators on shift, who review and send the notice. Their customers only receive the reviewed result.

**Proposal:** a copilot that turns one alarm into a grounded, structured draft notice, cites the runbook it used, refuses when no runbook fits, and enforces contract rules in code before an operator sees the draft.

## 2. Goals and scope

| In scope | Out of scope |
|---|---|
| One alarm in, one draft notice out, plus cited runbooks | Sending email or updating a ticketing system |
| Retrieval over a runbook library, with abstain | Running remediation actions on network devices |
| Structured output validated by schema | Autonomous multi-step planning (this is an LLM workflow, not an agent) |
| Deterministic guardrails: tenant isolation, SLA cadence | Real customer or telemetry data (all data is synthetic) |
| Offline and CI evaluation of retrieval and drafts | Multi-language notices, authentication, multi-tenant hosting |
| A public demo with hard usage limits | |

## 3. High-level architecture

```mermaid
flowchart LR
    op["Operator<br/>(Streamlit console)"] -->|alarm| agent["IncidentAgent<br/>process_alarm()"]
    agent -->|circuit_id| db[("SQLite<br/>circuits")]
    agent -->|alarm text| ret["Retriever"]
    ret --> chroma[("ChromaDB<br/>section + alias vectors")]
    ret --> bm25["BM25<br/>in-memory"]
    ret --> ce["Cross-encoder<br/>MiniLM, CPU"]
    ret -.->|embeddings| oai1(["OpenAI<br/>text-embedding-3-small"])
    agent -->|prompt + context| llm(["OpenAI gpt-4o-mini<br/>via Instructor"])
    llm -->|IncidentNotificationDraft| guard["Guardrails"]
    guard -->|draft + checks| op
    runbooks[/"20 Markdown runbooks"/] -->|indexer| chroma
    runbooks --> bm25
```

| Component | Responsibility | External dependency |
|---|---|---|
| Streamlit console | Pick circuit and alarm, show citations, draft and guardrail results; a human marks it reviewed | Streamlit Community Cloud (demo) |
| `IncidentAgent` | Orchestrates the four steps below as a fixed pipeline | none |
| Telemetry store | Ground truth for client, tier, SLA, route | SQLite file |
| Retriever | Hybrid search, rerank, abstain | OpenAI embeddings, Hugging Face model download |
| Drafting | Constrained generation into a Pydantic schema | OpenAI Chat Completions |
| Guardrails | Fail closed on tenant mismatch; clamp the update window to the SLA | none |

## 4. Data model and data flow

**Entities**

| Entity | Where | Key fields |
|---|---|---|
| `AlarmPayload` (input) | `src/schemas.py` | `incident_id`, `circuit_id`, `alarm_type`, `raw_symptom`, `detected_at` |
| `circuits` table | `src/telemetry_db.py` | `circuit_id` (PK), `client_name`, `client_tier` (Tier-1/2/3), `contracted_sla_hours`, `origin_location`, `dest_location`, `contact_email`, `circuit_status` |
| Runbook chunk | ChromaDB `noc_runbooks_index` | text = one numbered section or alias line; metadata `source_file`, `section`, `chunk_id`, `parent_text` (whole runbook) |
| `IncidentNotificationDraft` (output) | `src/schemas.py` | `incident_id`, `client_name`, `circuit_id`, `severity` (P1–P4), `root_cause_category`, `mitigation_action_taken`, `estimated_restoration_time`, `next_update_window_minutes` (>0), `notification_email_body` |
| Guardrail report | `src/agent/guardrails.py` | `tenant_isolation_passed`, `sla_compliance_passed`, `auto_remediated` |

**Flow of one alarm**

```mermaid
sequenceDiagram
    participant O as Operator
    participant A as IncidentAgent
    participant D as SQLite
    participant R as Retriever
    participant L as gpt-4o-mini
    participant G as Guardrails
    O->>A: AlarmPayload
    A->>D: get_circuit_details(circuit_id)
    D-->>A: client, tier, SLA, route
    A->>R: "ALARM_TYPE: symptom"
    R->>R: dense top-8 + BM25 top-8 → RRF → rerank top-8
    alt top rerank logit < T (-7)
        R-->>A: no context (abstain)
    else
        R-->>A: top-2 whole runbooks with citations
    end
    A->>L: system rules + telemetry + runbooks
    L-->>A: IncidentNotificationDraft (schema-validated, 2 retries)
    A->>G: draft, alarm, circuit
    alt client or circuit mismatch
        G-->>O: GuardrailViolation, no draft shown
    else
        G-->>A: clamp update window to SLA if needed
        Note over A: on abstain, the email body is replaced<br/>by a fixed human hand-off message
        A-->>O: draft, citations, guardrail report
    end
```

Retrieval uses **small-to-big**: sections and alias lines are what gets matched, but the whole parent runbook is what the reranker scores and what the model reads.

## 5. Core technical design

- **Retrieval:** dense search on section chunks (cosine, `text-embedding-3-small`) and BM25 on the same chunks, fused with Reciprocal Rank Fusion (k = 60); the fused top-8 files are rescored by `cross-encoder/ms-marco-MiniLM-L-6-v2` on (query, first 2,000 characters of the runbook).
- **Abstain:** if the best reranker logit is below `RETRIEVAL_ABSTAIN_THRESHOLD` (default -7), no runbook is passed; the model is told to escalate, and the email is replaced by a fixed hand-off template so nothing model-written about a fault goes out.
- **Generation:** Instructor wraps the OpenAI client so the response must parse into `IncidentNotificationDraft`; it retries up to 2 times on validation errors. Temperature 0.1. The prompt forbids an unconfirmed restoration time.
- **Guardrails:** run after generation, in code. Tenant isolation compares the draft's client and circuit with the database and raises if they differ (fail closed). The SLA check clamps `next_update_window_minutes` to `contracted_sla_hours × 60` and records that it did so.
- **Interfaces:** a Python call, `IncidentAgent.process_alarm(alarm) → (draft, circuit, context, checks)`, used by the console, tests and evals. No HTTP API yet.
- **Error handling:** unknown circuit → `ValueError`; schema failure after retries → exception surfaced to the operator; guardrail breach → `GuardrailViolation` with a reason, shown instead of a draft.
- **Public demo controls** (branch `feat/streamlit-cloud-demo`): the API key lives only in Streamlit secrets; per-session limit 5, 10 s cooldown, 10 per IP and 100 globally per day, 500-character input cap, and a kill switch.

## 6. Project structure (`main`)

```
app/app.py              Streamlit console (the demo branch splits it into pages)
src/schemas.py          AlarmPayload, IncidentNotificationDraft
src/telemetry_db.py     SQLite circuit catalog: seed and lookup
src/rag/indexer.py      Split runbooks into sections and aliases, build ChromaDB
src/rag/hybrid.py       BM25 corpus and RRF fusion
src/rag/rerank.py       Cross-encoder and abstain threshold
src/rag/retriever.py    Dense + BM25 → RRF → rerank → parent runbooks or empty
src/agent/incident_agent.py   The pipeline
src/agent/guardrails.py       Tenant isolation, SLA clamp
data/noc_runbooks/      20 runbooks (4 are near-duplicate distractors)
evals/                  Golden set, scenario sets, eval scripts, results log
tests/                  Guardrail, rule-check, pipeline and live eval tests
.github/workflows/eval-regression.yml   CI quality gate
```

## 7. Key decisions and trade-offs

| Decision | Alternatives considered | Why this one |
|---|---|---|
| Fixed pipeline, not an agent loop | LangGraph or tool-calling agent | Every alarm needs the same four steps; a fixed order is cheaper, testable and easier to audit |
| Hybrid retrieval + cross-encoder | Dense only; dense + BM25 only | Near-duplicate runbooks (metro vs long-haul, leak vs flap) confuse dense search; the reranker lifted recall@1 from 0.851 (fused) to 0.923 on 456 tickets |
| Reranker on CPU | Hosted rerank API, GPU | Free and works on the demo host; becomes the bottleneck only above about 8 concurrent requests |
| Abstain threshold T = -7 | -9 (old default), 0.5 (old CI value) | Swept on 500 tickets: refuses 88.6% of non-faults while refusing 5.3% of real faults |
| Schema-constrained output (Instructor + Pydantic) | Free text plus regex | Downstream checks need typed fields such as the update window |
| Guardrails in code, not in the prompt | Ask the model to comply | The model can ignore a prompt; a code check cannot be talked out of |
| SQLite + ChromaDB, local files | PostgreSQL + pgvector, hosted vector DB | 4 circuits and 194 vectors; no server to run. Revisit at real scale |
| `gpt-4o-mini` to draft and judge | `gpt-6-sol` | About 23× cheaper to draft and 20× cheaper to judge; the larger judge passed everything and still missed a reversed routing action |
| LLM-as-judge plus deterministic rules in CI | Judge only; human review only | The judge is noisy (12 of 44 verdicts flip between runs); rules are cheap and stable but narrow |

## 8. Risks, open questions and success metrics

**Risks**

- Runbook confusion between close pairs: all 5 golden-set top-1 misses are such pairs, often triggered by negated sentences ("not a route leak").
- A wrongly refused real fault (about 5% at T = -7) receives only the hand-off email.
- Drafts describe runbook steps as already done; the system has no record of what the NOC actually did.
- The faithfulness judge scores against the retrieved runbook, so it rewards a draft that faithfully follows the *wrong* runbook.
- All data is synthetic and the threshold was chosen without a held-out set.

**Open questions**

- Should the email state action status from a ticketing system instead of the runbook?
- Should non-fault tickets be filtered by a classifier before retrieval rather than by the reranker threshold?
- How should runbooks store "out of scope" text so the reranker does not match on it?

**Success metrics**

| Metric | Target | Latest (see DESIGN.md) |
|---|---|---|
| Golden-set hit@1 / hit@2 | ≥ 0.90 / 1.00 | 0.857 / 1.000 |
| Real faults refused | ≤ 5% | 5.3% |
| Non-fault tickets refused | ≥ 90% | 88.6% |
| Faithfulness mean (CI gate) | ≥ 0.85 | 0.885 (5 scenarios) |
| Guardrail breaches reaching the operator | 0 | 0 |
| Retrieval p95 at 4 concurrent requests | < 500 ms | 399 ms (local) |
| Draft latency p50 | < 5 s | 3.6 s |
| Operator edits needed before sending | to be measured | not measured |

Targets are proposed here and not yet agreed; the last row needs real operator use to measure.
