"""End-to-end LLM-as-a-judge eval on 40+ scenarios, repeated to measure stability.

Each run redrafts every scenario and re-judges it, so the spread between runs
includes both generation variance and judge variance. Same metrics, judge model
and threshold as `evals/faithfulness_eval.py`.

    python -m evals.stability_eval
"""

import datetime
import json
import os
import statistics
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

from deepeval.metrics import FaithfulnessMetric, HallucinationMetric  # noqa: E402
from deepeval.test_case import LLMTestCase  # noqa: E402
from evals.faithfulness_eval import CITATION, JUDGE_MODEL, THRESHOLD  # noqa: E402
from sentence_transformers import CrossEncoder  # noqa: E402
from src.agent.guardrails import GuardrailViolation  # noqa: E402
from src.agent.incident_agent import IncidentAgent  # noqa: E402
from src.rag import rerank  # noqa: E402
from src.rag.hybrid import get_bm25  # noqa: E402
from src.rag.rerank import ABSTAIN_THRESHOLD  # noqa: E402
from src.schemas import AlarmPayload  # noqa: E402

SCENARIOS = Path("evals/stability_scenarios.jsonl")
OUT = Path("evals/stability_results.json")
RUNS = 3
WORKERS = 6
ATTEMPTS = 3


def evaluate(agent, row, measured_at):
    alarm = AlarmPayload(
        incident_id=f"INC-EVAL-{row['id'].upper()}",
        circuit_id=row["circuit_id"],
        alarm_type=row["alarm_type"],
        raw_symptom=row["raw_symptom"],
        detected_at=measured_at,
    )
    try:
        draft, circuit, sop_context, guardrails = agent.process_alarm(alarm)
    except GuardrailViolation as exc:
        return {"id": row["id"], "blocked": str(exc)}
    cited = CITATION.findall(sop_context)
    abstained = sop_context.startswith("NO MATCHING SOP")
    telemetry = (
        f"Incident ID: {alarm.incident_id}. Circuit ID: {alarm.circuit_id}. "
        f"Client: {circuit['client_name']}. Client Tier: {circuit['client_tier']}. "
        f"Contracted SLA Hours: {circuit['contracted_sla_hours']}. "
        f"Route: {circuit['origin_location']} -> {circuit['dest_location']}. "
        f"Alarm: {alarm.alarm_type}. Symptom: {alarm.raw_symptom}. Detected At: {alarm.detected_at}."
    )
    case = LLMTestCase(
        input=f"{alarm.alarm_type}: {alarm.raw_symptom} on circuit {alarm.circuit_id}",
        actual_output=draft.notification_email_body,
        # Emails quote the alarm and circuit record, so the judge needs them too.
        retrieval_context=[sop_context, telemetry],
        context=[sop_context, telemetry],
    )
    scores = {}
    for key, cls in (("faithfulness", FaithfulnessMetric), ("alignment", HallucinationMetric)):
        metric = cls(threshold=THRESHOLD, model=JUDGE_MODEL, include_reason=True, async_mode=False)
        metric.measure(case, _show_indicator=False)
        scores[key] = round(float(metric.score), 3)
        scores[f"{key}_reason"] = metric.reason
    return {
        "id": row["id"],
        "blocked": None,
        "expected_sop": row["expected_sop"],
        "cited_files": cited,
        "retrieval_correct": (
            abstained if row["expect_abstain"] else (bool(cited) and cited[0] == row["expected_sop"])
        ),
        "auto_remediated": guardrails["auto_remediated"],
        "email": draft.notification_email_body,
        **scores,
    }


def safe(agent, row, measured_at):
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return evaluate(agent, row, measured_at)
        except Exception as exc:
            if attempt == ATTEMPTS:
                return {"id": row["id"], "error": f"{type(exc).__name__}: {str(exc)[:200]}"}


def scored(results):
    return [r for r in results if "faithfulness" in r]


def summarise(results):
    ok = scored(results)
    return {
        "scored": len(ok),
        "errors": sum("error" in r for r in results),
        "guardrail_blocked": sum(bool(r.get("blocked")) for r in results),
        "faithfulness_mean": round(statistics.mean(r["faithfulness"] for r in ok), 3),
        "faithfulness_min": min(r["faithfulness"] for r in ok),
        "faithfulness_pass": sum(r["faithfulness"] >= THRESHOLD for r in ok),
        "alignment_mean": round(statistics.mean(r["alignment"] for r in ok), 3),
        "alignment_pass": sum(r["alignment"] >= THRESHOLD for r in ok),
        "retrieval_correct": sum(r["retrieval_correct"] for r in ok),
        "sla_auto_remediated": sum(r["auto_remediated"] for r in ok),
    }


def stability(runs, ids):
    per = {}
    for sid in ids:
        rows = [r for run in runs for r in run if r["id"] == sid and "faithfulness" in r]
        if len(rows) < 2:
            continue
        entry = {"runs_scored": len(rows), "retrieval_correct": all(r["retrieval_correct"] for r in rows)}
        for key in ("faithfulness", "alignment"):
            values = [r[key] for r in rows]
            entry[key] = values
            entry[f"{key}_range"] = round(max(values) - min(values), 3)
            entry[f"{key}_flips"] = len({v >= THRESHOLD for v in values}) > 1
        per[sid] = entry
    agg = {"scenarios_compared": len(per)}
    for key in ("faithfulness", "alignment"):
        means = [summarise(run)[f"{key}_mean"] for run in runs]
        agg[key] = {
            "run_means": means,
            "run_mean_stdev": round(statistics.stdev(means), 4),
            "mean_per_scenario_stdev": round(
                statistics.mean(statistics.pstdev(e[key]) for e in per.values()), 4
            ),
            "identical_across_runs": sum(e[f"{key}_range"] == 0 for e in per.values()),
            "pass_fail_flips": sum(e[f"{key}_flips"] for e in per.values()),
            "always_fail": sorted(s for s, e in per.items() if max(e[key]) < THRESHOLD),
        }
    return agg, per


def main():
    rows = [json.loads(line) for line in SCENARIOS.read_text().splitlines() if line.strip()]
    agent = IncidentAgent(model_name="gpt-4o-mini")
    get_bm25()  # load shared models before threads start
    # Concurrent predict() on Apple MPS segfaults, so the reranker is pinned to CPU.
    rerank._MODEL = CrossEncoder(rerank.MODEL_NAME, device="cpu")
    measured_at = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")
    runs = []
    for n in range(1, RUNS + 1):
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            runs.append(list(pool.map(lambda row: safe(agent, row, measured_at), rows)))
        print(f"run {n}: {summarise(runs[-1])}", flush=True)
        agg, per = stability(runs, [r["id"] for r in rows]) if len(runs) > 1 else ({}, {})
        report = {
            "measured_at": measured_at,
            "judge_model": JUDGE_MODEL,
            "threshold": THRESHOLD,
            "retrieval_abstain_threshold": ABSTAIN_THRESHOLD,
            "scenario_count": len(rows),
            "run_summaries": [summarise(r) for r in runs],
            "stability": agg,
            "per_scenario": per,
            "runs": runs,
        }
        OUT.write_text(json.dumps(report, indent=2) + "\n")  # keep partial results
    print(json.dumps(report["stability"], indent=2))
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
