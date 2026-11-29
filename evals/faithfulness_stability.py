"""Extended end-to-end LLM-as-a-judge eval: 46 scenarios x N repeated runs.

    uv run python -m src.telemetry_db && uv run python -m src.rag.indexer      # once
    RETRIEVAL_ABSTAIN_THRESHOLD=0.5 PYTHONPATH=. uv run python evals/faithfulness_stability.py

Each run executes every scenario through the whole pipeline (retrieval -> gpt-4o-mini draft ->
guardrails) and scores the email with DeepEval Faithfulness + HallucinationMetric (judge
gpt-4o-mini), exactly like evals/faithfulness_eval.py. Repeating the run measures how much the
scores move on their own: run-to-run spread of the mean, per-scenario range, and "flaky" scenarios.

Writes evals/faithfulness_stability_results.json. It never touches faithfulness_results.json,
which the Streamlit console and the CI gate read.
Cost: runs x scenarios x (1 draft + ~2 judge metrics) gpt-4o-mini calls (46 x 3 = 138 pipelines).
"""

import argparse
import datetime
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evals.stats_utils import aggregate_runs

SCENARIOS = Path("evals/faithfulness_scenarios_46.jsonl")
OUT = Path("evals/faithfulness_stability_results.json")


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--scenarios", type=Path, default=SCENARIOS)
    p.add_argument("--out", type=Path, default=OUT)
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--workers", type=int, default=4, help="parallel scenarios; use 1 if you hit rate limits")
    p.add_argument("--limit", type=int, default=0, help="only the first N scenarios (smoke test)")
    p.add_argument("--threshold", type=float, default=0.85)
    p.add_argument(
        "--flaky-range",
        type=float,
        default=0.2,
        help="faithfulness range across runs that marks a scenario flaky",
    )
    p.add_argument(
        "--min-faith-mean",
        type=float,
        default=None,
        help="gate: every run's faithfulness mean must be >= this",
    )
    p.add_argument(
        "--max-run-range", type=float, default=None, help="gate: max-min of the run means must be <= this"
    )
    p.add_argument("--max-errors", type=int, default=0, help="gate: tolerated failed scenario executions")
    args = p.parse_args()

    from evals.faithfulness_eval import JUDGE_MODEL, evaluate_scenario
    from src.agent.incident_agent import IncidentAgent
    from src.rag.rerank import ABSTAIN_THRESHOLD

    rows = [json.loads(line) for line in args.scenarios.read_text().splitlines() if line.strip()]
    if args.limit:
        rows = rows[: args.limit]
    agent = IncidentAgent(model_name="gpt-4o-mini")
    measured_at = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")

    def work(task):
        run_no, row = task
        try:
            res = evaluate_scenario(agent, row, measured_at)
            print(
                f"run{run_no} {row['id']:4} faith={res['faithfulness']:.2f} halluc={res['hallucination']:.2f}",
                flush=True,
            )
            return run_no, res, None
        except Exception as exc:  # one bad API call must not discard the other runs
            print(f"run{run_no} {row['id']:4} ERROR {type(exc).__name__}: {exc}", flush=True)
            return run_no, None, {"run": run_no, "id": row["id"], "error": f"{type(exc).__name__}: {exc}"}

    tasks = [(r, row) for r in range(1, args.runs + 1) for row in rows]
    with ThreadPoolExecutor(args.workers) as pool:
        outcomes = list(pool.map(work, tasks))

    runs: list[list[dict]] = [[] for _ in range(args.runs)]
    errors = []
    for run_no, res, err in outcomes:
        if res is not None:
            runs[run_no - 1].append(res)
        else:
            errors.append(err)

    report = {
        "measured_at": measured_at,
        "judge_model": JUDGE_MODEL,
        "retrieval_abstain_threshold": ABSTAIN_THRESHOLD,
        "scenario_file": str(args.scenarios),
        "scenario_count": len(rows),
        "runs": args.runs,
        "errors": errors,
        **aggregate_runs([r for r in runs if r], threshold=args.threshold, flaky_range=args.flaky_range),
        "raw_runs": runs,
    }
    args.out.write_text(json.dumps(report, indent=2) + "\n")

    ov = report["overall"]
    fm = ov["faithfulness_run_means"]
    print("\n| Run | Faithfulness mean | Factual alignment mean | Pass rate | Retrieval | Guardrails |")
    print("|---|---|---|---|---|---|")
    for r in report["per_run"]:
        print(
            f"| {r['run']} | {r['faithfulness_mean']:.3f} | {r['hallucination_mean']:.3f} | "
            f"{r['faithfulness_pass_rate']:.0%} | {r['retrieval_correct']}/{r['scenarios']} | {r['guardrails_passed']}/{r['scenarios']} |"
        )
    print(f"\nfaithfulness across runs: mean={fm.get('mean')} std={fm.get('std')} range={fm.get('range')}")
    print(f"scenarios passing in every run: {ov['scenario_pass_all_runs']}/{ov['scenario_count']}")
    print(f"flaky (range >= {args.flaky_range}): {ov['flaky_scenarios'] or 'none'}")
    print(f"errors: {len(errors)}   wrote {args.out}")

    failed = False
    if len(errors) > args.max_errors:
        print(f"::error::{len(errors)} scenario executions failed (allowed {args.max_errors})")
        failed = True
    if args.min_faith_mean is not None:
        low = [r["run"] for r in report["per_run"] if r["faithfulness_mean"] < args.min_faith_mean]
        if low:
            print(f"::error::faithfulness mean below {args.min_faith_mean} in run(s) {low}")
            failed = True
    if args.max_run_range is not None and fm and fm["range"] > args.max_run_range:
        print(f"::error::faithfulness run-to-run range {fm['range']} exceeds {args.max_run_range}")
        failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
