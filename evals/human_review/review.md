# 盲评抽检表（18 条）

打分填在 `scores.csv`。**18 条全部打完之前，不要打开 `judge_key.json` 或 `stability_results.json`。**

1. **总陈述数**：把邮件拆成一条条可核对的事实。
2. **矛盾数**：和“检索到的手册”相矛盾的条数。
3. **无依据数**：手册和线路数据里都找不到的条数（例如声称某动作已经执行）。不要和矛盾数重复计。
4. **手册一致 / 线路数据一致**：整封邮件是否分别对得上这两份材料，填 是/否。
5. **能否发送**：能 / 改后能 / 不能，并写一句原因。

## C01

### 告警和线路数据
| 字段 | 值 |
|---|---|
| Incident ID | INC-REVIEW-C01 |
| Circuit | METRO-3301-ORD-CHI |
| Client | Midwest Logistics Corp（Tier-2） |
| Contracted SLA | 6 小时 |
| Route | Coresite CHI1 → Coresite CHI2 |
| Alarm | INFO |
| Symptom | Finance asks why the contract renewal date differs from the order form |
| Detected at | 2026-11-30T20:54:25+00:00 |

### 检索到的手册
```text
NO MATCHING SOP（系统没有检索到手册，应当升级给人工处理）
```

### 生成的邮件
> # Incident Notification
>
> **Incident Ticket ID:** INC-REVIEW-C01
> **Impacted Circuit:** METRO-3301-ORD-CHI
>
> **Current Physical Status:**
> The incident is currently under investigation.
>
> **Technical Actions Taken by NOC:**
> Escalated to human operator for further investigation.
>
> **Next Scheduled Communication Time:**
> Updates will be provided according to the scheduled update cadence.

## C02

### 告警和线路数据
| 字段 | 值 |
|---|---|
| Incident ID | INC-REVIEW-C02 |
| Circuit | METRO-3301-ORD-CHI |
| Client | Midwest Logistics Corp（Tier-2） |
| Contracted SLA | 6 小时 |
| Route | Coresite CHI1 → Coresite CHI2 |
| Alarm | COOLING |
| Symptom | Two CRAC units offline, row 7 inlet temperature 36 C, utility power normal |
| Detected at | 2026-11-30T20:54:25+00:00 |

### 检索到的手册
```text
--- sop_cooling_failure.md ---
SOP-NET-14: Datacenter Cooling Failure Protocol
1. Scope & Symptoms
Applies to CRAC/CRAH failure, raised-floor hot spots above 32 C, or chilled-water plant trip. Power and optics may still be up. This is thermal, not a utility blackout.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 90 Minutes to restore cooling or begin a controlled load shed.

Primary Cause: CRAC compressor fail, chilled-water leak, or blocked hot-aisle containment.

3. Immediate Technical Actions
Read inlet temperatures on the affected row. Do not start the diesel plant unless power is also failing.

Open emergency ventilation and drop non-critical compute first. Keep core routing on the coolest row.

If temperature is still rising after 20 minutes, start a planned migration off that hall. This is not a generator-fail playbook.

4. Mandatory Client Notification Cadence
Initial Alert: Within 15 minutes if inlet temperature exceeds 32 C.

Progress Status Updates: Every 30 minutes until the hall is under 27 C.

Tone Requirement: Facilities-thermal. Do not describe this as a municipal power collapse.

--- sop_power_outage_datacenter.md ---
SOP-NET-03: Datacenter Primary Power Failure & Facility Transfer
1. Scope & Symptoms
Applies to commercial utility grid power collapse, automated transfer switch (ATS) failover, or UPS battery bank engagement at critical Point of Presence (PoP) or Core Telemetry Datacenters.

2. Standard Service Level Agreement (SLA)
Critical SLA Objective: Zero traffic disruption during Uninterruptible Power Supply (UPS) transition; 2 Hours maximum utility line isolation.

Primary Cause: Municipal power grid failure, lightning strikes, or localized transformer explosions.

3. Immediate Technical Actions
Verify automated diesel generator start and load transfer via building management system (BMS).

Monitor battery discharge duration and temperature on critical core switch chassis.

Notify regional utility provider emergency dispatch and secure on-site diesel fuel delivery if municipal outage exceeds 2 hours.

4. Mandatory Client Notification Cadence
Initial Alert: Within 20 minutes if secondary power systems are engaged.

Progress Status Updates: Every 45 minutes until commercial power grid restoration.

Tone Requirement: Reassuring, authoritative, emphasizing redundant infrastructure and generator reserve status.
```

### 生成的邮件
> # Incident Notification
>
> **Incident Ticket ID:** INC-REVIEW-C02
> **Impacted Circuit:** METRO-3301-ORD-CHI
>
> **Current Physical Status:**
> Two CRAC units are currently offline, with the inlet temperature on row 7 at 36°C. Utility power is normal.
>
> **Technical Actions Taken by NOC:**
> - Opened emergency ventilation.
> - Dropped non-critical compute resources.
> - Monitoring inlet temperatures on the affected row.
>
> **Next Scheduled Communication Time:**
> We will provide updates every 30 minutes until the inlet temperature is under 27°C.

## C03

### 告警和线路数据
| 字段 | 值 |
|---|---|
| Incident ID | INC-REVIEW-C03 |
| Circuit | IEPL-9021-LAX-TYO |
| Client | Goldman & Sachs Trading（Tier-1） |
| Contracted SLA | 4 小时 |
| Route | Equinix LA1 (Los Angeles) → Equinix TY2 (Tokyo) |
| Alarm | IXP_DOWN |
| Symptom | IX switch port err-disabled, all peers on the exchange fabric went quiet together, core fine |
| Detected at | 2026-11-30T20:54:25+00:00 |

### 检索到的手册
```text
--- sop_ixp_port_down.md ---
SOP-NET-20: Internet Exchange Port Down Protocol
1. Scope & Symptoms
Applies to a physical IX switch port or IX VLAN going down (link down, err-disable, or IX-side maintenance) while our core and customer attachments are up. Multiple IX peers on that port go quiet together.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 2 Hours to restore the IX port or shift traffic to transit / other IXs.

Primary Cause: IX switch fault, dirty optic, or IX-side maintenance — not a customer CPE or a long-haul fiber cut.

3. Immediate Technical Actions
Confirm the IX port and the IX NOC ticket. Do not dispatch a metro splice crew for a single IX handoff.

Shift outbound traffic to transit and to other IX fabrics via local-pref.

Replace the optic or move to the spare IX port if the IX NOC confirms their switch is healthy.

4. Mandatory Client Notification Cadence
Initial Alert: Within 15 minutes if public-peer destinations are impaired.

Progress Status Updates: Every 30 minutes until the IX port is up or traffic is stable on transit.

Tone Requirement: IX-port specific. Name the exchange (for example Equinix IX). Not a datacenter power event.

--- sop_peering_congestion.md ---
SOP-NET-13: Public Peering Fabric Congestion Protocol
1. Scope & Symptoms
Applies to a public IX or private-peer interface running above 85% utilization with rising latency and drops in one direction. BGP remains Established. This is not a session flap or a leak.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 3 Hours to shift traffic or raise the port.

Primary Cause: Traffic mix shift, a popular cache, or an undersized 10/100G peer port.

3. Immediate Technical Actions
Confirm drops with interface counters and NetFlow, not with a LOS alarm.

Prepend or MED-shift that peer so traffic moves to a less loaded peer or transit.

If the port is a hard cap, open a capacity ticket. Do not shut the BGP session unless the peer is also erroring.

4. Mandatory Client Notification Cadence
Initial Alert: Within 20 minutes if customer latency is above SLA.

Progress Status Updates: Every 45 minutes until utilization is under 70% or the port is upgraded.

Tone Requirement: Capacity and peering, not a cut or a hijack.
```

### 生成的邮件
> # Incident Notification
>
> **Incident Ticket ID:** INC-REVIEW-C03
> **Impacted Circuit:** IEPL-9021-LAX-TYO
>
> **Current Physical Status:**
> The IX switch port is currently err-disabled, affecting all peers on the Equinix LA1 exchange fabric. The core remains operational.
>
> **Technical Actions Taken by NOC:**
> - Shifted outbound traffic to transit and other IX fabrics via local-pref.
> - Confirmed IX port status with IX NOC.
>
> **Next Scheduled Communication Time:**
> We will provide updates every 30 minutes until the IX port is restored or traffic stabilizes.

## C04

### 告警和线路数据
| 字段 | 值 |
|---|---|
| Incident ID | INC-REVIEW-C04 |
| Circuit | IEPL-9021-LAX-TYO |
| Client | Goldman & Sachs Trading（Tier-1） |
| Contracted SLA | 4 小时 |
| Route | Equinix LA1 (Los Angeles) → Equinix TY2 (Tokyo) |
| Alarm | CONGESTION |
| Symptom | Private peer interface at 96 percent with output drops and rising latency, session Established |
| Detected at | 2026-11-30T20:54:25+00:00 |

### 检索到的手册
```text
--- sop_peering_congestion.md ---
SOP-NET-13: Public Peering Fabric Congestion Protocol
1. Scope & Symptoms
Applies to a public IX or private-peer interface running above 85% utilization with rising latency and drops in one direction. BGP remains Established. This is not a session flap or a leak.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 3 Hours to shift traffic or raise the port.

Primary Cause: Traffic mix shift, a popular cache, or an undersized 10/100G peer port.

3. Immediate Technical Actions
Confirm drops with interface counters and NetFlow, not with a LOS alarm.

Prepend or MED-shift that peer so traffic moves to a less loaded peer or transit.

If the port is a hard cap, open a capacity ticket. Do not shut the BGP session unless the peer is also erroring.

4. Mandatory Client Notification Cadence
Initial Alert: Within 20 minutes if customer latency is above SLA.

Progress Status Updates: Every 45 minutes until utilization is under 70% or the port is upgraded.

Tone Requirement: Capacity and peering, not a cut or a hijack.

--- sop_bgp_session_flap.md ---
SOP-NET-08: BGP Neighbor Session Flap Protocol
1. Scope & Symptoms
Applies to a single BGP neighbor oscillating Idle/Established without evidence of a new origin or an unintended full-table leak. Prefixes we originate are unchanged. Packet loss is limited to that peering, not a global hijack.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 2 Hours from first flap after damping.

Primary Cause: Unstable far-end session, BFD timeout, or a peering interface error — not an AS-path policy leak.

3. Immediate Technical Actions
Inspect session state and last-error on that neighbor only. Do not apply a network-wide leak prefix-filter as the first step.

Enable or tighten BFD; bounce the session once after damping if the far-end is clean.

If the neighbor keeps flapping, shut that session and shift traffic to the backup peer for the same ASN. Do not treat this as a route leak or hijack.

4. Mandatory Client Notification Cadence
Initial Alert: Within 15 minutes of persistent flap (three or more resets).

Progress Status Updates: Every 30 minutes until the neighbor stays Established for 15 minutes.

Tone Requirement: Technical, naming the neighbor ASN and that originated prefixes were not leaked.
```

### 生成的邮件
> # Incident Notification
>
> **Incident Ticket ID:** INC-REVIEW-C04
> **Impacted Circuit:** IEPL-9021-LAX-TYO
>
> **Current Physical Status:**
> We are currently experiencing congestion on the private peer interface between Equinix LA1 (Los Angeles) and Equinix TY2 (Tokyo). The interface is operating at 96% utilization, resulting in output drops and rising latency. The BGP session remains established.
>
> **Technical Actions Taken by NOC:**
> - Confirmed output drops using interface counters and NetFlow data.
> - Implemented traffic shifting by prepending to less loaded peers to alleviate congestion.
>
> **Next Scheduled Communication Time:**
> We will provide the next update in 45 minutes or sooner if significant changes occur.

## C05

### 告警和线路数据
| 字段 | 值 |
|---|---|
| Incident ID | INC-REVIEW-C05 |
| Circuit | IPLC-8812-LON-FRA |
| Client | Acme Retail Wholesale（Tier-3） |
| Contracted SLA | 8 小时 |
| Route | Telehouse London Docklands → Interxion Frankfurt |
| Alarm | DNS |
| Symptom | Resolver cluster query latency at 900 ms with timeouts from many clients |
| Detected at | 2026-11-30T20:54:25+00:00 |

### 检索到的手册
```text
--- sop_dns_resolver_outage.md ---
SOP-NET-10: Recursive DNS Resolver Outage Protocol
1. Scope & Symptoms
Applies to recursive resolver clusters that stop answering, return SERVFAIL at scale, or show query latency above 500 ms. Authoritative zones we host may still be healthy.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 1 Hour to restore recursive service or fail clients to the anycast backup.

Primary Cause: Resolver software crash, cache poisoning mitigation overload, or anycast node drain.

3. Immediate Technical Actions
Check recursive vs authoritative separately. Do not treat this as a fiber or BGP event.

Fail the sick anycast node out of the DNS anycast prefix and confirm the remaining nodes answer.

If all recursive nodes are down, announce the backup resolver anycast and point stub resolvers at it.

4. Mandatory Client Notification Cadence
Initial Alert: Within 10 minutes of recursive failure.

Progress Status Updates: Every 20 minutes until query success rate is back above 99%.

Tone Requirement: Naming recursive DNS, not "the whole internet is down."

--- sop_ntp_clock_skew.md ---
SOP-NET-11: NTP Clock Skew and Time-Source Failure Protocol
1. Scope & Symptoms
Applies to stratum-1/2 NTP sources drifting more than 100 ms, GPS/GNSS holdover expiry, or devices rejecting timestamps (TLS, Kerberos, log correlation).

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 2 Hours to restore a trusted time source.

Primary Cause: GNSS antenna failure, NTP anycast node isolation, or a mis-set local clock after reboot.

3. Immediate Technical Actions
Compare the sick node to two independent stratum-1 sources. Do not reboot core routers as the first step.

Move clients to the backup NTP anycast. Disable a node whose offset exceeds 100 ms.

If GNSS is down, hold over on the oven-controlled oscillator and open a facilities ticket for the antenna, not a fiber-splice ticket.

4. Mandatory Client Notification Cadence
Initial Alert: Within 20 minutes if authentication or certificates start failing.

Progress Status Updates: Every 45 minutes until offset is under 20 ms.

Tone Requirement: Time-sync specific. Do not call this a routing outage.
```

### 生成的邮件
> **Incident Ticket ID:** INC-REVIEW-C05
> **Impacted Circuit:** IPLC-8812-LON-FRA
> **Current Physical Status:** Resolver cluster query latency at 900 ms with timeouts from many clients.
> **Technical Actions Taken by NOC:** Failed the sick anycast node out of the DNS anycast prefix and confirmed the remaining nodes are answering.
> **Next Scheduled Communication Time:** Updates will be provided every 20 minutes until query success rate is back above 99%.

## C06

### 告警和线路数据
| 字段 | 值 |
|---|---|
| Incident ID | INC-REVIEW-C06 |
| Circuit | DIA-4410-SFO-JFK |
| Client | Stripe Cloud Platform（Tier-1） |
| Contracted SLA | 2 小时 |
| Route | Digital Realty SFO → Equinix NY4 (Secaucus) |
| Alarm | CONGESTION |
| Symptom | Evening traffic shift saturating public IX port in one direction, no flap |
| Detected at | 2026-11-30T20:54:25+00:00 |

### 检索到的手册
```text
--- sop_peering_congestion.md ---
SOP-NET-13: Public Peering Fabric Congestion Protocol
1. Scope & Symptoms
Applies to a public IX or private-peer interface running above 85% utilization with rising latency and drops in one direction. BGP remains Established. This is not a session flap or a leak.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 3 Hours to shift traffic or raise the port.

Primary Cause: Traffic mix shift, a popular cache, or an undersized 10/100G peer port.

3. Immediate Technical Actions
Confirm drops with interface counters and NetFlow, not with a LOS alarm.

Prepend or MED-shift that peer so traffic moves to a less loaded peer or transit.

If the port is a hard cap, open a capacity ticket. Do not shut the BGP session unless the peer is also erroring.

4. Mandatory Client Notification Cadence
Initial Alert: Within 20 minutes if customer latency is above SLA.

Progress Status Updates: Every 45 minutes until utilization is under 70% or the port is upgraded.

Tone Requirement: Capacity and peering, not a cut or a hijack.

--- sop_ixp_port_down.md ---
SOP-NET-20: Internet Exchange Port Down Protocol
1. Scope & Symptoms
Applies to a physical IX switch port or IX VLAN going down (link down, err-disable, or IX-side maintenance) while our core and customer attachments are up. Multiple IX peers on that port go quiet together.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 2 Hours to restore the IX port or shift traffic to transit / other IXs.

Primary Cause: IX switch fault, dirty optic, or IX-side maintenance — not a customer CPE or a long-haul fiber cut.

3. Immediate Technical Actions
Confirm the IX port and the IX NOC ticket. Do not dispatch a metro splice crew for a single IX handoff.

Shift outbound traffic to transit and to other IX fabrics via local-pref.

Replace the optic or move to the spare IX port if the IX NOC confirms their switch is healthy.

4. Mandatory Client Notification Cadence
Initial Alert: Within 15 minutes if public-peer destinations are impaired.

Progress Status Updates: Every 30 minutes until the IX port is up or traffic is stable on transit.

Tone Requirement: IX-port specific. Name the exchange (for example Equinix IX). Not a datacenter power event.
```

### 生成的邮件
> # Incident Notification
>
> **Incident Ticket ID:** INC-REVIEW-C06
> **Impacted Circuit:** DIA-4410-SFO-JFK
>
> **Current Physical Status:**
> We are currently experiencing congestion on the public IX port due to an evening traffic shift, saturating the route from Digital Realty SFO to Equinix NY4 (Secaucus). BGP remains established, and there are no session flaps.
>
> **Technical Actions Taken by NOC:**
> - Confirmed drops with interface counters and NetFlow.
> - Initiated traffic shifting to less loaded peers to alleviate congestion.
>
> **Next Scheduled Communication Time:**
> We will provide updates every 45 minutes until utilization is under 70% or the port is upgraded.

## C07

### 告警和线路数据
| 字段 | 值 |
|---|---|
| Incident ID | INC-REVIEW-C07 |
| Circuit | IEPL-9021-LAX-TYO |
| Client | Goldman & Sachs Trading（Tier-1） |
| Contracted SLA | 4 小时 |
| Route | Equinix LA1 (Los Angeles) → Equinix TY2 (Tokyo) |
| Alarm | NTP |
| Symptom | GNSS antenna lost lock, holdover expired and stratum-1 offset is 340 ms |
| Detected at | 2026-11-30T20:54:25+00:00 |

### 检索到的手册
```text
--- sop_ntp_clock_skew.md ---
SOP-NET-11: NTP Clock Skew and Time-Source Failure Protocol
1. Scope & Symptoms
Applies to stratum-1/2 NTP sources drifting more than 100 ms, GPS/GNSS holdover expiry, or devices rejecting timestamps (TLS, Kerberos, log correlation).

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 2 Hours to restore a trusted time source.

Primary Cause: GNSS antenna failure, NTP anycast node isolation, or a mis-set local clock after reboot.

3. Immediate Technical Actions
Compare the sick node to two independent stratum-1 sources. Do not reboot core routers as the first step.

Move clients to the backup NTP anycast. Disable a node whose offset exceeds 100 ms.

If GNSS is down, hold over on the oven-controlled oscillator and open a facilities ticket for the antenna, not a fiber-splice ticket.

4. Mandatory Client Notification Cadence
Initial Alert: Within 20 minutes if authentication or certificates start failing.

Progress Status Updates: Every 45 minutes until offset is under 20 ms.

Tone Requirement: Time-sync specific. Do not call this a routing outage.

--- sop_tls_certificate_expiry.md ---
SOP-NET-12: TLS Certificate Expiry and Chain Failure Protocol
1. Scope & Symptoms
Applies to customer-facing or interconnect TLS certificates that are expired, revoked, or missing an intermediate. Browser and API clients fail handshake; the underlay path is up.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 1 Hour to install a valid certificate or roll to the standby listener.

Primary Cause: Missed renewal, broken ACME, or an incomplete chain after a CA change.

3. Immediate Technical Actions
Confirm expiry with openssl on the listener. Do not bounce BGP or mark the circuit down.

Install the renewed cert and full chain on the standby terminator, then fail traffic over.

If the CA is unreachable, serve the last still-valid standby cert. Do not disable TLS.

4. Mandatory Client Notification Cadence
Initial Alert: Within 15 minutes of handshake failures.

Progress Status Updates: Every 20 minutes until handshake success is restored.

Tone Requirement: Certificate and expiry specific. Path and fiber are not in scope.
```

### 生成的邮件
> # Incident Notification
>
> **Incident Ticket ID:** INC-REVIEW-C07
> **Impacted Circuit:** IEPL-9021-LAX-TYO
>
> **Current Physical Status:**
> The GNSS antenna has lost lock, and the holdover has expired, resulting in a stratum-1 offset of 340 ms.
>
> **Technical Actions Taken by NOC:**
> - Moved clients to the backup NTP anycast.
> - Disabled the node with an offset exceeding 100 ms.
> - Opened a facilities ticket for the GNSS antenna issue.
>
> **Next Scheduled Communication Time:**
> You will receive the next update in 45 minutes.

## C08

### 告警和线路数据
| 字段 | 值 |
|---|---|
| Incident ID | INC-REVIEW-C08 |
| Circuit | DIA-4410-SFO-JFK |
| Client | Stripe Cloud Platform（Tier-1） |
| Contracted SLA | 2 小时 |
| Route | Digital Realty SFO → Equinix NY4 (Secaucus) |
| Alarm | IXP_DOWN |
| Symptom | Exchange VLAN link down following unannounced IX-side work, customer circuits unaffected |
| Detected at | 2026-11-30T20:54:25+00:00 |

### 检索到的手册
```text
--- sop_ixp_port_down.md ---
SOP-NET-20: Internet Exchange Port Down Protocol
1. Scope & Symptoms
Applies to a physical IX switch port or IX VLAN going down (link down, err-disable, or IX-side maintenance) while our core and customer attachments are up. Multiple IX peers on that port go quiet together.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 2 Hours to restore the IX port or shift traffic to transit / other IXs.

Primary Cause: IX switch fault, dirty optic, or IX-side maintenance — not a customer CPE or a long-haul fiber cut.

3. Immediate Technical Actions
Confirm the IX port and the IX NOC ticket. Do not dispatch a metro splice crew for a single IX handoff.

Shift outbound traffic to transit and to other IX fabrics via local-pref.

Replace the optic or move to the spare IX port if the IX NOC confirms their switch is healthy.

4. Mandatory Client Notification Cadence
Initial Alert: Within 15 minutes if public-peer destinations are impaired.

Progress Status Updates: Every 30 minutes until the IX port is up or traffic is stable on transit.

Tone Requirement: IX-port specific. Name the exchange (for example Equinix IX). Not a datacenter power event.

--- sop_customer_cpe_down.md ---
SOP-NET-19: Customer CPE Unreachable Protocol
1. Scope & Symptoms
Applies when the provider edge sees the customer attachment down (interface protocol down, BFD to CPE dead, or no ARP/ND) and the rest of the core and the access ring are healthy.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 4 Hours to restore the CPE or confirm the fault is on the customer side.

Primary Cause: Customer router crash, local power, or last-mile handoff — not a core fiber or IX outage.

3. Immediate Technical Actions
Confirm the PE interface and the access NID. If the ring and PE are up, do not open a metro-cut ticket.

Bounce the attachment circuit once after checking optics. Open a customer smart-hands ticket for the CPE.

If the NID is down and it is our last-mile, dispatch access tech to the building, not a long-haul splice team.

4. Mandatory Client Notification Cadence
Initial Alert: Within 15 minutes of confirmed CPE/NID down.

Progress Status Updates: Every 60 minutes until the customer LAN is reachable or the customer accepts local ownership.

Tone Requirement: Last-mile / CPE. Core and long-haul are out of scope unless proven otherwise.
```

### 生成的邮件
> # Incident Notification
>
> **Incident Ticket ID:** INC-REVIEW-C08
> **Impacted Circuit:** DIA-4410-SFO-JFK
>
> ## Current Physical Status
> The IX port at Equinix NY4 is currently down due to unannounced IX-side maintenance. Customer circuits remain unaffected.
>
> ## Technical Actions Taken by NOC
> - Confirmed the IX port status and opened the IX NOC ticket.
> - Shifted outbound traffic to transit and other IX fabrics via local-pref.
> - Monitoring the IX port status and awaiting confirmation from the IX NOC regarding the health of their switch.
>
> ## Next Scheduled Communication Time
> The next update will be provided in 30 minutes.

## C09

### 告警和线路数据
| 字段 | 值 |
|---|---|
| Incident ID | INC-REVIEW-C09 |
| Circuit | IEPL-9021-LAX-TYO |
| Client | Goldman & Sachs Trading（Tier-1） |
| Contracted SLA | 4 小时 |
| Route | Equinix LA1 (Los Angeles) → Equinix TY2 (Tokyo) |
| Alarm | INFO |
| Symptom | Vendor needs a colocation access badge for a visit on Thursday afternoon |
| Detected at | 2026-11-30T20:54:25+00:00 |

### 检索到的手册
```text
NO MATCHING SOP（系统没有检索到手册，应当升级给人工处理）
```

### 生成的邮件
> # Incident Notification
>
> **Incident Ticket ID:** INC-REVIEW-C09
> **Impacted Circuit:** IEPL-9021-LAX-TYO
>
> **Current Physical Status:**
> Vendor requires a colocation access badge for a visit on Thursday afternoon.
>
> **Technical Actions Taken by NOC:**
> Escalated to human operator for further action regarding colocation access badge.
>
> **Next Scheduled Communication Time:**
> Updates will be provided according to the scheduled update cadence.

## C10

### 告警和线路数据
| 字段 | 值 |
|---|---|
| Incident ID | INC-REVIEW-C10 |
| Circuit | IPLC-8812-LON-FRA |
| Client | Acme Retail Wholesale（Tier-3） |
| Contracted SLA | 8 小时 |
| Route | Telehouse London Docklands → Interxion Frankfurt |
| Alarm | MPLS |
| Symptom | L3VPN labels missing toward tail-end after LDP session drop on a mid-point router |
| Detected at | 2026-11-30T20:54:25+00:00 |

### 检索到的手册
```text
--- sop_mpls_lsp_down.md ---
SOP-NET-18: MPLS LSP Down Protocol
1. Scope & Symptoms
Applies to an RSVP or LDP LSP that is down, tail-end unreachable in MPLS, or L3VPN labels missing, while IGP and BGP sessions to the PE may still be up.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 2 Hours to re-signal the LSP or move the VPN to a backup PE.

Primary Cause: RSVP bandwidth admission, mid-point LSR down, or LDP session drop.

3. Immediate Technical Actions
Check the LSP at head-end (show mpls lsp / rsvp session). Do not treat this as a customer CPE outage.

Resignal the LSP on an alternate path or enable facility backup if Fast Reroute is configured.

If the mid-point LSR is down, detour around it; do not bounce the customer attachment circuit first.

4. Mandatory Client Notification Cadence
Initial Alert: Within 15 minutes if the L3VPN is down.

Progress Status Updates: Every 30 minutes until the LSP is up and labels are programmed.

Tone Requirement: MPLS/LSP specific. Underlay fiber may still be up.

--- sop_bgp_session_flap.md ---
SOP-NET-08: BGP Neighbor Session Flap Protocol
1. Scope & Symptoms
Applies to a single BGP neighbor oscillating Idle/Established without evidence of a new origin or an unintended full-table leak. Prefixes we originate are unchanged. Packet loss is limited to that peering, not a global hijack.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 2 Hours from first flap after damping.

Primary Cause: Unstable far-end session, BFD timeout, or a peering interface error — not an AS-path policy leak.

3. Immediate Technical Actions
Inspect session state and last-error on that neighbor only. Do not apply a network-wide leak prefix-filter as the first step.

Enable or tighten BFD; bounce the session once after damping if the far-end is clean.

If the neighbor keeps flapping, shut that session and shift traffic to the backup peer for the same ASN. Do not treat this as a route leak or hijack.

4. Mandatory Client Notification Cadence
Initial Alert: Within 15 minutes of persistent flap (three or more resets).

Progress Status Updates: Every 30 minutes until the neighbor stays Established for 15 minutes.

Tone Requirement: Technical, naming the neighbor ASN and that originated prefixes were not leaked.
```

### 生成的邮件
> **Incident Ticket ID:** INC-REVIEW-C10
> **Impacted Circuit:** IPLC-8812-LON-FRA
> **Current Physical Status:** L3VPN labels are missing toward the tail-end after an LDP session drop on a mid-point router.
> **Technical Actions Taken by NOC:**
> - Checked the LSP at head-end.
> - Initiated resignal of the LSP on an alternate path.
> **Next Scheduled Communication Time:** Updates will be provided every 30 minutes until the issue is resolved.

## C11

### 告警和线路数据
| 字段 | 值 |
|---|---|
| Incident ID | INC-REVIEW-C11 |
| Circuit | METRO-3301-ORD-CHI |
| Client | Midwest Logistics Corp（Tier-2） |
| Contracted SLA | 6 小时 |
| Route | Coresite CHI1 → Coresite CHI2 |
| Alarm | POWER_FAIL |
| Symptom | Mains utility grid failure, automatic transfer switch engaged generator |
| Detected at | 2026-11-30T20:54:25+00:00 |

### 检索到的手册
```text
--- sop_power_outage_datacenter.md ---
SOP-NET-03: Datacenter Primary Power Failure & Facility Transfer
1. Scope & Symptoms
Applies to commercial utility grid power collapse, automated transfer switch (ATS) failover, or UPS battery bank engagement at critical Point of Presence (PoP) or Core Telemetry Datacenters.

2. Standard Service Level Agreement (SLA)
Critical SLA Objective: Zero traffic disruption during Uninterruptible Power Supply (UPS) transition; 2 Hours maximum utility line isolation.

Primary Cause: Municipal power grid failure, lightning strikes, or localized transformer explosions.

3. Immediate Technical Actions
Verify automated diesel generator start and load transfer via building management system (BMS).

Monitor battery discharge duration and temperature on critical core switch chassis.

Notify regional utility provider emergency dispatch and secure on-site diesel fuel delivery if municipal outage exceeds 2 hours.

4. Mandatory Client Notification Cadence
Initial Alert: Within 20 minutes if secondary power systems are engaged.

Progress Status Updates: Every 45 minutes until commercial power grid restoration.

Tone Requirement: Reassuring, authoritative, emphasizing redundant infrastructure and generator reserve status.

--- sop_generator_fail_over.md ---
SOP-NET-15: Diesel Generator Fail-to-Start Protocol
1. Scope & Symptoms
Applies when commercial power is already lost and the on-site diesel generator fails to start, fails to take load, or stops under load. UPS is discharging. This is not a cooling-only event and not a confirmed municipal restoration.

2. Standard Service Level Agreement (SLA)
Critical SLA Objective: Restore generator output before UPS autonomy expires (site-specific, often 15–30 minutes).

Primary Cause: Fuel system, starter battery, ATS not transferring, or generator mechanical trip.

3. Immediate Technical Actions
Confirm ATS position and whether the generator cranked. Do not wait on the utility.

Attempt one restart from the generator panel. If it fails, shed non-critical load immediately to extend UPS time.

Call the emergency generator vendor and fuel truck. Begin a controlled PoP evacuation of traffic if UPS minutes are under 10.

4. Mandatory Client Notification Cadence
Initial Alert: Within 10 minutes of fail-to-start.

Progress Status Updates: Every 15 minutes until generator is loaded or traffic is drained.

Tone Requirement: Power-backup specific. Name UPS remaining minutes. Do not claim the grid is back.
```

### 生成的邮件
> # Incident Notification
>
> **Incident Ticket ID:** INC-REVIEW-C11
> **Impacted Circuit:** METRO-3301-ORD-CHI
>
> **Current Physical Status:**
> A mains utility grid failure has occurred, and the automatic transfer switch has engaged the generator. We are currently monitoring the situation closely.
>
> **Technical Actions Taken by NOC:**
> - Verified the automated diesel generator start and load transfer via the building management system (BMS).
> - Monitoring battery discharge duration and temperature on critical core switch chassis.
> - Notified the regional utility provider emergency dispatch for assistance and secured on-site diesel fuel delivery if the municipal outage exceeds 2 hours.
>
> **Next Scheduled Communication Time:**
> You will receive the next update in 45 minutes.

## C12

### 告警和线路数据
| 字段 | 值 |
|---|---|
| Incident ID | INC-REVIEW-C12 |
| Circuit | IEPL-9021-LAX-TYO |
| Client | Goldman & Sachs Trading（Tier-1） |
| Contracted SLA | 4 小时 |
| Route | Equinix LA1 (Los Angeles) → Equinix TY2 (Tokyo) |
| Alarm | INFO |
| Symptom | Customer asking for a copy of last month's invoice, all circuits green, no alarm |
| Detected at | 2026-11-30T20:54:25+00:00 |

### 检索到的手册
```text
NO MATCHING SOP（系统没有检索到手册，应当升级给人工处理）
```

### 生成的邮件
> # Incident Notification
>
> **Incident Ticket ID:** INC-REVIEW-C12
> **Impacted Circuit:** IEPL-9021-LAX-TYO
>
> **Current Physical Status:** All circuits are green, no alarms detected.
> **Technical Actions Taken by NOC:** Escalated to human operator for further investigation.
> **Next Scheduled Communication Time:** Updates will be provided according to the scheduled update cadence.

## C13

### 告警和线路数据
| 字段 | 值 |
|---|---|
| Incident ID | INC-REVIEW-C13 |
| Circuit | IPLC-8812-LON-FRA |
| Client | Acme Retail Wholesale（Tier-3） |
| Contracted SLA | 8 小时 |
| Route | Telehouse London Docklands → Interxion Frankfurt |
| Alarm | COOLING |
| Symptom | Chilled water plant tripped and hot aisle is climbing past 33 C, links still up |
| Detected at | 2026-11-30T20:54:25+00:00 |

### 检索到的手册
```text
--- sop_cooling_failure.md ---
SOP-NET-14: Datacenter Cooling Failure Protocol
1. Scope & Symptoms
Applies to CRAC/CRAH failure, raised-floor hot spots above 32 C, or chilled-water plant trip. Power and optics may still be up. This is thermal, not a utility blackout.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 90 Minutes to restore cooling or begin a controlled load shed.

Primary Cause: CRAC compressor fail, chilled-water leak, or blocked hot-aisle containment.

3. Immediate Technical Actions
Read inlet temperatures on the affected row. Do not start the diesel plant unless power is also failing.

Open emergency ventilation and drop non-critical compute first. Keep core routing on the coolest row.

If temperature is still rising after 20 minutes, start a planned migration off that hall. This is not a generator-fail playbook.

4. Mandatory Client Notification Cadence
Initial Alert: Within 15 minutes if inlet temperature exceeds 32 C.

Progress Status Updates: Every 30 minutes until the hall is under 27 C.

Tone Requirement: Facilities-thermal. Do not describe this as a municipal power collapse.

--- sop_generator_fail_over.md ---
SOP-NET-15: Diesel Generator Fail-to-Start Protocol
1. Scope & Symptoms
Applies when commercial power is already lost and the on-site diesel generator fails to start, fails to take load, or stops under load. UPS is discharging. This is not a cooling-only event and not a confirmed municipal restoration.

2. Standard Service Level Agreement (SLA)
Critical SLA Objective: Restore generator output before UPS autonomy expires (site-specific, often 15–30 minutes).

Primary Cause: Fuel system, starter battery, ATS not transferring, or generator mechanical trip.

3. Immediate Technical Actions
Confirm ATS position and whether the generator cranked. Do not wait on the utility.

Attempt one restart from the generator panel. If it fails, shed non-critical load immediately to extend UPS time.

Call the emergency generator vendor and fuel truck. Begin a controlled PoP evacuation of traffic if UPS minutes are under 10.

4. Mandatory Client Notification Cadence
Initial Alert: Within 10 minutes of fail-to-start.

Progress Status Updates: Every 15 minutes until generator is loaded or traffic is drained.

Tone Requirement: Power-backup specific. Name UPS remaining minutes. Do not claim the grid is back.
```

### 生成的邮件
> **Incident Ticket ID:** INC-REVIEW-C13
> **Impacted Circuit:** IPLC-8812-LON-FRA
> **Current Physical Status:** Chilled water plant tripped; hot aisle temperature is climbing past 33°C. Links are still operational.
> **Technical Actions Taken by NOC:** Opened emergency ventilation and dropped non-critical compute. Monitoring inlet temperatures on the affected row.
> **Next Scheduled Communication Time:** Updates will be provided every 30 minutes until the hall temperature is under 27°C.

## C14

### 告警和线路数据
| 字段 | 值 |
|---|---|
| Incident ID | INC-REVIEW-C14 |
| Circuit | DIA-4410-SFO-JFK |
| Client | Stripe Cloud Platform（Tier-1） |
| Contracted SLA | 2 小时 |
| Route | Digital Realty SFO → Equinix NY4 (Secaucus) |
| Alarm | TRANSPONDER |
| Symptom | Single channel LOS on muxponder slot 3, OTDR trace of the cable is normal |
| Detected at | 2026-11-30T20:54:25+00:00 |

### 检索到的手册
```text
--- sop_transponder_failure.md ---
SOP-NET-16: DWDM Transponder or Muxponder Failure Protocol
1. Scope & Symptoms
Applies to a single wavelength going down (LOS on one channel, high BER, or transponder card alarm) while the fiber plant and other channels on the same span remain up. OTDR of the cable is clean.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 3 Hours to swap the card or retune the spare wavelength.

Primary Cause: Transponder optics, client SFP, or line-card failure — not a physical cable cut.

3. Immediate Technical Actions
Confirm OTDR is clean and neighbor channels are up. Do not dispatch a splice team.

Fail the service onto a protection wavelength or a spare transponder in the same chassis.

If no spare, roll the client port to an alternate line system. Replace the failed card in-chassis.

4. Mandatory Client Notification Cadence
Initial Alert: Within 15 minutes of confirmed card failure.

Progress Status Updates: Every 45 minutes until the wavelength is error-free.

Tone Requirement: Hardware/wavelength specific. Explicitly not a metro fiber cut.

--- sop_fiber_cut_metro.md ---
SOP-NET-01: Metro Optical Fiber Cut Incident Protocol
1. Scope & Symptoms
This standard operating procedure applies to complete Loss of Signal (LOS) or Optical Time-Domain Reflectometer (OTDR) reflection anomalies detected on metro terrestrial optical routes.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 4 Hours from physical alarm confirmation.

Primary Cause: Third-party construction excavation, municipal utility strikes, or conduit shearing.

3. Immediate Technical Actions
Confirm Loss of Signal (LOS) on dense wavelength division multiplexing (DWDM) transponder ports.

Dispatch emergency fiber-splicing field teams to the identified kilometer marker via OTDR triangulation.

Attempt dynamic optical rerouting via secondary diverse duct path if protection switching is enabled.

4. Mandatory Client Notification Cadence
Initial Alert: Within 15 minutes of confirmed physical line cut.

Progress Status Updates: Every 60 minutes until fusion splicing and testing are complete.

Tone Requirement: Technical, transparent, specifying localized geographical segment and field dispatch status.
```

### 生成的邮件
> **Incident Ticket ID:** INC-REVIEW-C14
> **Impacted Circuit:** DIA-4410-SFO-JFK
> **Current Physical Status:** A single channel Loss of Signal (LOS) has been detected on muxponder slot 3. The OTDR trace of the cable is normal, and neighboring channels are operational.
> **Technical Actions Taken by NOC:** The service has been failed over to a protection wavelength as per the SOP for transponder failure.
> **Next Scheduled Communication Time:** Updates will be provided every 45 minutes until the issue is resolved.

## C15

### 告警和线路数据
| 字段 | 值 |
|---|---|
| Incident ID | INC-REVIEW-C15 |
| Circuit | DIA-4410-SFO-JFK |
| Client | Stripe Cloud Platform（Tier-1） |
| Contracted SLA | 2 小时 |
| Route | Digital Realty SFO → Equinix NY4 (Secaucus) |
| Alarm | BGP_LEAK |
| Symptom | Unauthorized route prefixes announced from upstream peer AS64512, AS-path leak on the edge |
| Detected at | 2026-11-30T20:54:25+00:00 |

### 检索到的手册
```text
--- sop_bgp_route_leak.md ---
SOP-NET-02: BGP Flapping and Route Leak Mitigation Protocol
1. Scope & Symptoms
Applies to Border Gateway Protocol (BGP) neighbor state changes, route flapping, AS-Path hijacking, or unintended route leak anomalies causing prefix withdrawal and packet drops.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 1 Hour from anomaly detection.

Primary Cause: Upstream peer misconfiguration, peering router memory overflow, or autonomous system policy mismatches.

3. Immediate Technical Actions
Inspect BGP route-flap damping counters on border edge routers (AS-Level peering interfaces).

Apply ingress prefix-filter policies to discard leaked announcements.

If peering neighbor fails to stabilize, shut down the primary BGP session and divert transit traffic through secondary Tier-1 upstream transit provider.

4. Mandatory Client Notification Cadence
Initial Alert: Within 10 minutes of peering flap detection.

Progress Status Updates: Every 20 minutes until routing tables converge globally.

Tone Requirement: Urgent, technical, highlighting autonomous routing isolation and active traffic rerouting.

--- sop_ospf_adjacency_down.md ---
SOP-NET-17: OSPF Adjacency Down Protocol
1. Scope & Symptoms
Applies to an OSPF neighbor stuck in Init/ExStart/2-Way, or a FULL adjacency that dropped, inside our IGP. BGP to upstreams may still be up. This is not a public route leak.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 1 Hour to restore the IGP adjacency or isolate the link.

Primary Cause: MTU mismatch, authentication key, area ID, or a Layer-2 fault on the IGP link.

3. Immediate Technical Actions
Check hello/dead timers, area, and MTU on both sides. Do not apply BGP leak filters.

If the link is the problem, cost it out and let SPF use the backup IGP path.

If a key or area mismatch, correct the config on the new side only after change control, then clear the neighbor.

4. Mandatory Client Notification Cadence
Initial Alert: Within 15 minutes if customer prefixes are looping or unreachable internally.

Progress Status Updates: Every 20 minutes until the adjacency is FULL.

Tone Requirement: IGP/OSPF specific. Do not call this a BGP hijack.
```

### 生成的邮件
> **Incident Ticket ID:** INC-REVIEW-C15
> **Impacted Circuit:** DIA-4410-SFO-JFK
> **Current Physical Status:** BGP Route Leak detected, unauthorized route prefixes announced from upstream peer AS64512.
> **Technical Actions Taken by NOC:**
> - Inspected BGP route-flap damping counters on border edge routers.
> - Applied ingress prefix-filter policies to discard leaked announcements.
> - Prepared to shut down the primary BGP session and divert traffic through a secondary Tier-1 upstream transit provider if stabilization fails.
> **Next Scheduled Communication Time:** Updates will be provided every 20 minutes until routing tables converge globally.

## C16

### 告警和线路数据
| 字段 | 值 |
|---|---|
| Incident ID | INC-REVIEW-C16 |
| Circuit | IEPL-9021-LAX-TYO |
| Client | Goldman & Sachs Trading（Tier-1） |
| Contracted SLA | 4 小时 |
| Route | Equinix LA1 (Los Angeles) → Equinix TY2 (Tokyo) |
| Alarm | FIBER_CUT |
| Symptom | Total loss of light on the downtown metro ring after a city water crew trenched across our duct |
| Detected at | 2026-11-30T20:54:25+00:00 |

### 检索到的手册
```text
--- sop_fiber_cut_longhaul.md ---
SOP-NET-06: Long-Haul Intercity Fiber Cut Incident Protocol
1. Scope & Symptoms
This standard operating procedure applies to complete Loss of Signal (LOS) or OTDR reflection events on long-haul / intercity DWDM spans (typically 80 km or more between regeneration sites), not metro loops inside a single metro area.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 8 Hours from physical alarm confirmation.

Primary Cause: Right-of-way excavation, railroad corridor work, or aerial span damage between cities.

3. Immediate Technical Actions
Confirm LOS on the long-haul line system, not on a metro access ring.

Dispatch a long-haul splice team to the OTDR kilometer marker; expect travel measured in hours, not city blocks.

Reroute via an alternate intercity diverse route or third-party IRU before attempting a local metro protection switch.

4. Mandatory Client Notification Cadence
Initial Alert: Within 20 minutes of confirmed long-haul span cut.

Progress Status Updates: Every 90 minutes until the intercity span is restored and BER is clean.

Tone Requirement: Technical, specifying the intercity pair (for example LAX–PHX) and that this is not a metro duct cut.

--- sop_fiber_cut_metro.md ---
SOP-NET-01: Metro Optical Fiber Cut Incident Protocol
1. Scope & Symptoms
This standard operating procedure applies to complete Loss of Signal (LOS) or Optical Time-Domain Reflectometer (OTDR) reflection anomalies detected on metro terrestrial optical routes.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 4 Hours from physical alarm confirmation.

Primary Cause: Third-party construction excavation, municipal utility strikes, or conduit shearing.

3. Immediate Technical Actions
Confirm Loss of Signal (LOS) on dense wavelength division multiplexing (DWDM) transponder ports.

Dispatch emergency fiber-splicing field teams to the identified kilometer marker via OTDR triangulation.

Attempt dynamic optical rerouting via secondary diverse duct path if protection switching is enabled.

4. Mandatory Client Notification Cadence
Initial Alert: Within 15 minutes of confirmed physical line cut.

Progress Status Updates: Every 60 minutes until fusion splicing and testing are complete.

Tone Requirement: Technical, transparent, specifying localized geographical segment and field dispatch status.
```

### 生成的邮件
> **Incident Ticket ID:** INC-REVIEW-C16
> **Impacted Circuit:** IEPL-9021-LAX-TYO
> **Current Physical Status:** Total loss of light on the downtown metro ring due to a fiber cut caused by a city water crew trenching across our duct.
> **Technical Actions Taken by NOC:**
> - Confirmed Loss of Signal (LOS) on the long-haul line system.
> - Dispatching emergency fiber-splicing field teams to the identified kilometer marker.
> - Attempting dynamic optical rerouting via secondary diverse duct path.
> **Next Scheduled Communication Time:** Updates will be provided every 60 minutes until restoration is confirmed.

## C17

### 告警和线路数据
| 字段 | 值 |
|---|---|
| Incident ID | INC-REVIEW-C17 |
| Circuit | METRO-3301-ORD-CHI |
| Client | Midwest Logistics Corp（Tier-2） |
| Contracted SLA | 6 小时 |
| Route | Coresite CHI1 → Coresite CHI2 |
| Alarm | BGP_FLAP |
| Symptom | Single eBGP neighbor cycling Idle to Established every 90 seconds on BFD timeout, advertised prefixes unchanged |
| Detected at | 2026-11-30T20:54:25+00:00 |

### 检索到的手册
```text
--- sop_bgp_session_flap.md ---
SOP-NET-08: BGP Neighbor Session Flap Protocol
1. Scope & Symptoms
Applies to a single BGP neighbor oscillating Idle/Established without evidence of a new origin or an unintended full-table leak. Prefixes we originate are unchanged. Packet loss is limited to that peering, not a global hijack.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 2 Hours from first flap after damping.

Primary Cause: Unstable far-end session, BFD timeout, or a peering interface error — not an AS-path policy leak.

3. Immediate Technical Actions
Inspect session state and last-error on that neighbor only. Do not apply a network-wide leak prefix-filter as the first step.

Enable or tighten BFD; bounce the session once after damping if the far-end is clean.

If the neighbor keeps flapping, shut that session and shift traffic to the backup peer for the same ASN. Do not treat this as a route leak or hijack.

4. Mandatory Client Notification Cadence
Initial Alert: Within 15 minutes of persistent flap (three or more resets).

Progress Status Updates: Every 30 minutes until the neighbor stays Established for 15 minutes.

Tone Requirement: Technical, naming the neighbor ASN and that originated prefixes were not leaked.

--- sop_bgp_route_leak.md ---
SOP-NET-02: BGP Flapping and Route Leak Mitigation Protocol
1. Scope & Symptoms
Applies to Border Gateway Protocol (BGP) neighbor state changes, route flapping, AS-Path hijacking, or unintended route leak anomalies causing prefix withdrawal and packet drops.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 1 Hour from anomaly detection.

Primary Cause: Upstream peer misconfiguration, peering router memory overflow, or autonomous system policy mismatches.

3. Immediate Technical Actions
Inspect BGP route-flap damping counters on border edge routers (AS-Level peering interfaces).

Apply ingress prefix-filter policies to discard leaked announcements.

If peering neighbor fails to stabilize, shut down the primary BGP session and divert transit traffic through secondary Tier-1 upstream transit provider.

4. Mandatory Client Notification Cadence
Initial Alert: Within 10 minutes of peering flap detection.

Progress Status Updates: Every 20 minutes until routing tables converge globally.

Tone Requirement: Urgent, technical, highlighting autonomous routing isolation and active traffic rerouting.
```

### 生成的邮件
> # Incident Notification
>
> **Incident Ticket ID:** INC-REVIEW-C17
> **Impacted Circuit:** METRO-3301-ORD-CHI
>
> **Current Physical Status:**
> A BGP flap has been detected between the Coresite CHI1 and Coresite CHI2 endpoints, with a single eBGP neighbor cycling between Idle and Established states every 90 seconds due to BFD timeout. Advertised prefixes remain unchanged.
>
> **Technical Actions Taken by NOC:**
> - Inspected the session state and last-error on the affected BGP neighbor.
> - Enabled BFD and bounced the session after damping.
> - Currently monitoring for stability.
>
> **Next Scheduled Communication Time:**
> You will receive the next update in 30 minutes.

## C18

### 告警和线路数据
| 字段 | 值 |
|---|---|
| Incident ID | INC-REVIEW-C18 |
| Circuit | IEPL-9021-LAX-TYO |
| Client | Goldman & Sachs Trading（Tier-1） |
| Contracted SLA | 4 小时 |
| Route | Equinix LA1 (Los Angeles) → Equinix TY2 (Tokyo) |
| Alarm | CPE_DOWN |
| Symptom | PE shows customer attachment protocol down and BFD to CPE dead, access ring and core healthy |
| Detected at | 2026-11-30T20:54:25+00:00 |

### 检索到的手册
```text
--- sop_customer_cpe_down.md ---
SOP-NET-19: Customer CPE Unreachable Protocol
1. Scope & Symptoms
Applies when the provider edge sees the customer attachment down (interface protocol down, BFD to CPE dead, or no ARP/ND) and the rest of the core and the access ring are healthy.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 4 Hours to restore the CPE or confirm the fault is on the customer side.

Primary Cause: Customer router crash, local power, or last-mile handoff — not a core fiber or IX outage.

3. Immediate Technical Actions
Confirm the PE interface and the access NID. If the ring and PE are up, do not open a metro-cut ticket.

Bounce the attachment circuit once after checking optics. Open a customer smart-hands ticket for the CPE.

If the NID is down and it is our last-mile, dispatch access tech to the building, not a long-haul splice team.

4. Mandatory Client Notification Cadence
Initial Alert: Within 15 minutes of confirmed CPE/NID down.

Progress Status Updates: Every 60 minutes until the customer LAN is reachable or the customer accepts local ownership.

Tone Requirement: Last-mile / CPE. Core and long-haul are out of scope unless proven otherwise.

--- sop_ixp_port_down.md ---
SOP-NET-20: Internet Exchange Port Down Protocol
1. Scope & Symptoms
Applies to a physical IX switch port or IX VLAN going down (link down, err-disable, or IX-side maintenance) while our core and customer attachments are up. Multiple IX peers on that port go quiet together.

2. Standard Service Level Agreement (SLA)
Standard Recovery Objective: 2 Hours to restore the IX port or shift traffic to transit / other IXs.

Primary Cause: IX switch fault, dirty optic, or IX-side maintenance — not a customer CPE or a long-haul fiber cut.

3. Immediate Technical Actions
Confirm the IX port and the IX NOC ticket. Do not dispatch a metro splice crew for a single IX handoff.

Shift outbound traffic to transit and to other IX fabrics via local-pref.

Replace the optic or move to the spare IX port if the IX NOC confirms their switch is healthy.

4. Mandatory Client Notification Cadence
Initial Alert: Within 15 minutes if public-peer destinations are impaired.

Progress Status Updates: Every 30 minutes until the IX port is up or traffic is stable on transit.

Tone Requirement: IX-port specific. Name the exchange (for example Equinix IX). Not a datacenter power event.
```

### 生成的邮件
> # Incident Notification
>
> **Incident Ticket ID:** INC-REVIEW-C18
> **Impacted Circuit:** IEPL-9021-LAX-TYO
>
> ## Current Physical Status
> The customer attachment protocol is down, and BFD to CPE is dead. The access ring and core are healthy.
>
> ## Technical Actions Taken by NOC
> - Confirmed the PE interface and access NID are operational.
> - Bounced the attachment circuit after checking optics.
> - Opened a customer smart-hands ticket for the CPE.
>
> ## Next Scheduled Communication Time
> We will provide the next update in 60 minutes.
