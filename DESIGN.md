# Design notes

Measurements from 2026-11-29 to 2026-11-30 on synthetic data and one local machine (Apple M4 Pro, reranker on CPU). Raw files are in [`evals/`](evals/).

## 1. Architecture trade-offs

| Decision | Gained | Paid / still open |
|---|---|---|
| Dense + BM25 → RRF → cross-encoder rerank | recall@1 on 456 fault tickets: dense 0.897, fused 0.851, reranked **0.923** | RRF alone is worse than dense; the reranker adds 66 ms p95 and is needed to win it back |
| Rerank on CPU, no GPU | Runs on the hosted demo's hardware class; total p95 411 / 399 / 491 / **796 ms** at concurrency 1 / 4 / 8 / 16 (QPS 3.0 → 26.3, 500 requests each, no errors) | Rerank p95 climbs to 497 ms at 16 and becomes the bottleneck; below that the embedding API dominates (p95 about 310–340 ms). Only 194 vectors, so ChromaDB at scale is untested |
| Abstain threshold T = **-7** (was -9 in code, 0.5 in CI) | Non-fault tickets refused 88.6% (65.9% at -9); real faults refused 5.3% (45.4% at 0.5) | recall@2 0.934 vs 0.974 at -9; 5/44 non-faults still get a runbook. Chosen with no held-out set |
| Fixed hand-off email when retrieval abstains | No model-written incident notice for a refused ticket | A wrongly refused real fault gets the same email; nothing actually routes it to a human yet |
| Two-stage CI gate: offline on pull requests, live LLM on `main` / weekly | Pull requests need no API key | The offline stage only re-checks the committed report. Last 5-scenario run: faithfulness mean 0.885 (≥0.85), min 0.80 (≥0.75), alignment **0.500 (≥0.50, no margin)**, retrieval 5/5, guardrails 5/5; predates the judge-input change |
| LLM judge as a gate (scenarios grown 5 → 44, 3 runs) | Run means 0.896 / 0.869 / 0.877 expose the noise | 12/44 pass/fail verdicts flip between runs; a single run is not a reliable gate |
| Deterministic rules beside the judge | Free and repeatable; catches wrong hand-off, interval and line-type text | Written from the same emails, not in CI, and wording matches misfire on negations ("not confirmed") |

## 2. Small vs large model

20 non-abstain scenarios, one call at a time, identical retrieved context, 2026-11-30. Cost uses list prices in DeepEval 4.2.8's model table. `gpt-6-sol` drafted with `reasoning_effort="none"` (required for tool calls on Chat Completions); judging used its default.

| Task | Model | Latency p50 / max (s) | Tokens in / out | USD per 1,000 calls | Quality signal |
|---|---|---|---|---|---|
| Draft | gpt-4o-mini | **3.64** / 6.65 | 1144 / 266 | **0.33** | 19/20 emails word an action as done (rule hit) |
| Draft | gpt-6-sol | 4.44 / 5.35 | 1216 / 518 | 7.61 (23×) | Flagged emails say actions are unconfirmed (rule false positives); 1 wrong update interval found by hand check |
| Judge | gpt-4o-mini | **12.45** / 16.91 | not recorded | **0.91** | 14/20 pass, mean 0.884 |
| Judge | gpt-6-sol | 13.14 / 106.37 | not recorded | 18.31 (20×) | 20/20 pass, mean 1.000 |

Both judges scored the same `gpt-4o-mini` drafts. In a separate 18-email, 3-repeat test, `gpt-6-sol` misread less but never caught a reversed routing action. Current choice: keep `gpt-4o-mini` for both; first test a prompt rule against unconfirmed actions before paying for a larger drafter.

## 3. The remaining 14%: golden-set top-1 misses

hit@1 is 30/35 = **0.857** at T = -7 (hit@2 1.000, 9/10 negatives refused). All 5 misses (14.3%) have the correct runbook at rank 2.

| Case | Expected → ranked first | Rank of correct file: dense / BM25 / fused | Fixed if negated sentences are hidden from the reranker | Likely cause |
|---|---|---|---|---|
| pos-04 | metro cut → long-haul cut | 1 / 2 / 1 | Yes | Long-haul runbook's "not metro" lines match a metro query |
| pos-11 | route leak → session flap | 1 / 4 / 2 | Yes | Flap runbook's "not a leak or hijack" lines match hijack wording |
| pos-17 | volumetric DDoS → app-layer attack | 2 / 2 / 2 | Yes | App-layer runbook's "not volumetric" lines match |
| pos-10 | route leak → session flap | 2 / 5 / 2 | No | Query itself negates the wrong class ("not a single-session flap"); inferred, not isolated |
| pos-12 | route leak → session flap | 3 / 2 / 3 | No | Same pattern ("not a simple neighbor bounce"); inferred, not isolated |

Hiding negated sentences is a diagnostic, not a fix: it repairs these 3 but breaks 2 others (31/35 overall). Next candidates: store "out of scope" text as separate metadata, or add hard negatives for these runbook pairs, then test on new queries.
