"""Deterministic checks on drafted emails, for faults the LLM judge misses or misreads.

`fail` findings are wrong whatever the process; `warn` findings depend on it (a
past-tense action is fine if the NOC really has done it). Runs offline on a saved
stability report.

    python -m evals.rule_checks [report.json]
"""

import json
import re
import sys
from collections import Counter
from pathlib import Path

from src.agent.incident_agent import HUMAN_HANDOFF_EMAIL
from src.telemetry_db import get_circuit_details

RESULTS = Path("evals/stability_results.json")
SCENARIOS = Path("evals/stability_scenarios.jsonl")
RUNBOOKS = Path("data/noc_runbooks")
OUT = Path("evals/rule_check_results.json")

SOP_CADENCE = re.compile(r"Progress Status Updates:\s*Every (\d+) minutes", re.IGNORECASE)
EMAIL_CADENCE = re.compile(r"\b(?:every|in|within)\s+(\d+)\s*minutes?\b", re.IGNORECASE)
ACTIONS = re.compile(r"Technical Actions[^\n:]*:?(.*?)(?=Next Scheduled|\Z)", re.IGNORECASE | re.DOTALL)
DONE_VERBS = (
    "analyzed|announced|applied|attempted|bounced|cleared|configured|diverted|implemented|monitored|rolled|activated|checked|confirmed|disabled|dispatched|dropped|enabled|failed|initiated and completed|"
    "inspected|installed|isolated|moved|notified|opened|replaced|rerouted|restored|secured|shifted|"
    "verified"
)
# A verb that opens an action: start of a line or sentence, after "and", or "has been <verb>".
COMPLETED = re.compile(
    rf"(?:^[\s\-*•]*|[.;]\s+|\band\s+|\b(?:has|have) been\s+)({DONE_VERBS})\b",
    re.IGNORECASE | re.MULTILINE,
)
LINE_TYPES = {"metro": re.compile(r"\bmetro\b", re.I), "long-haul": re.compile(r"\blong[- ]haul\b", re.I)}


def cadence(email: str, sop_text: str, sla_hours: int | None = None) -> str | None:
    """The stated update interval must match the top runbook, capped by the SLA."""
    sop = SOP_CADENCE.search(sop_text)
    if not sop:
        return None
    expected = int(sop.group(1))
    if sla_hours:
        expected = min(expected, sla_hours * 60)
    stated = {int(n) for n in EMAIL_CADENCE.findall(email)}
    if not stated:
        return f"no update interval stated; runbook says every {expected} minutes"
    if stated != {expected}:
        return f"states {sorted(stated)} minutes; runbook says every {expected}"
    return None


def completed_actions(email: str) -> str | None:
    section = ACTIONS.search(email)
    if not section:
        return None
    verbs = [v.lower() for v in COMPLETED.findall(section.group(1).replace("**", ""))]
    return f"reports actions as done: {', '.join(verbs)}" if verbs else None


def handoff(email: str) -> str | None:
    """With no matching runbook, only the fixed human hand-off email may be sent."""
    if email.strip() == HUMAN_HANDOFF_EMAIL.strip():
        return None
    return "no runbook matched, but the email is not the human hand-off template"


def line_type(email: str, symptom: str) -> str | None:
    """The email must not name a line type that contradicts the alarm."""
    for own, other in (("metro", "long-haul"), ("long-haul", "metro")):
        if LINE_TYPES[own].search(symptom) and not LINE_TYPES[other].search(symptom):
            if LINE_TYPES[other].search(email):
                return f"alarm says {own}, email says {other}"
    return None


def check(email: str, cited: list[str], symptom: str, sla_hours: int | None = None) -> list[dict]:
    if not cited:
        found = [("handoff", "fail", handoff(email))]
    else:
        sop_text = (RUNBOOKS / cited[0]).read_text()
        found = [
            ("cadence", "fail", cadence(email, sop_text, sla_hours)),
            ("line_type", "fail", line_type(email, symptom)),
            ("completed_action", "warn", completed_actions(email)),
        ]
    return [{"rule": r, "severity": s, "detail": d} for r, s, d in found if d]


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else RESULTS
    report = json.loads(path.read_text())
    scenarios = {s["id"]: s for s in map(json.loads, SCENARIOS.read_text().splitlines())}
    runs, totals = [], []
    for n, run in enumerate(report["runs"], 1):
        rows = [r for r in run if "email" in r]
        found = {}
        for r in rows:
            row = scenarios[r["id"]]
            circuit = get_circuit_details(row["circuit_id"]) or {}
            sla = circuit.get("contracted_sla_hours")
            found[r["id"]] = check(r["email"], r["cited_files"], row["raw_symptom"], sla)
        found = {k: v for k, v in found.items() if v}
        counts = Counter(f["rule"] for v in found.values() for f in v)
        failed = sum(any(f["severity"] == "fail" for f in v) for v in found.values())
        totals.append({"run": n, "emails": len(rows), "emails_failed": failed, "by_rule": dict(counts)})
        runs.append(found)
        print(f"run {n}: {failed}/{len(rows)} emails fail; findings {dict(counts)}")
    OUT.write_text(json.dumps({"source": str(path), "summary": totals, "runs": runs}, indent=2) + "\n")
    for sid, findings in runs[0].items():
        for f in findings:
            if f["severity"] == "fail":
                print(f"  run 1 {sid}: [{f['rule']}] {f['detail']}")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
