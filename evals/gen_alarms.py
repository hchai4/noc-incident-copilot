"""Deterministic synthetic alarm generator for the stress and stability evals.

    python evals/gen_alarms.py            # rewrites both committed files

Outputs
  evals/stress_alarms_500.jsonl           500 tickets (450 positives, 50 negatives) for retrieval_stress.py
  evals/faithfulness_scenarios_46.jsonl   46 clean scenarios (2 per SOP + 6 abstain) for faithfulness_stability.py

Every row carries its ground truth (`expected_sop`, `expect_abstain`). The phrasing is
template-based and independent of evals/golden_set.jsonl, so it is not the set the
retrieval stack was tuned on. Seeds are fixed: re-running reproduces the files byte for byte.
"""

import json
import random
from pathlib import Path

CIRCUITS = ["IEPL-9021-LAX-TYO", "DIA-4410-SFO-JFK", "METRO-3301-ORD-CHI", "IPLC-8812-LON-FRA"]
SITES = ["LAX-ONT-01", "SFO-SJC-02", "ORD-CHI-07", "LON-FRA-03", "TYO-OSA-04", "JFK-EWR-05", "PHX-LAS-06"]
PEER_AS = ["AS64512", "AS65001", "AS64999", "AS65210"]

# sop -> (alarm_type, difficulty, templates). {km} {gbps} {pct} {site} {as} {temp} {ms} {mins} {n}
SOPS: dict[str, tuple[str, str, list[str]]] = {
    "sop_fiber_cut_metro.md": (
        "FIBER_CUT",
        "hard",
        [
            "Loss of signal on metro fiber {site}, OTDR shows a break at {km} km on the local duct",
            "Metro access ring {site} dark, backhoe strike reported by field near km {km}",
            "Complete LOS on city fiber path {site}, conduit damaged by third-party excavation",
            "OTDR reflection event at {km} km on metro cable {site}, splice crew needed",
            "Terrestrial metro duct cut, both fibers of {site} showing LOS",
        ],
    ),
    "sop_fiber_cut_longhaul.md": (
        "FIBER_CUT",
        "hard",
        [
            "Loss of signal on long-haul span {site}, OTDR break at {km} km between regen sites",
            "Intercity DWDM route {site} down, cable cut {km} km from the nearest amplifier hut",
            "Long-haul fiber {site} LOS on all channels, regeneration site reports no light from the east",
            "Backbone cable cut on {site} span, ~{km} km from the terminal, multi-day repair likely",
            "OTDR marker at {km} km on the long-haul route {site}, loss of all wavelengths",
        ],
    ),
    "sop_fiber_planned_maintenance.md": (
        "MAINTENANCE",
        "easy",
        [
            "Planned fiber splice window on {site} per change ticket CHG-{n}, no emergency dispatch",
            "Scheduled optical plant upgrade {site} tonight, customers already notified",
            "Approved maintenance CHG-{n}: reroute of {site} during the window, expected brief LOS",
            "Change window open on {site} for cable re-termination, suppress emergency escalation",
        ],
    ),
    "sop_bgp_route_leak.md": (
        "BGP_LEAK",
        "hard",
        [
            "Unauthorized prefixes announced via {as}, AS-path leak on the border edge",
            "Full-table leak from upstream peer {as}, prefix-filter needed before any session shutdown",
            "We are originating prefixes we do not own, suspected hijack involving {as}",
            "Peer {as} re-announced our more-specifics with a bad AS-path, route leak confirmed",
            "RPKI invalid announcements seen from {as}, leak toward the transit provider",
        ],
    ),
    "sop_bgp_session_flap.md": (
        "BGP_SESSION_FLAP",
        "hard",
        [
            "BGP neighbor {as} oscillating between Idle and Established, no prefix changes",
            "Single BGP session flap with BFD timeout to {as}, no leak, prefixes stable",
            "Neighbor {as} hold timer expired {n} times in 10 minutes, session keeps resetting",
            "BGP peer {as} flapping on edge router, routing table size unchanged",
        ],
    ),
    "sop_ddos_mitigation.md": (
        "DDOS",
        "hard",
        [
            "Volumetric SYN flood at {gbps} Gbps saturating the ingress link, divert to scrubbing",
            "DNS amplification traffic over {gbps} Gbps toward the client subnet, consider RTBH",
            "Botnet saturating the edge peering link, ingress {gbps} Gbps bits per second",
            "UDP flood {gbps} Gbps hitting the customer /24, link utilization at {pct} percent",
        ],
    ),
    "sop_application_layer_attack.md": (
        "APP_ATTACK",
        "hard",
        [
            "HTTP request flood against a single URL, edge link not saturated, {n}k rps",
            "Credential stuffing and slowloris against the login endpoint, WAF challenge recommended",
            "Layer 7 attack on the customer API, bandwidth normal, origin CPU at {pct} percent",
            "Low-and-slow HTTP attack, connection table exhaustion, do not blackhole the prefix",
        ],
    ),
    "sop_power_outage_datacenter.md": (
        "POWER_FAIL",
        "hard",
        [
            "Commercial utility grid failure, ATS transferred to generator, UPS on battery",
            "Municipal transformer down at the data hall, generator started and load transferred",
            "Mains power lost at {site} facility, automatic transfer switch engaged",
            "Utility outage at the colo, diesel running, {mins} minutes of battery margin",
        ],
    ),
    "sop_generator_fail_over.md": (
        "GENERATOR_FAIL",
        "hard",
        [
            "Diesel generator failed to start after utility loss, UPS has {mins} minutes remaining",
            "ATS transfer failed, generator will not crank, battery runtime {mins} minutes",
            "Utility lost and generator fail-to-start alarm at {site}, load at risk",
            "Standby generator tripped on overspeed after transfer, UPS draining",
        ],
    ),
    "sop_cooling_failure.md": (
        "COOLING_FAIL",
        "easy",
        [
            "CRAC unit down, hot aisle at {temp} C, power and optics still up",
            "Cooling failure in the data hall, inlet temperature {temp} C and rising",
            "Chiller fault at {site}, rack inlet {temp} C, thermal shutdown risk",
            "HVAC outage in the equipment room, temperature alarms on {n} racks",
        ],
    ),
    "sop_sla_communication_policy.md": (
        "COMMS_POLICY",
        "easy",
        [
            "Customer executive demands a firm restoration ETA, field has not confirmed any repair time",
            "Draft the customer update: do not promise a restoration time, use the SLA update window",
            "Policy check before notifying the client: no unconfirmed ETA, state the next update cadence",
            "Account manager asks to commit to a fix time that engineering has not confirmed",
        ],
    ),
    "sop_dns_resolver_outage.md": (
        "DNS_OUTAGE",
        "easy",
        [
            "Recursive DNS SERVFAIL at scale, authoritative zones healthy, {pct} percent of queries failing",
            "Resolver cluster not answering queries, clients report name resolution failures",
            "DNS recursive resolvers timing out for the customer, IP connectivity is fine",
            "SERVFAIL spike on the recursive tier, query latency over {ms} ms",
        ],
    ),
    "sop_ntp_clock_skew.md": (
        "NTP_SKEW",
        "easy",
        [
            "NTP offset {ms} ms on core routers, GNSS holdover expired, Kerberos failing",
            "Clock skew of {ms} ms detected, time source lost, authentication tickets rejected",
            "Stratum-1 reference unreachable, NTP drift {ms} ms across the fleet",
            "GPS antenna fault, NTP servers in holdover, offset growing past {ms} ms",
        ],
    ),
    "sop_tls_certificate_expiry.md": (
        "TLS_EXPIRY",
        "easy",
        [
            "TLS handshake failures on the customer portal, certificate expired, underlay path is up",
            "Expired certificate on the API gateway, clients getting handshake errors",
            "Certificate for the management endpoint expires in {n} hours, renewal job failed",
            "Handshake errors across the edge proxies after cert expiry, network layer healthy",
        ],
    ),
    "sop_peering_congestion.md": (
        "PEERING_CONGESTION",
        "easy",
        [
            "IX peer port at {pct} percent utilization, BGP Established, latency rising",
            "Peering link congested, packet loss {n} percent, session still up",
            "Transit-peering interface saturated at peak, queue drops climbing, no routing change",
            "Port to the IX running at {pct} percent, customers report slow throughput",
        ],
    ),
    "sop_transponder_failure.md": (
        "TRANSPONDER_FAIL",
        "hard",
        [
            "Single DWDM wavelength LOS, OTDR of the cable is clean, neighbor channels up",
            "One optical channel down on {site}, line card transponder fault, other lambdas fine",
            "Coherent transponder alarm on {site}, fiber plant healthy, only one wavelength affected",
            "Muxponder client port down, line side shows laser bias failure, rest of the span OK",
        ],
    ),
    "sop_ospf_adjacency_down.md": (
        "OSPF_DOWN",
        "easy",
        [
            "OSPF neighbor stuck in ExStart, MTU mismatch, BGP upstream still up",
            "OSPF adjacency dropped on the core link {site}, interfaces up, hello timers mismatched",
            "IGP neighbor down between core routers, MTU mismatch suspected, external BGP unaffected",
            "OSPF flapping to INIT state after a config push on {site}",
        ],
    ),
    "sop_mpls_lsp_down.md": (
        "MPLS_LSP_DOWN",
        "easy",
        [
            "RSVP LSP down, L3VPN labels missing, IGP and PE BGP still up",
            "MPLS tunnel to the PE torn down, VPN traffic blackholed, underlay routing healthy",
            "LSP path failure on {site}, label-switched path not re-signaled, VRF unreachable",
            "TE tunnel down after link maintenance, VPN customers lose reachability, IGP converged",
        ],
    ),
    "sop_customer_cpe_down.md": (
        "CPE_DOWN",
        "easy",
        [
            "Customer CPE unreachable, PE attachment circuit down, core and access ring healthy",
            "No response from the customer premises router, PE-side port down, nothing else affected",
            "CPE heartbeat lost for {mins} minutes, last-mile only, provider network normal",
            "Customer edge device offline, access circuit down at the demarc",
        ],
    ),
    "sop_ixp_port_down.md": (
        "IXP_PORT_DOWN",
        "easy",
        [
            "Exchange point switch port down, several IX peers silent, core links up",
            "IX fabric port flapped to down, multiple peering sessions lost at once",
            "Our port at the internet exchange is dark, route server sessions gone, backbone fine",
            "IX LAN interface down on {site}, all peers behind it unreachable",
        ],
    ),
}

NEGATIVES = [
    "Customer emailed asking for a copy of the {month} invoice",
    "Please reset the portal password for the billing user {n}",
    "HR reminder: submit PTO for {month}, no circuit impact",
    "Weather is rainy in {city}, all circuits green, no alarm",
    "Is the {city} office open on the public holiday?",
    "Sales wants a quote for an additional {n}G port next quarter",
    "Thanks, the incident is resolved, please close the ticket",
    "Need a colo access badge for a vendor arriving at {n} pm",
    "Customer asks for the {month} usage report in PDF format",
    "Question about renewing the support contract before {month}",
    "Circuit {circuit} is quiet, no alarm, customer asks for a courtesy status",
    "Training invite: NOC runbook walkthrough in {city} next week",
]

MONTHS = ["January", "March", "May", "July", "September", "November"]
CITIES = ["Los Angeles", "Chicago", "London", "Tokyo", "New York"]
PREFIXES = ["", "", "CRITICAL: ", "MAJOR: ", "[NMS] ", "ALERT "]
SUFFIXES = ["", "", "", " (INC-{t})", " | src=nms-edge-{e}", " [auto-detected]"]


def _slots(rng: random.Random) -> dict:
    return {
        "km": round(rng.uniform(1, 480), 1),
        "gbps": rng.choice([40, 50, 65, 80, 120, 200]),
        "pct": rng.choice([71, 85, 92, 96, 99]),
        "site": rng.choice(SITES),
        "as": rng.choice(PEER_AS),
        "temp": rng.choice([31, 33, 36, 38, 41]),
        "ms": rng.choice([120, 250, 400, 800]),
        "mins": rng.choice([8, 12, 20, 35]),
        "n": rng.choice([3, 5, 7, 12, 40]),
        "month": rng.choice(MONTHS),
        "city": rng.choice(CITIES),
        "circuit": rng.choice(CIRCUITS),
    }


def _typo(text: str, rng: random.Random) -> str:
    words = text.split(" ")
    idx = [i for i, w in enumerate(words) if len(w) > 5 and w.isalpha()]
    if not idx:
        return text
    i = rng.choice(idx)
    w = words[i]
    j = rng.randrange(1, len(w) - 2)
    words[i] = w[:j] + w[j + 1] + w[j] + w[j + 2 :]
    return " ".join(words)


def _noisy(text: str, rng: random.Random, clean: bool) -> str:
    if clean:
        return text
    out = rng.choice(PREFIXES) + text
    out += rng.choice(SUFFIXES).format(t=rng.randint(10000, 99999), e=rng.randint(1, 12))
    if rng.random() < 0.15:
        out = _typo(out, rng)
    if rng.random() < 0.10:
        out = out.lower()
    return out


def make_row(rng: random.Random, sop: str | None, i: int, clean: bool) -> dict:
    if sop is None:
        template = NEGATIVES[i % len(NEGATIVES)]
        symptom = _noisy(template.format(**_slots(rng)), rng, clean)
        alarm_type, difficulty = "INFO", "negative"
    else:
        alarm_type, difficulty, templates = SOPS[sop]
        symptom = _noisy(templates[i % len(templates)].format(**_slots(rng)), rng, clean)
    return {
        "circuit_id": CIRCUITS[i % len(CIRCUITS)],
        "alarm_type": alarm_type,
        "raw_symptom": symptom,
        # same shape the agent sends to retrieval: f"{alarm_type}: {raw_symptom}"
        "query": f"{alarm_type}: {symptom}",
        "expected_sop": sop,
        "expect_abstain": sop is None,
        "difficulty": difficulty,
    }


def generate_stress(n: int = 500, neg_ratio: float = 0.10, seed: int = 42) -> list[dict]:
    rng = random.Random(seed)
    sops = list(SOPS)
    n_neg = round(n * neg_ratio)
    plan: list[str | None] = [sops[i % len(sops)] for i in range(n - n_neg)] + [None] * n_neg
    rows: list[dict] = []
    seen: set[str] = set()
    for i, sop in enumerate(plan):
        for _ in range(50):  # retry for a unique query
            row = make_row(rng, sop, i // (len(sops) if sop else 1) + (i if sop is None else 0), False)
            if row["query"] not in seen:
                break
        seen.add(row["query"])
        row["id"] = f"stress-{len(rows) + 1:03d}"
        rows.append(row)
    rng.shuffle(rows)
    return rows


def generate_scenarios(seed: int = 7) -> list[dict]:
    rng = random.Random(seed)
    rows: list[dict] = []
    for sop in SOPS:
        for k in range(2):
            rows.append(make_row(rng, sop, k, clean=True))
    for k in range(6):
        rows.append(make_row(rng, None, k, clean=True))
    for n, row in enumerate(rows, start=1):
        row["id"] = f"s{n:02d}"
        row["circuit_id"] = CIRCUITS[n % len(CIRCUITS)]
    return rows


def _write(path: Path, rows: list[dict], keys: list[str]) -> None:
    path.write_text("".join(json.dumps({k: r[k] for k in keys}, ensure_ascii=False) + "\n" for r in rows))
    print(f"wrote {path} ({len(rows)} rows)")


if __name__ == "__main__":
    out = Path(__file__).parent
    _write(
        out / "stress_alarms_500.jsonl",
        generate_stress(),
        [
            "id",
            "circuit_id",
            "alarm_type",
            "raw_symptom",
            "query",
            "expected_sop",
            "expect_abstain",
            "difficulty",
        ],
    )
    _write(
        out / "faithfulness_scenarios_46.jsonl",
        generate_scenarios(),
        ["id", "circuit_id", "alarm_type", "raw_symptom", "expected_sop", "expect_abstain"],
    )
