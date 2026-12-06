"""Re-score the human-review emails with and without telemetry in the faithfulness judge.

Same saved emails, same judge; only `retrieval_context` differs. Each arm is repeated
to separate the input change from judge noise.

    python -m evals.rejudge
"""

import json
import os
import statistics
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

from deepeval.metrics import FaithfulnessMetric  # noqa: E402
from deepeval.test_case import LLMTestCase  # noqa: E402
from evals.faithfulness_eval import THRESHOLD  # noqa: E402
from src.rag.hybrid import get_bm25  # noqa: E402
from src.telemetry_db import get_circuit_details  # noqa: E402

RESULTS = Path("evals/stability_results.json")
SCENARIOS = Path("evals/stability_scenarios.jsonl")
KEY = Path("evals/human_review/judge_key.json")
OUT = Path("evals/human_review/rejudge_results_gpt6sol.json")
JUDGE_MODEL = "gpt-6-sol"
ARMS = ("sop_only", "sop_and_telemetry")
REPEATS = 3
NO_SOP = (
    "NO MATCHING SOP. Do not invent mitigation from a runbook. "
    "Escalate to a human operator. Use the SLA update window only."
)


def main():
    report = json.loads(RESULTS.read_text())
    emails = {r["id"]: r for r in report["runs"][0]}
    scenarios = {s["id"]: s for s in map(json.loads, SCENARIOS.read_text().splitlines())}
    parents = {r["source_file"]: r["parent_text"].strip() for r in get_bm25()[1]}
    cases = json.loads(KEY.read_text())["cases"]

    inputs = {}
    for case, meta in cases.items():
        result, row = emails[meta["id"]], scenarios[meta["id"]]
        circuit = get_circuit_details(row["circuit_id"])
        assert circuit is not None, row["circuit_id"]
        # CE scores were not saved, so the citation header omits them.
        blocks = [f"--- CITATION: [{n}] ---\n{parents[n]}\n" for n in result["cited_files"]]
        sop = "\n".join(blocks) or NO_SOP
        incident = f"INC-EVAL-{row['id'].upper()}"
        telemetry = (
            f"Incident ID: {incident}. Circuit ID: {row['circuit_id']}. "
            f"Client: {circuit['client_name']}. Client Tier: {circuit['client_tier']}. "
            f"Contracted SLA Hours: {circuit['contracted_sla_hours']}. "
            f"Route: {circuit['origin_location']} -> {circuit['dest_location']}. "
            f"Alarm: {row['alarm_type']}. Symptom: {row['raw_symptom']}. "
            f"Detected At: {report['measured_at']}."
        )
        query = f"{row['alarm_type']}: {row['raw_symptom']} on circuit {row['circuit_id']}"
        inputs[case] = (query, result["email"], {"sop_only": [sop], "sop_and_telemetry": [sop, telemetry]})

    def judge(job):
        case, arm, _ = job
        query, email, context = inputs[case]
        metric = FaithfulnessMetric(threshold=THRESHOLD, model=JUDGE_MODEL, async_mode=False)
        metric.measure(
            LLMTestCase(input=query, actual_output=email, retrieval_context=context[arm]),
            _show_indicator=False,
        )
        return {"score": round(float(metric.score), 3), "reason": metric.reason}

    jobs = [(c, a, n) for c in inputs for a in ARMS for n in range(REPEATS)]
    with ThreadPoolExecutor(max_workers=6) as pool:
        outputs = list(pool.map(judge, jobs))

    out: dict = {"judge_model": JUDGE_MODEL, "threshold": THRESHOLD, "cases": {}}
    for (case, arm, _), result in zip(jobs, outputs, strict=True):
        out["cases"].setdefault(case, {a: [] for a in ARMS})[arm].append(result)
    OUT.write_text(json.dumps(out, indent=2) + "\n")

    print("case  sop_only            sop_and_telemetry")
    for case, arms in out["cases"].items():
        print(case, "  ".join(str([r["score"] for r in arms[a]]) for a in ARMS))
    for arm in ARMS:
        runs = [[v[arm][n]["score"] for v in out["cases"].values()] for n in range(REPEATS)]
        fails = [sum(s < THRESHOLD for s in run) for run in runs]
        print(f"{arm}: fails per repeat {fails}, means {[round(statistics.mean(r), 3) for r in runs]}")


if __name__ == "__main__":
    main()
