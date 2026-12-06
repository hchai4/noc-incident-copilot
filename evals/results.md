# Retrieval baseline (2026-10-21)

Corpus: 20 SOPs (4 distractors). Retriever: whole-document + alarm aliases, k=2. No hybrid, no rerank.

| Metric | Value |
|---|---|
| hit@1 | | 0.771
| hit@2 | | 0.914
| MRR | | 0.843
| false-positive rate @ 0.65 | | 0.000

Notes: BGP leak query `pos-05` retrieved `sop_bgp_session_flap.md` on 10/20 (score 0.8605). Do not change the indexer until 10/22.

# Header chunks + small-to-big (2026-10-22)
Same golden set. Embed numbered sections; return parent SOP. Aliases kept. No BM25, no rerank.
| Metric | Value |
|---|---|
| hit@1 | | 0.800
| hit@2 | | 0.971
| MRR | | 0.886
| false-positive rate @ 0.65 | | 0.000
Notes: paste the new `misses` list. If hit@1 did not beat 0.771, leave it. 10/23 is hybrid, not a silent revert.

# Hybrid BM25 + RRF (2026-10-23)

Same golden set. Dense header chunks + BM25 on sections/aliases, fused with RRF k=60. No cross-encoder.

| Metric | Value |
|---|---|
| hit@1 | | 0.771
| hit@2 | | 0.971
| MRR | | 0.871
| false-positive rate @ 0.65 | | 0.000

Notes: paste misses. Ranking is RRF; `relevance_score` in evidence is still dense cosine so FP@0.65 stays comparable.

# Cross-encoder rerank + abstain (2026-10-24)

Same golden set. RRF shortlist of 8 files, `ms-marco-MiniLM-L-6-v2` on (query, parent SOP). Evidence score is the CE logit, not dense cosine.

| Setting | hit@1 | hit@2 | MRR | FP |
|---|---|---|---|---|
| Rerank, abstain off (T=-9) | 0.857 | 1.000 | 0.929 | n/a |
| Rerank + abstain (T=0.5) | 0.857 | 0.971 | 0.914 | n/a |

Notes: T=0.5 from pos vs neg CE lists (34 positives ≥ 0.97, one -0.45). T=-9: misses empty; 7/10 negatives already abstain; remaining neg CE -8.66, -8.21, -1.62. T=0.5: all 10 negatives abstain; miss is `pos-12` `sop_bgp_route_leak.md` with empty evidence. Do not compare FP to cosine @ 0.65; an earlier print of 1.000 reused the last positive's evidence and was not ten false positives.


# Faithfulness eval (2026-10-26)

5 scenarios in `evals/faithfulness_scenarios.jsonl`, full agent (retrieval T=0.5 → gpt-4o-mini draft → guardrails).
Judge: DeepEval FaithfulnessMetric + HallucinationMetric on gpt-4o-mini, threshold 0.85. Raw JSON: `evals/faithfulness_results.json`.

| Scenario | Cited SOP | Faithfulness | Factual alignment | Guardrails |
|---|---|---|---|---|
| FIBER_CUT | `sop_fiber_cut_metro.md` | 0.88 | 0.50 | pass |
| BGP_LEAK | `sop_bgp_route_leak.md` | 1.00 | 0.50 | pass |
| POWER_FAIL | `sop_power_outage_datacenter.md` | 0.89 | 1.00 | pass |
| DDOS | `sop_ddos_mitigation.md` | 0.89 | 0.50 | pass |
| INFO | `abstained` | 0.80 | 0.50 | pass |

Summary: faithfulness mean 0.891 / min 0.800; factual alignment mean 0.600 / min 0.500; retrieval correct 5/5; guardrails 5/5.
Notes (judge reasons, from the JSON):
- FIBER_CUT 0.88: email implied updates continue until resolution; SOP only says every 60 minutes.
- POWER_FAIL 0.89: email said 45-minute updates; generator fail-over SOP says 15.
- DDOS 0.89: email repeated the alarm's 65 Gbps as the attack size against the SOP's 50 Gbps threshold.
- INFO 0.80: abstain email asserted "all circuits green"; context only said NO MATCHING SOP, escalate.
- Factual alignment 0.50 rows (fiber, bgp, ddos, abstain) cite omitted SLA / cadence facts, not invented ones. HallucinationMetric penalizes omission; faithfulness is the headline metric.
- Retrieval 5/5 and guardrails 5/5: none of the deviations are retrieval or guardrail failures. No prompt tuning done today.

## 2026-11-29 — Retrieval stress test (500 synthetic tickets)

Command: `python -m evals.stress_retrieval`. Raw JSON: `evals/stress_retrieval_results.json`.
Tickets: `evals/tickets_500.jsonl`, written by gpt-4o-mini (`evals/generate_tickets.py`): 456 positives (24 per incident SOP, 4 styles) and 44 negatives.
Labels are the SOP the generator was asked to write for and were not human-audited.
Machine: Apple M4 Pro, reranker on CPU. Index: 194 vectors over 20 SOPs, so this does not test ChromaDB at scale.

Recall on positives, abstain disabled:

| Stage | recall@1 | recall@2 | recall@8 | MRR@8 |
|---|---|---|---|---|
| Dense (ChromaDB) | 0.897 | 0.971 | 0.996 | 0.941 |
| BM25 | 0.669 | 0.787 | 0.939 | 0.767 |
| RRF fused | 0.851 | 0.956 | 1.000 | 0.915 |
| + MiniLM rerank | 0.923 | 0.978 | 1.000 | 0.956 |

Abstain threshold:

| T | recall@1 | recall@2 | positives abstained | negatives abstained |
|---|---|---|---|---|
| -9.0 (code default) | 0.921 | 0.974 | 0.9% | 65.9% |
| 0.5 (CI live eval) | 0.535 | 0.544 | 45.4% | 100% |

recall@2 by ticket style (no abstain): noc_note 1.000, noisy 1.000, syslog 0.991, customer 0.921.

Latency, 500 requests per level, no errors (ms):

| Concurrency | QPS | total p50 | total p95 | total p99 | embed p95 | Chroma p95 | rerank p95 |
|---|---|---|---|---|---|---|---|
| 1 | 3.0 | 310 | 411 | 913 | 341 | 3.2 | 66 |
| 4 | 12.0 | 318 | 399 | 693 | 311 | 2.7 | 113 |
| 8 | 21.6 | 357 | 491 | 570 | 307 | 4.8 | 183 |
| 16 | 26.3 | 621 | 796 | 874 | 318 | 16.0 | 497 |

Findings:
- T=0.5 was calibrated on the 45-case set and does not carry over: on these tickets it refuses 45% of real faults.
- The OpenAI embedding call dominates latency at low concurrency; CPU reranking is the bottleneck at 16.
- RRF alone ranks worse than dense (recall@1 0.851 vs 0.897); the reranker recovers it.
- 9 of the 10 recall@2 misses (abstain disabled) are customer-style tickets; several read as ambiguous (a dead fibre line with nothing to tell metro from long-haul or CPE), so part of that gap is label noise.

## 2026-11-29 — End-to-end judge stability (44 scenarios x 3 runs)

Command: `python -m evals.stability_eval` (T=0.5, gpt-4o-mini draft and judge, threshold 0.85). Raw JSON: `evals/stability_results.json`.
Scenarios: `evals/stability_scenarios.jsonl` (the original 5 plus 39 hand-written; 19 incident SOPs, 6 expected abstains).
Each run redrafts and re-judges, so spread mixes generation and judge variance.

| Run | Faithfulness mean | min | pass | Alignment mean | pass | Retrieval top-1 | Errors / blocked |
|---|---|---|---|---|---|---|---|
| 1 | 0.876 | 0.375 | 28/44 | 0.625 | 11/44 | 40/44 | 0 / 0 |
| 2 | 0.879 | 0.500 | 30/44 | 0.636 | 12/44 | 40/44 | 0 / 0 |
| 3 | 0.861 | 0.571 | 29/44 | 0.614 | 10/44 | 40/44 | 0 / 0 |

| Stability | Faithfulness | Alignment |
|---|---|---|
| Stdev of the run means | 0.010 | 0.011 |
| Mean per-scenario stdev | 0.057 | 0.048 |
| Identical score in all 3 runs | 11/44 | 35/44 |
| Pass/fail flipped between runs | 20/44 | 9/44 |
| Below threshold in all 3 runs | 6 | 28 |

Findings:
- The mean is stable; per-scenario pass/fail at 0.85 is not (20 of 44 faithfulness verdicts flip).
- Alignment only takes 0.5 or 1.0 here (99 and 33 of 132): there are two context items, so the metric is near-binary. Judge reasons sampled include omissions counted as contradictions.
- Retrieval misses: `ddos-2` and `l7-2` abstained; `bgp-leak-2` and `fiber-metro-2` ranked a neighbouring SOP first.
- No guardrail blocks and no SLA clamps in 132 drafts, so this run does not exercise the guardrails.
- Limitation: circuits were assigned to scenarios by rotation, so some pair a fault with an unsuitable circuit (e.g. `longhaul-2` on a metro circuit), which can lower its score.
- A first attempt with the reranker on Apple MPS segfaulted under 6 threads; the script pins it to CPU.

## 2026-11-30 — Abstain threshold changed to T=-7

Chosen from a sweep on the 2026-11-29 tickets: keep real-fault abstains near 5%, then refuse as many non-faults as possible.
T was picked on all the data below (no held-out set), and there are only 44 synthetic negatives.

| T | synthetic recall@2 | positives abstained | negatives abstained | golden-set positives / negatives abstained |
|---|---|---|---|---|
| -9 | 0.974 | 0.9% | 65.9% | 0/35, 7/10 |
| -8 | 0.961 | 2.2% | 79.5% | 0/35, 9/10 |
| -7 | 0.934 | 5.3% | 88.6% | 0/35, 9/10 |
| -6 | 0.914 | 8.1% | 93.2% | 0/35, 9/10 |
| -5 | 0.895 | 10.1% | 97.7% | 0/35, 9/10 |
| 0.5 (before, CI) | 0.544 | 45.4% | 100% | 1/35, 10/10 |

Verified through the production retrieval path at the new code default: recall@1 0.893, recall@2 0.934, abstains 5.3% / 88.6%.
Golden set: hit@1 0.857, hit@2 1.000, MRR 0.929, 9/10 negatives abstain.

5-scenario eval (`faithfulness_results.json`): faithfulness mean 0.885, alignment 0.500, retrieval 5/5, guardrails 5/5; all gates pass.
Alignment fell from 0.600 because POWER_FAIL scored 0.50 instead of 1.00 with the same cited SOP, and now sits exactly on the CI gate (>= 0.50).

44 scenarios x 3 (before: `stability_results_t0.5.json`, after: `stability_results.json`):

| | T=0.5 | T=-7 |
|---|---|---|
| Faithfulness run means | 0.876 / 0.879 / 0.861 | 0.896 / 0.869 / 0.877 |
| Alignment run means | 0.625 / 0.636 / 0.614 | 0.625 / 0.602 / 0.614 |
| Retrieval top-1 correct | 40/44 | 41/44 |
| Faithfulness pass/fail flips | 20 | 12 |

Retrieval changed for only 3 scenarios: `ddos-2` and `l7-2` now retrieve the right SOP, and `abstain-2` (a quote request) now wrongly retrieves one.
On the other 41, with identical cited SOPs, flips still went from 19 to 12 and mean faithfulness from 0.868 to 0.874.
So the drop in flips is run-to-run noise, not an effect of the threshold, and end-to-end quality shows no measurable change.

## 2026-11-30 — Human review sample and judge input change

18 emails from run 1 of the 44-scenario eval (all 10 faithfulness fails plus 8 random passes), labels in `human_review/scores.csv`.
Most labels are AI pre-labels with partial human review (C04, C07, C16), and the rubric was adjusted after reading the emails (it assumes SOP actions start when a fault is filed). This is not independent human annotation.

Against those labels the judge agreed on 8/18 (kappa 0.00). All 18 labels were "pass" (at most one contradiction per email, so each stayed above 0.85), which forces kappa to 0.

`faithfulness_eval.py`, `stability_eval.py` and `tests/test_rag_evals.py` now give the faithfulness judge the telemetry as well as the SOP.
`rejudge.py` re-scored the same 18 saved emails, 3 times per arm (SOP citation headers rebuilt without CE scores):

| judge input | fails per repeat | mean score | emails whose pass/fail flipped | fail in all 3 | pass in all 3 |
|---|---|---|---|---|---|
| SOP only | 6 / 6 / 7 | 0.869 | 1 | 6 | 11 |
| SOP + telemetry | 7 / 3 / 7 | 0.904 | 9 | 1 (C16) | 8 |

No reliable improvement: fewer consistent fails, but far more unstable verdicts, and fail reasons still misread the emails or the SOPs.
The sample was chosen for failing, so some drop from the original 10 fails is expected from re-scoring alone (SOP only: 6-7).
C16 (metro cut described as long-haul) failed every time with telemetry. The reversed prepend in C04 passed all three times with telemetry.
The CI 5-scenario eval has not been re-run with the new input.

Same 18 emails, same two inputs, judge `gpt-6-sol` (`human_review/rejudge_results_gpt6sol.json`; CI and the eval scripts still use `gpt-4o-mini`):

| judge, input | fails per repeat | mean score | emails whose pass/fail flipped | C16 failed | C04 failed |
|---|---|---|---|---|---|
| gpt-4o-mini, SOP + telemetry | 7 / 3 / 7 | 0.904 | 9 | 3/3 | 0/3 |
| gpt-6-sol, SOP only | 0 / 0 / 0 | 1.000 | 0 | 0/3 | 0/3 |
| gpt-6-sol, SOP + telemetry | 2 / 0 / 1 | 0.986 | 2 (C08, C16) | 2/3 | 0/3 |

`gpt-6-sol` removed the misreadings seen with mini; its five below-1.0 reasons (C08, C16, C18) each point at text that is really in the email.
It catches C16 only when given telemetry, never catches the reversed prepend in C04, and by design of the metric does not penalise unsupported action claims.

## 2026-11-30 — Deterministic rule checks

`python -m evals.rule_checks` (no API calls) on the saved `stability_results.json`, 44 emails per run. Results in `rule_check_results.json`.

| rule | severity | findings per run | note |
|---|---|---|---|
| handoff | fail | 5 / 5 / 5 | all abstain emails; they were generated before the hand-off template existed |
| cadence | fail | 1 / 1 / 1 | run 1 hit is `fiber-metro-2`: the interval differs from the wrongly ranked top runbook, though it matches the right one |
| line_type | fail | 1 / 1 / 1 | run 1 hit is `fiber-metro-2` (metro alarm, long-haul wording) |
| completed_action | warn | 39 / 38 / 38 | fires on all 39 runbook emails in run 1, so it does not separate good from bad |

6/44 emails fail in each run. The reversed prepend in C04 is not covered by any rule.
The rules were written after reading these emails and are not validated on new ones. They are not part of the CI gate.

## 2026-11-30 — Small vs large model, and golden-set miss ablation

`python -m evals.model_benchmark` (20 scenarios, raw JSON `model_benchmark_results.json`, total about USD 0.54). Summary table in `DESIGN.md`.
Rule hits on the `gpt-6-sol` drafts were checked by hand: the flagged action wording is negated ("not confirmed"); of 4 interval hits only `longhaul-1` is a real error.

Golden set ablation (not committed as a script): re-ranking with sentences containing "not"/"never" removed from each runbook fixes pos-04, pos-11 and pos-17, leaves pos-10 and pos-12, and gives hit@1 31/35 (baseline 30/35).
