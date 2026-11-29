# NOC Incident Copilot

[![Eval regression](https://github.com/hchai4/noc-incident-copilot/actions/workflows/eval-regression.yml/badge.svg?branch=main)](https://github.com/hchai4/noc-incident-copilot/actions/workflows/eval-regression.yml)

A grounded RAG copilot for network operations. It turns an incoming circuit alarm into an SLA-compliant customer incident draft, using SQL telemetry as ground truth, SOP runbooks as retrieval context, and deterministic guardrails before anything is shown to an operator.

The Streamlit UI is a human-in-the-loop (HITL) dispatch console: operators pick a circuit and alarm, review citations and the draft email, then confirm dispatch.

**Live demo:**[NOC-Incident-Copilot](https://noc-incident-copilot-667awhtpukh2guav6tipro.streamlit.app/)   (see [Public demo](#public-demo-streamlit-community-cloud) for the limits)

| Dispatch console | Eval dashboard | Guardrail lab |
|---|---|---|
| [![Dispatch console](docs/screenshots/dispatch-console.webp)](docs/screenshots/dispatch-console.webp) | [![Eval dashboard](docs/screenshots/eval-dashboard.webp)](docs/screenshots/eval-dashboard.webp) | [![Guardrail lab](docs/screenshots/guardrail-lab.webp)](docs/screenshots/guardrail-lab.webp) |

## How it works

```
AlarmPayload
    │
    ├─ 1. Telemetry context injection
    │     SQLite lookup by circuit_id → client, tier, contracted SLA, route
    │
    ├─ 2. SOP retrieval (RAG)
    │     Header chunks + BM25, RRF shortlist, MiniLM rerank; abstain if CE < T
    │     Then small-to-big parent SOP (k=2 files), or empty → escalate
    │
    ├─ 3. Constrained generation
    │     gpt-4o-mini via Instructor → IncidentNotificationDraft (Pydantic)
    │
    └─ 4. Guardrail gate
          Tenant isolation (fail hard) + SLA update-window clamp (auto-remediate)
```

The copilot must not invent a restoration ETA. If field confirmation is missing, it schedules the next update within the customer's contracted window instead.

## Project layout

```
app/app.py                      Streamlit router (st.navigation, 3 pages)
app/app_pages/evals.py          Eval dashboard: DeepEval scores, failure analysis, retrieval ablation
app/app_pages/guardrails.py     Guardrail lab: Pydantic validation + tenant/SLA gate, no LLM
app/app_pages/console.py        Live HITL dispatch console (needs OPENAI_API_KEY + index)
app/common.py                   Boot seeding, secrets bridge, report loader
src/schemas.py                  AlarmPayload + IncidentNotificationDraft
src/telemetry_db.py             SQLite circuit catalog (seed + lookup)
src/rag/indexer.py              Split SOPs on numbered headers; embed sections + aliases
src/rag/hybrid.py               BM25 over sections/aliases; RRF fuse with dense ranks
src/rag/rerank.py               Cross-encoder ms-marco-MiniLM-L-6-v2; RETRIEVAL_ABSTAIN_THRESHOLD
src/rag/retriever.py            Dense + BM25 RRF, MiniLM rerank, parent SOP or empty
src/agent/incident_agent.py     End-to-end drafting pipeline
src/agent/guardrails.py         Tenant isolation + SLA compliance
data/noc_runbooks/              Markdown SOP source files (20; 4 are distractors)
data/circuits_telemetry.db      Generated SQLite DB (after seed)
data/chroma_db/                 Generated vector index (after index)
evals/golden_set.jsonl          45 labeled alarms (35 positive, 10 negative)
evals/retrieval_metrics.py      hit@1 / hit@2 / MRR / false-positive rate
evals/faithfulness_scenarios.jsonl  5 end-to-end alarms (4 SOP types + 1 must-abstain)
evals/faithfulness_eval.py      DeepEval faithfulness + factual alignment; writes JSON
evals/faithfulness_results.json Latest offline scores + timestamp (read by the console)
evals/results.md                Retrieval and faithfulness numbers by date
tests/                          Scenario, retrieval, and DeepEval tests
```

## Sample circuits

| Circuit ID | Client | Tier | SLA (hours) |
|---|---|---|---|
| `IEPL-9021-LAX-TYO` | Goldman & Sachs Trading | Tier-1 | 4 |
| `DIA-4410-SFO-JFK` | Stripe Cloud Platform | Tier-1 | 2 |
| `METRO-3301-ORD-CHI` | Midwest Logistics Corp | Tier-2 | 6 |
| `IPLC-8812-LON-FRA` | Acme Retail Wholesale | Tier-3 | 8 |

Supported alarm types in the UI: `FIBER_CUT`, `BGP_LEAK`, `POWER_FAIL`, `DDOS`.

SOP corpus is 20 runbooks in `data/noc_runbooks/`. Four of them are near-neighbor distractors: long-haul fiber cut, planned fiber maintenance, BGP session flap, and application-layer attack. They share wording with metro fiber, BGP leak, and volumetric DDoS so dense retrieval can pick the wrong sibling.

| File | Role |
|---|---|
| `sop_fiber_cut_metro.md` | Metro LOS / OTDR |
| `sop_fiber_cut_longhaul.md` | Distractor for metro cut |
| `sop_fiber_planned_maintenance.md` | Distractor for metro cut |
| `sop_bgp_route_leak.md` | Unintended leak / hijack |
| `sop_bgp_session_flap.md` | Distractor for leak |
| `sop_ddos_mitigation.md` | Volumetric flood |
| `sop_application_layer_attack.md` | Distractor for volumetric DDoS |
| `sop_power_outage_datacenter.md` | Utility / UPS |
| `sop_generator_fail_over.md` | Diesel fail-to-start |
| `sop_cooling_failure.md` | CRAC / thermal |
| `sop_sla_communication_policy.md` | Tier cadence; no ETA hallucination |
| `sop_dns_resolver_outage.md` | Recursive DNS |
| `sop_ntp_clock_skew.md` | Time source |
| `sop_tls_certificate_expiry.md` | Handshake / chain |
| `sop_peering_congestion.md` | IX / peer utilization |
| `sop_transponder_failure.md` | Single wavelength, fiber plant up |
| `sop_ospf_adjacency_down.md` | IGP neighbor |
| `sop_mpls_lsp_down.md` | RSVP / LDP LSP |
| `sop_customer_cpe_down.md` | Last-mile CPE |
| `sop_ixp_port_down.md` | Exchange switch port |

After the 5→20 expansion, whole-document retrieval ranked a BGP leak query as `sop_bgp_session_flap.md`. Header chunks plus small-to-big (10/22) raised hit@1. Hybrid BM25 + RRF (10/23) fuses lexical ranks with dense ranks; on this set hit@1 did not beat 10/22. Cross-encoder rerank on the RRF shortlist (10/24) recovered hit@1 to 0.857. With `RETRIEVAL_ABSTAIN_THRESHOLD=0.5`, all ten negatives return no SOP; the pipeline then tells the LLM there is no matching runbook and to escalate.

## Prerequisites

- Python 3.12+
- An OpenAI API key (`OPENAI_API_KEY`) for embeddings (`text-embedding-3-small`) and drafting (`gpt-4o-mini`)

## Setup

```bash
uv sync --all-groups
```

Create a `.env` in the repo root:

```bash
OPENAI_API_KEY=sk-...
```

Optional overrides:

| Variable | Default | Purpose |
|---|---|---|
| `TELEMETRY_DB_PATH` | `data/circuits_telemetry.db` | Circuit SQLite path |
| `RUNBOOKS_DIR` | `data/noc_runbooks` | SOP markdown directory |
| `CHROMA_PERSIST_DIR` | `data/chroma_db` | Chroma persist directory |
| `RETRIEVAL_ABSTAIN_THRESHOLD` | `-9.0` | Drop retrieval when the top MiniLM logit is below T. Default is off. Use `0.5` after 10/24 calibration. Set it on the process, not only in `.env` (`rerank.py` reads it at import, before `load_dotenv`). |

Seed telemetry and build the vector index (from the repo root):

```bash
python -m src.telemetry_db
python -m src.rag.indexer
```

## Run the console

```bash
streamlit run app/app.py
```

Opens at [http://localhost:8501](http://localhost:8501).

1. Select a circuit alarm and anomaly type.
2. Generate an incident draft (RAG + structured LLM output).
3. Review retrieved runbook citations, edit the customer email, and dispatch.

## Evaluation (retrieval)

`evals/golden_set.jsonl` is the answer key: 45 alarm strings, 35 with one expected SOP and 10 negatives that must not look like a runbook incident. `evals/retrieval_metrics.py` sends each query through `retrieve_sop_context` (`k=2` parent files) and scores filename match. It does not draft mail and does not use DeepEval. Query embedding still needs `OPENAI_API_KEY`.

The indexer splits each runbook on numbered headers (`1. Scope & Symptoms`, …), embeds those sections plus alarm aliases, and stores the full SOP as `parent_text`. The retriever searches extra dense hits, ranks the same sections with BM25, fuses both lists with RRF (`1 / (60 + rank)`), then scores the top 8 files with `cross-encoder/ms-marco-MiniLM-L-6-v2` on `(query, parent SOP)`. Evidence `relevance_score` is that CE logit, not dense cosine — do not compare FP to the old 0.65 cutoff. If the top logit is below `RETRIEVAL_ABSTAIN_THRESHOLD`, retrieval returns empty and the drafter escalates. BM25 reads markdown from disk; rebuild Chroma only after indexer changes. First MiniLM run downloads weights from Hugging Face.

```bash
uv run python -m src.rag.indexer
PYTHONPATH=. uv run python evals/retrieval_metrics.py
RETRIEVAL_ABSTAIN_THRESHOLD=0.5 PYTHONPATH=. uv run python evals/retrieval_metrics.py
```

Numbers in `evals/results.md` (same 45 rows):

| Date | Retriever | hit@1 | hit@2 | MRR | FP |
|---|---|---|---|---|---|
| 2026-10-21 | Whole document + aliases | 0.771 | 0.914 | 0.843 | 0.000 @ 0.65 cosine |
| 2026-10-22 | Header sections + aliases, parent SOP | 0.800 | 0.971 | 0.886 | 0.000 @ 0.65 cosine |
| 2026-10-23 | Dense + BM25, RRF k=60 | 0.771 | 0.971 | 0.871 | 0.000 @ 0.65 cosine |
| 2026-10-24 | RRF + MiniLM rerank, T=-9 | 0.857 | 1.000 | 0.929 | n/a (CE logit; 7/10 neg abstain) |
| 2026-10-24 | Same + abstain T=0.5 | 0.857 | 0.971 | 0.914 | n/a (CE logit; 10/10 neg abstain) |

T=0.5 is from the CE lists: 34 positives ≥ 0.97, one at -0.45; leftover negatives at T=-9 scored -8.66, -8.21, -1.62. At T=0.5, `pos-12` (BGP leak) abstains, so hit@2 drops and that row is the only miss. `tests/test_retrieval.py` can still fail on the single BGP leak string. Quote the 45-row table, not that one assert.

## Evaluation (faithfulness)

Retrieval metrics only check filenames. `evals/faithfulness_eval.py` runs the **whole pipeline** (retrieval at T=0.5 → `gpt-4o-mini` draft → guardrails) on the 5 alarms in `evals/faithfulness_scenarios.jsonl` — one per supported alarm type plus one billing question that must abstain — and judges the customer email with DeepEval on `gpt-4o-mini`:

- **Faithfulness**: every claim in the email is supported by the SOP text the pipeline actually retrieved. 1.0 = fully grounded.
- **Factual alignment** (DeepEval `HallucinationMetric`): the email does not contradict SOP + telemetry. This metric also penalizes **omitting** a context fact, so it reads lower than faithfulness.

```bash
uv run python -m src.telemetry_db                      # once; seeds circuits
RETRIEVAL_ABSTAIN_THRESHOLD=0.5 PYTHONPATH=. uv run python evals/faithfulness_eval.py
```

Each run costs 5 drafts + 10 judge calls and overwrites `evals/faithfulness_results.json` with per-scenario scores, judge reasons, cited files, guardrail flags, and a UTC timestamp. That JSON is committed on purpose: the Streamlit console reads it, and PR checks gate on it without needing an OpenAI key (see [CI](#ci-eval-regression-gate)).

Run of 2026-10-26 (judge `gpt-4o-mini`, threshold 0.85, T=0.5):

| Scenario | Cited SOP | Faithfulness | Factual alignment | Guardrails |
|---|---|---|---|---|
| FIBER_CUT | `sop_fiber_cut_metro.md` | 0.88 | 0.50 | pass |
| BGP_LEAK | `sop_bgp_route_leak.md` | 1.00 | 0.50 | pass |
| POWER_FAIL | `sop_power_outage_datacenter.md` | 0.89 | 1.00 | pass |
| DDOS | `sop_ddos_mitigation.md` | 0.89 | 0.50 | pass |
| INFO (no incident) | abstained | 0.80 | 0.50 | pass |

Faithfulness mean 0.891 (min 0.80); factual alignment mean 0.600 (min 0.50); retrieval correct 5/5; guardrails 5/5. The sub-0.85 faithfulness rows are wording, not retrieval: the fiber email implied "updates until resolution" where the SOP says every 60 minutes; the power email said 45-minute updates where the generator SOP says 15; the DDoS email repeated the alarm's 65 Gbps against the SOP's 50 Gbps threshold; the abstain email asserted "all circuits green" when the context only said escalate. Three 0.50 alignment rows are the judge flagging omitted SLA / cadence facts, not invented ones; reasons are in the JSON.

The console's right panel shows the mean scores, the matching scenario row for the selected alarm type, the judge model, and the `measured_at` timestamp, labelled as **offline** scores from this file. It does not score the draft on screen.

## Stress & stability evals

Two separate evals, run independently (CI: **Actions → Eval extended → Run workflow**, pick `retrieval-stress` or `judge-stability`).

**1. Retrieval stress (500 alarms)** — `evals/retrieval_stress.py` sends 500 synthetic tickets from `evals/stress_alarms_500.jsonl` (450 positives over all 20 SOPs with slot variation, typos and monitoring noise; 50 non-incident negatives) through the real `retrieve_sop_context` (Chroma dense + BM25 + RRF + MiniLM rerank). It reports P50/P95/P99 latency with a per-stage breakdown (`dense_init`, `dense_search`, `bm25`, `rerank`), throughput, Recall@1/@2, MRR, recall per SOP and per difficulty (`hard` = confusable pairs such as metro vs long-haul fiber, leak vs flap, DDoS vs app-layer), and abstain / false-positive rate on the negatives.

```bash
uv run python -m src.rag.indexer                       # once; needs OPENAI_API_KEY
RETRIEVAL_ABSTAIN_THRESHOLD=0.5 PYTHONPATH=. uv run python evals/retrieval_stress.py
PYTHONPATH=. uv run python evals/retrieval_stress.py --concurrency 8   # throughput under load
```

Dense latency includes the OpenAI embedding round trip, so it depends on your network. The index holds 20 runbooks, so this tests query volume and variety, not index size. Optional gates: `--max-p95-ms`, `--min-recall-at-2`. Results go to `evals/retrieval_stress_results.json`.

**2. Judge stability (46 scenarios x 3 runs)** — `evals/faithfulness_stability.py` runs the faithfulness pipeline on `evals/faithfulness_scenarios_46.jsonl` (2 per SOP + 6 abstain cases, spread over the 4 seeded circuits) three times, each run regenerating the draft and re-judging it, then reports per-run means, run-to-run std/range, scenarios that pass 0.85 in every run, and *flaky* scenarios (faithfulness range >= 0.2 across runs).

```bash
uv run python -m src.telemetry_db && uv run python -m src.rag.indexer   # once
RETRIEVAL_ABSTAIN_THRESHOLD=0.5 PYTHONPATH=. uv run python evals/faithfulness_stability.py --runs 3
```

Cost is 46 x 3 = 138 pipeline runs on `gpt-4o-mini` (draft plus two DeepEval metrics each). Gates: `--min-faith-mean`, `--max-run-range`, `--max-errors` (default 0: a failed scenario call fails the run). It writes `evals/faithfulness_stability_results.json` and does not touch `faithfulness_results.json`, so the console and the PR gate are unaffected.

Both datasets are generated by `evals/gen_alarms.py` with fixed seeds (rerun it to reproduce them byte for byte). Numbers from the first full runs are not recorded here yet.

## Tests

```bash
PYTHONPATH=. uv run python evals/retrieval_metrics.py  # 45-row retrieval baseline
pytest -s -v tests/test_retrieval.py      # SOP hit + relevance (BGP leak may fail after 5→20)
pytest -s -v tests/test_agent_scenarios.py  # fiber / BGP / power scenarios + guardrails
pytest -s -v tests/test_rag_evals.py      # 2-scenario pytest form of the faithfulness eval (asserts >= 0.85)
RETRIEVAL_ABSTAIN_THRESHOLD=0.5 PYTHONPATH=. uv run python evals/faithfulness_eval.py  # 5-scenario run, writes JSON
```

`pytest.ini` sets `pythonpath = .` so `src.*` imports resolve from the repo root. The metrics scripts do not read `pytest.ini`; that is why `PYTHONPATH=.` is required.

`tests/test_rag_evals.py` uses the same DeepEval metrics and 0.85 threshold as `evals/faithfulness_eval.py`, on two alarms (fiber cut, BGP leak), and fails the test instead of writing a file. Both call the live model and consume OpenAI quota; neither runs in CI (the `live-eval` job runs `faithfulness_eval.py` instead).

## CI eval regression gate

`.github/workflows/eval-regression.yml` runs `evals/check_thresholds.py`, which exits non-zero (failing the check) if any gate is missed:

| Gate | Required |
|---|---|
| Faithfulness mean | >= 0.85 |
| Faithfulness min (any scenario) | >= 0.75 |
| Factual alignment mean | >= 0.50 |
| Retrieval correct / guardrails passed | all scenarios |

- **`offline-gate`** (every PR and push to `main`, no secrets): `tests/test_guardrails.py`, then the gate on the committed `evals/faithfulness_results.json`.
- **`live-eval`** (push to `main`, weekly Monday 03:00 UTC, or manual dispatch): re-runs `faithfulness_eval.py` with the `OPENAI_API_KEY` repo secret, gates the fresh results, and uploads the JSON as an artifact. Not run on PRs.

Thresholds can be overridden with flags, e.g. `python evals/check_thresholds.py --faithfulness-mean 0.9`.

## Guardrails

Implemented in `src/agent/guardrails.py`:

- **Tenant isolation** — draft `client_name` / `circuit_id` must match the alarm and the SQL row. Mismatch raises `GuardrailViolation`.
- **SLA cadence** — `next_update_window_minutes` must be ≤ `contracted_sla_hours * 60`. If not, the value is clamped and marked `auto_remediated`.

## Public demo (Streamlit Community Cloud)

Anyone can open the demo with no login and no access code. It has three tabs:

- **Dispatch console** (live): drafts an incident email with `gpt-4o-mini` using retrieved runbooks. This is the only tab that calls OpenAI.
- **Eval dashboard**: DeepEval scores from a saved offline run of 5 scenarios (`evals/faithfulness_results.json`). Nothing is recomputed in the browser.
- **Guardrail lab**: Pydantic validation and the tenant/SLA gate on an editable draft. No LLM, no cost.

**Demo conditions.** The live console is rate-limited so a public link cannot run up the bill (`app/guard.py`):

| Limit | Setting | Value |
|---|---|---|
| Drafts per browser session | `DEMO_SESSION_LIMIT` | 5 |
| Cooldown between drafts | `DEMO_COOLDOWN_SECONDS` | 10 s |
| Drafts per client IP per UTC day | `DEMO_CLIENT_DAILY_LIMIT` | 10 |
| Drafts per UTC day, all visitors | `DEMO_DAILY_LIMIT` | 100 |
| Telemetry text length | `DEMO_MAX_INPUT_CHARS` | 500 chars |
| Kill switch | `DEMO_LIVE_ENABLED` | `true` |
| Optional access code | `DEMO_ACCESS_CODE` | unset (open) |

- Once the daily budget is used up, the live console pauses until 00:00 UTC; the other two tabs keep working.
- Drafts are for demonstration only. No email is ever sent, and the app does not save what you type.
- Counters are in memory, so an app restart resets them. The hard backstop is a monthly budget cap on the OpenAI project that owns the key.
- The app may sleep when idle; the first visit after a sleep takes a minute to wake and, on a cold start, to rebuild the vector index.

### Deploy your own copy

1. Create a **dedicated OpenAI project** with a small monthly budget (Settings > Limits) and a separate API key.
2. On [share.streamlit.io](https://share.streamlit.io) create an app from this repo with main file `app/app.py` and Python 3.12.
3. Paste secrets in App > Settings > Secrets (template: `.streamlit/secrets.toml.example`). `.env` and `.streamlit/secrets.toml` are gitignored; the key stays server-side and is never shown in errors.
4. On first boot the app seeds the SQLite catalog and builds the Chroma index (a few cents of embeddings).
5. Refresh the dashboard by re-running `python -m evals.faithfulness_eval` and committing the JSON.
