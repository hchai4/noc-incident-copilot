from evals.rule_checks import cadence, check, completed_actions, handoff, line_type
from src.agent.incident_agent import HUMAN_HANDOFF_EMAIL

SOP = "Progress Status Updates: Every 45 minutes until restored."


def test_cadence_must_match_runbook():
    assert cadence("Updates every 45 minutes.", SOP) is None
    assert cadence("Next update in 45 minutes.", SOP) is None
    assert cadence("Updates every 60 minutes.", SOP) is not None
    assert cadence("Updates will follow.", SOP) is not None


def test_cadence_is_capped_by_sla():
    slow = "Progress Status Updates: Every 90 minutes until restored."
    assert cadence("Updates every 60 minutes.", slow, sla_hours=1) is None


def test_completed_actions_flags_done_wording_only():
    done = "**Technical Actions Taken by NOC:**\n- Moved clients and opened a ticket.\n**Next Scheduled**"
    assert completed_actions(done) == "reports actions as done: moved, opened"
    pending = "**Technical Actions Taken by NOC:**\n- Initiated resignal.\n- Monitoring the port.\n**Next Scheduled**"
    assert completed_actions(pending) is None


def test_completed_actions_reads_heading_without_colon():
    email = "## Technical Actions Taken by NOC\n- Bounced the circuit.\n## Next Scheduled Communication Time"
    assert completed_actions(email) == "reports actions as done: bounced"


def test_handoff_requires_template():
    assert handoff(HUMAN_HANDOFF_EMAIL) is None
    assert handoff("# Incident Notification") is not None


def test_line_type_contradiction():
    symptom = "Total loss of light on the downtown metro ring"
    assert line_type("Confirmed LOS on the long-haul line system.", symptom) is not None
    assert line_type("Loss of light on the metro ring.", symptom) is None
    assert line_type("Long-haul span is down.", "fiber break at KM 34") is None


def test_check_uses_only_handoff_rule_without_runbook():
    findings = check("Escalated.", [], "invoice request")
    assert [f["rule"] for f in findings] == ["handoff"]
