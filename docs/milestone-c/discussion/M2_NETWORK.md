# M2 — Compute and networking

## Responsibilities

Own the VPC, public/private subnets, IGW routing, security-group evidence, EC2 placement and trusted SSH explanation. The private subnet is empty in the deployed design. PostgreSQL runs on the public-subnet instance inside the Compose network.

## Live demonstration

[As-built network](../../member-2/network-as-built.md) · [Compute report](../../MEMBER_2_FINAL_REPORT.md) · [External probes](../FINAL_DEMO_COMMANDS.md#monitor-and-demonstrate). From the approved workstation run the three probes. Show HTTP 200/ready on 8080, bounded direct failures on 5432 and 8001, membership of the saved operator rule, and guest bindings.

## Questions and model answers

**What makes the subnet public?** Its route table has an active default route to the attached IGW. EC2 also needs a public address, permitted traffic and a listening service. The private subnet route table has only the local VPC route.

**Why test blocked paths if the rules already say no ingress?** The network tests establish observed reachability. The rule and listener evidence identify the configured boundaries without claiming a timeout alone pinpoints a filtering layer.

**Cross-area — Why does PostgreSQL data persist when its container is replaced?** The same persistent EBS-hosted directory is bind-mounted into the replacement container. Recovery evidence confirms unchanged cluster identity and prior rows.

## What-if troubleshooting

HTTP 8080 times out after start. Privately verify the current address and source /32, EC2 status checks, rules, and `/health`. Then inspect Nginx and the loopback app through strict SSH. Never add global ingress to troubleshoot.

## Design justification

Explain why one guarded EC2 and a private subnet without NAT fit the assignment and budget. A larger or multi-AZ design improves fault isolation but requires extra resources and is outside the demonstrated deployment.

## Contribution confirmation

`37021a4` network foundation, `eb51498` compute recovery, `b9bf2f2` fingerprint handoff, merged through `cf16c1b`. The record documents a student console fingerprint handoff. Confirm the person's exact console and repository work.

Record one independent explanation, one successful live step and one cross-area answer with reviewer and date. [Master runbook](../MASTER_DEMO_RUNBOOK.md) · [Contribution record](../../../CONTRIBUTIONS.md)
