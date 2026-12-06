"""Generate a labelled set of synthetic alarm tickets for the retrieval stress test.

456 positives (24 per incident SOP) plus 44 negatives = 500. The label is the SOP
the generator was asked to write for, so labels are synthetic and not human-audited.
The SLA communication policy is excluded: it is not an alarm.

    python -m evals.generate_tickets
"""

import json
import random
from pathlib import Path

import instructor
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel

load_dotenv()

RUNBOOKS = Path("data/noc_runbooks")
OUT = Path("evals/tickets_500.jsonl")
MODEL = "gpt-4o-mini"
PER_SOP = 24
NEGATIVES = 44
SEED = 7

STYLES = {
    "syslog": "terse machine syslog or SNMP trap with device names, interface ids and counters",
    "noc_note": "a hurried NOC engineer's shift note with abbreviations",
    "customer": "a customer's plain-language complaint that describes effects, with little jargon",
    "noisy": "a monitoring alert padded with unrelated metadata, with one or two typos",
}


class Tickets(BaseModel):
    tickets: list[str]


def scope(text: str) -> str:
    body = text.split("1. Scope & Symptoms", 1)[-1].split("2. ", 1)[0]
    return f"{text.splitlines()[0]} :: {' '.join(body.split())}"


def ask(client, prompt: str, n: int) -> list[str]:
    out = client.chat.completions.create(
        model=MODEL,
        response_model=Tickets,
        temperature=1.0,
        max_retries=3,
        messages=[{"role": "user", "content": prompt}],
    )
    return [" ".join(t.split()) for t in out.tickets][:n]


def main():
    client = instructor.from_openai(OpenAI())
    sops = {
        p.name: p.read_text()
        for p in sorted(RUNBOOKS.glob("*.md"))
        if p.name != "sop_sla_communication_policy.md"
    }
    catalog = "\n".join(f"- {scope(t)}" for t in sops.values())
    rows: list[dict] = []
    seen: set[str] = set()

    def collect(expected, style, prompt, want):
        got = 0
        for _ in range(4):
            for text in ask(client, prompt, want - got):
                if text.lower() not in seen:
                    seen.add(text.lower())
                    rows.append(
                        {
                            "query": text,
                            "expected_sop": expected,
                            "style": style,
                            "negative": expected is None,
                        }
                    )
                    got += 1
            if got >= want:
                return
        print(f"warning: only {got}/{want} for {expected} {style}")

    per_style = PER_SOP // len(STYLES)
    for name, text in sops.items():
        for style, desc in STYLES.items():
            prompt = (
                f"Write {per_style} different incoming network operations tickets, each written as {desc}.\n"
                f"Every ticket must describe a live fault that this runbook, and no other in the catalog, "
                f"should handle:\n\n{text}\n\nCatalog of all runbooks (stay clearly distinct from the "
                f"others):\n{catalog}\n\nRules: one ticket is 1-2 sentences. Do not name the runbook or "
                "its SOP number. Paraphrase: do not copy any phrase of four or more words from the runbook. "
                "Vary sites, devices, numbers and wording."
            )
            collect(name, style, prompt, per_style)
        print(f"{name}: {len(rows)} total")

    base = NEGATIVES // len(STYLES)
    for style, desc in STYLES.items():
        prompt = (
            f"Write {base} different messages that arrive in a NOC ticket queue but are NOT network or "
            f"facility faults (billing, quotes, access requests, thanks, documentation, HR, "
            f"all-green status checks, closed incidents). Style: {desc}. 1-2 sentences each. "
            f"No runbook in this catalog should apply:\n{catalog}"
        )
        collect(None, style, prompt, base)

    random.Random(SEED).shuffle(rows)
    for i, row in enumerate(rows, 1):
        row["id"] = f"t-{i:03d}"
    OUT.write_text("".join(json.dumps(r) + "\n" for r in rows))
    neg = sum(r["negative"] for r in rows)
    print(f"wrote {OUT}: {len(rows)} tickets, {len(rows) - neg} positive, {neg} negative")


if __name__ == "__main__":
    main()
