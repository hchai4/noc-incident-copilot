"""Pure-Python helpers shared by the stress and stability evals (no LLM / no network)."""

import statistics
from collections.abc import Sequence
from typing import Any


def percentile(values: Sequence[float], q: float) -> float:
    """Linear-interpolated percentile, q in [0, 100]. Empty input -> 0.0."""
    if not values:
        return 0.0
    xs = sorted(values)
    if len(xs) == 1:
        return float(xs[0])
    pos = (len(xs) - 1) * q / 100.0
    lo = int(pos)
    hi = min(lo + 1, len(xs) - 1)
    return float(xs[lo] + (xs[hi] - xs[lo]) * (pos - lo))


def latency_summary(ms: Sequence[float]) -> dict[str, float]:
    if not ms:
        return {"n": 0, "mean": 0.0, "p50": 0.0, "p95": 0.0, "p99": 0.0, "max": 0.0}
    return {
        "n": len(ms),
        "mean": round(statistics.mean(ms), 2),
        "p50": round(percentile(ms, 50), 2),
        "p95": round(percentile(ms, 95), 2),
        "p99": round(percentile(ms, 99), 2),
        "max": round(max(ms), 2),
    }


def _stdev(xs: Sequence[float]) -> float:
    return round(statistics.stdev(xs), 4) if len(xs) > 1 else 0.0


def _spread(xs: Sequence[float]) -> dict[str, float]:
    return {
        "mean": round(statistics.mean(xs), 4),
        "std": _stdev(xs),
        "min": round(min(xs), 4),
        "max": round(max(xs), 4),
        "range": round(max(xs) - min(xs), 4),
    }


def aggregate_runs(
    runs: Sequence[Sequence[dict[str, Any]]],
    threshold: float = 0.85,
    flaky_range: float = 0.2,
) -> dict[str, Any]:
    """Aggregate N repeated end-to-end runs of the same scenarios.

    Each run is a list of per-scenario result dicts with keys: id, faithfulness,
    hallucination, retrieval_correct, tenant_isolation_passed, sla_compliance_passed,
    cited_files. A scenario is "flaky" when its faithfulness range across runs
    is >= flaky_range.
    """
    per_run = []
    for i, run in enumerate(runs, start=1):
        faith = [r["faithfulness"] for r in run]
        hall = [r["hallucination"] for r in run]
        per_run.append(
            {
                "run": i,
                "scenarios": len(run),
                "faithfulness_mean": round(statistics.mean(faith), 4) if faith else 0.0,
                "hallucination_mean": round(statistics.mean(hall), 4) if hall else 0.0,
                "faithfulness_pass_rate": round(sum(f >= threshold for f in faith) / len(faith), 4)
                if faith
                else 0.0,
                "retrieval_correct": sum(bool(r["retrieval_correct"]) for r in run),
                "guardrails_passed": sum(
                    bool(r["tenant_isolation_passed"] and r["sla_compliance_passed"]) for r in run
                ),
            }
        )

    by_id: dict[str, list[dict[str, Any]]] = {}
    for run in runs:
        for r in run:
            by_id.setdefault(r["id"], []).append(r)

    scenarios = []
    for sid, rows in by_id.items():
        faith = [r["faithfulness"] for r in rows]
        hall = [r["hallucination"] for r in rows]
        first_cited = {(r["cited_files"][0] if r["cited_files"] else None) for r in rows}
        scenarios.append(
            {
                "id": sid,
                "runs": len(rows),
                "faithfulness": _spread(faith),
                "hallucination": _spread(hall),
                "faithfulness_values": faith,
                "pass_all_runs": all(f >= threshold for f in faith),
                "flaky": (max(faith) - min(faith)) >= flaky_range,
                "retrieval_consistent": len(first_cited) == 1,
            }
        )

    faith_means = [r["faithfulness_mean"] for r in per_run]
    hall_means = [r["hallucination_mean"] for r in per_run]
    return {
        "threshold": threshold,
        "flaky_range": flaky_range,
        "per_run": per_run,
        "overall": {
            "faithfulness_run_means": _spread(faith_means) if faith_means else {},
            "hallucination_run_means": _spread(hall_means) if hall_means else {},
            "scenario_pass_all_runs": sum(s["pass_all_runs"] for s in scenarios),
            "scenario_count": len(scenarios),
            "flaky_scenarios": [s["id"] for s in scenarios if s["flaky"]],
            "retrieval_inconsistent": [s["id"] for s in scenarios if not s["retrieval_consistent"]],
        },
        "scenarios": scenarios,
    }
