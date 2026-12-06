"""Compare a small and a large model on drafting and judging: latency, tokens, cost.

Calls run one at a time and alternate between models. Retrieval is done once per
scenario and shared, so drafting latency is the model call alone. Costs use the
list prices in DeepEval's model table.

    python -m evals.model_benchmark
"""

import datetime
import json
import os
import statistics
import time
from pathlib import Path

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

import instructor  # noqa: E402
from deepeval.metrics import FaithfulnessMetric  # noqa: E402
from deepeval.models.llms.constants import OPENAI_MODELS_DATA  # noqa: E402
from deepeval.test_case import LLMTestCase  # noqa: E402
from dotenv import load_dotenv  # noqa: E402
from evals.rule_checks import check  # noqa: E402
from openai import OpenAI  # noqa: E402
from src.agent import incident_agent  # noqa: E402
from src.rag.retriever import retrieve_sop_context  # noqa: E402
from src.schemas import AlarmPayload  # noqa: E402

load_dotenv()

SCENARIOS = Path("evals/stability_scenarios.jsonl")
OUT = Path("evals/model_benchmark_results.json")
MODELS = ("gpt-4o-mini", "gpt-6-sol")
SAMPLES = 20


class Recorder:
    """Stands in for the instructor client and records each call."""

    def __init__(self, model):
        self.client = instructor.from_openai(OpenAI())
        self.temperature_ok = OPENAI_MODELS_DATA.get(model).supports_temperature
        self.calls: list[dict] = []
        self.chat = type("Chat", (), {"completions": self})()

    def create(self, **kwargs):
        if not self.temperature_ok:
            kwargs.pop("temperature", None)
            # Chat Completions rejects function tools while reasoning is on.
            kwargs["reasoning_effort"] = "none"
        start = time.perf_counter()
        result, raw = self.client.chat.completions.create_with_completion(**kwargs)
        usage = raw.usage
        self.calls.append(
            {
                "seconds": time.perf_counter() - start,
                "input_tokens": usage.prompt_tokens,
                "output_tokens": usage.completion_tokens,
            }
        )
        return result


def summarise(rows):
    seconds = sorted(r["seconds"] for r in rows)
    return {
        "n": len(rows),
        "latency_p50_s": round(statistics.median(seconds), 2),
        "latency_max_s": round(seconds[-1], 2),
        "cost_per_1000_usd": round(statistics.mean(r["cost_usd"] for r in rows) * 1000, 3),
    }


def main():
    rows = [json.loads(line) for line in SCENARIOS.read_text().splitlines() if line.strip()]
    rows = [r for r in rows if not r["expect_abstain"]][:SAMPLES]
    now = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")
    cached = {}
    for r in rows:
        query = f"{r['alarm_type']}: {r['raw_symptom']}"
        cached[query] = retrieve_sop_context(query, k=2)
    incident_agent.retrieve_sop_context = lambda query, k=2: cached[query]

    clients = {m: Recorder(m) for m in MODELS}
    agents = {m: incident_agent.IncidentAgent(model_name=m, client=clients[m]) for m in MODELS}
    draft: dict[str, list] = {m: [] for m in MODELS}
    judge: dict[str, list] = {m: [] for m in MODELS}

    for row in rows:
        alarm = AlarmPayload(
            incident_id=f"INC-BENCH-{row['id'].upper()}",
            circuit_id=row["circuit_id"],
            alarm_type=row["alarm_type"],
            raw_symptom=row["raw_symptom"],
            detected_at=now,
        )
        emails = {}
        for model in MODELS:
            result, circuit, context, _ = agents[model].process_alarm(alarm)
            call = clients[model].calls[-1]
            price = OPENAI_MODELS_DATA.get(model)
            cost = call["input_tokens"] * price.input_price + call["output_tokens"] * price.output_price
            _, evidence = cached[f"{row['alarm_type']}: {row['raw_symptom']}"]
            findings = check(
                result.notification_email_body,
                [e["source_file"] for e in evidence],
                row["raw_symptom"],
                circuit["contracted_sla_hours"],
            )
            emails[model] = (result.notification_email_body, context, circuit)
            draft[model].append(
                call
                | {
                    "id": row["id"],
                    "cost_usd": cost,
                    "findings": findings,
                    "email": result.notification_email_body,
                }
            )
        # Both judges score the same email (the small model's draft).
        email, context, circuit = emails[MODELS[0]]
        telemetry = (
            f"Incident ID: {alarm.incident_id}. Circuit ID: {alarm.circuit_id}. "
            f"Client: {circuit['client_name']}. Client Tier: {circuit['client_tier']}. "
            f"Contracted SLA Hours: {circuit['contracted_sla_hours']}. "
            f"Route: {circuit['origin_location']} -> {circuit['dest_location']}. "
            f"Alarm: {alarm.alarm_type}. Symptom: {alarm.raw_symptom}. Detected At: {now}."
        )
        case = LLMTestCase(
            input=f"{alarm.alarm_type}: {alarm.raw_symptom}",
            actual_output=email,
            retrieval_context=[context, telemetry],
        )
        for model in MODELS:
            metric = FaithfulnessMetric(threshold=0.85, model=model, async_mode=False)
            start = time.perf_counter()
            metric.measure(case, _show_indicator=False)
            judge[model].append(
                {
                    "id": row["id"],
                    "seconds": time.perf_counter() - start,
                    "cost_usd": metric.evaluation_cost,
                    "score": metric.score,
                }
            )
        print(row["id"], flush=True)

    report = {"measured_at": now, "summary": {}, "draft": draft, "judge": judge}
    for model in MODELS:
        d = summarise(draft[model])
        d["input_tokens_mean"] = round(statistics.mean(r["input_tokens"] for r in draft[model]))
        d["output_tokens_mean"] = round(statistics.mean(r["output_tokens"] for r in draft[model]))
        d["emails_with_rule_fail"] = sum(
            any(f["severity"] == "fail" for f in r["findings"]) for r in draft[model]
        )
        d["emails_with_done_wording"] = sum(
            any(f["rule"] == "completed_action" for f in r["findings"]) for r in draft[model]
        )
        j = summarise(judge[model])
        j["passes"] = sum(r["score"] >= 0.85 for r in judge[model])
        j["score_mean"] = round(statistics.mean(r["score"] for r in judge[model]), 3)
        report["summary"][model] = {"draft": d, "judge": j}
    report["total_cost_usd"] = round(
        sum(r["cost_usd"] for t in (draft, judge) for v in t.values() for r in v), 4
    )
    OUT.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report["summary"], indent=2), "\ntotal USD", report["total_cost_usd"])


if __name__ == "__main__":
    main()
