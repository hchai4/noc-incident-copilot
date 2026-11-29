"""Offline tests for the stress / stability eval tooling (no LLM, no network, no index)."""

import json
import sys
from types import SimpleNamespace

from evals import gen_alarms
from evals.stats_utils import aggregate_runs, latency_summary, percentile


def test_percentile_interpolates():
    xs = list(range(1, 101))
    assert percentile(xs, 50) == 50.5
    assert percentile(xs, 95) == 95.05
    assert percentile([7], 99) == 7
    assert percentile([], 95) == 0.0
    assert latency_summary([10, 20, 30])["p50"] == 20


def test_stress_dataset_shape_and_determinism():
    a = gen_alarms.generate_stress()
    b = gen_alarms.generate_stress()
    assert a == b
    assert len(a) == 500
    assert len({r["query"] for r in a}) == 500
    assert sum(r["expect_abstain"] for r in a) == 50
    positives = {r["expected_sop"] for r in a if not r["expect_abstain"]}
    assert positives == set(gen_alarms.SOPS)


def test_committed_files_match_generator():
    root = gen_alarms.Path(gen_alarms.__file__).parent
    stress = [json.loads(line) for line in (root / "stress_alarms_500.jsonl").read_text().splitlines()]
    assert [r["query"] for r in stress] == [r["query"] for r in gen_alarms.generate_stress()]
    scen = [json.loads(line) for line in (root / "faithfulness_scenarios_46.jsonl").read_text().splitlines()]
    assert len(scen) == 46
    assert sum(r["expect_abstain"] for r in scen) == 6


def _res(sid, faith, cited="a.md", ok=True):
    return {
        "id": sid,
        "faithfulness": faith,
        "hallucination": 0.5,
        "retrieval_correct": ok,
        "tenant_isolation_passed": True,
        "sla_compliance_passed": True,
        "cited_files": [cited],
    }


def test_aggregate_flags_flaky_and_run_spread():
    runs = [
        [_res("s1", 0.9), _res("s2", 1.0)],
        [_res("s1", 0.9), _res("s2", 0.6)],
        [_res("s1", 0.95), _res("s2", 0.9, cited="b.md")],
    ]
    agg = aggregate_runs(runs, threshold=0.85, flaky_range=0.2)
    assert agg["overall"]["flaky_scenarios"] == ["s2"]
    assert agg["overall"]["retrieval_inconsistent"] == ["s2"]
    assert agg["overall"]["scenario_pass_all_runs"] == 1
    assert [r["faithfulness_mean"] for r in agg["per_run"]] == [0.95, 0.75, 0.925]
    assert agg["overall"]["faithfulness_run_means"]["range"] == 0.2


class _FakeMetric:
    def __init__(self, **kw):
        pass

    def measure(self, case):
        self.score = 0.9
        self.reason = "ok"


def test_evaluate_scenario_result_shape(monkeypatch):
    import evals.faithfulness_eval as fe

    monkeypatch.setattr(fe, "FaithfulnessMetric", _FakeMetric)
    monkeypatch.setattr(fe, "HallucinationMetric", _FakeMetric)
    draft = SimpleNamespace(notification_email_body="body", next_update_window_minutes=60)
    circuit = {
        "client_name": "C",
        "client_tier": "Tier-1",
        "contracted_sla_hours": 4,
        "origin_location": "A",
        "dest_location": "B",
    }
    agent = SimpleNamespace(
        process_alarm=lambda alarm: (
            draft,
            circuit,
            "--- CITATION: [sop_x.md] (CE: 1.00) ---\ntext",
            {"tenant_isolation_passed": True, "sla_compliance_passed": True},
        )
    )
    row = {
        "id": "s1",
        "circuit_id": "X",
        "alarm_type": "T",
        "raw_symptom": "sym",
        "expected_sop": "sop_x.md",
        "expect_abstain": False,
    }
    out = fe.evaluate_scenario(agent, row, "2026-01-01T00:00:00+00:00")
    assert out["retrieval_correct"] is True
    assert out["cited_files"] == ["sop_x.md"]
    assert out["faithfulness"] == 0.9 and out["hallucination"] == 0.9
    assert set(out) >= {"faithfulness_reason", "hallucination_reason", "next_update_window_minutes"}


def test_stability_run_end_to_end_with_fakes(monkeypatch, tmp_path):
    import evals.faithfulness_eval as fe
    import evals.faithfulness_stability as st
    import src.agent.incident_agent as ia

    calls = {"n": 0}

    def fake_eval(agent, row, measured_at):
        calls["n"] += 1
        if row["id"] == "s02" and calls["n"] == 5:  # one transient failure
            raise RuntimeError("boom")
        return _res(row["id"], 0.9)

    monkeypatch.setattr(fe, "evaluate_scenario", fake_eval)
    monkeypatch.setattr(ia, "IncidentAgent", lambda **kw: object())
    out = tmp_path / "out.json"
    monkeypatch.setattr(
        sys, "argv", ["x", "--out", str(out), "--runs", "2", "--limit", "3", "--workers", "1"]
    )
    assert st.main() == 1  # the injected error trips the default --max-errors 0 gate
    report = json.loads(out.read_text())
    assert len(report["errors"]) == 1 and report["errors"][0]["id"] == "s02"
    assert report["runs"] == 2 and len(report["per_run"]) == 2
