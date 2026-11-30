# Milestone A proposal: Campus Lost & Found

**Status:** Proposed design; instructor and full-team approval for the project and required AWS resources is confirmed per the user statement on 2026-11-30. Names and student IDs remain unconfirmed, and the deployed system and end-to-end acceptance are incomplete. See the [approval record](member-3/PROJECT_APPROVAL_RECORD.md).

## Problem, users and workflows

Campus lost-property information is scattered. Students and authorized lost-property staff need a shared place to report and locate items. A student can create a lost or found report with title, description, category, location, date and optional photo; users can browse, search and filter reports and open details. Authorized staff can mark an item resolved through a separate protected administrative interface. Use synthetic demo data only; institutional identity, contact/ownership workflows and public production use are outside the current local MVP.

## Design and initial architecture

FastAPI, Jinja2 and original local CSS provide the UI and JSON API; PostgreSQL stores report metadata and the local development photo adapter stores sanitized PNG/JPEG files. The proposed AWS design runs app and PostgreSQL as cooperating containers on one Linux EC2 instance, with DB port 5432 unpublished. A custom VPC has a public subnet routed through an Internet Gateway and a reserved private subnet without an IGW route. A separate same-AZ EBS data volume backs PostgreSQL; a private versioned S3 bucket stores photos using a future S3 adapter and LabInstanceProfile/LabRole. S3/IAM are outside subnets; no NAT gateway is required. The separate admin app remains loopback-only until a secure tunnel or HTTPS access design is approved and tested. The [initial architecture diagram](architecture.svg) is proposed, not as-built. See [contracts](integration-contracts.md) and [research decisions](research-summary.md).

## Preliminary cost and risks

In `us-east-1`, assume `t3.small` Linux on demand, one public IPv4, 8 GiB root + 10 GiB data EBS for a full month, 2 GiB-month snapshots, 1 GB-month S3 including versions, 1,000 PUT, 5,000 GET and 1 GB outbound. Verified EC2 + IPv4 **partial subtotals** are $0.777 for 30 compute hours and $18.648 for 720 hours; storage, requests, transfer and taxes remain unpriced, so neither figure is a total. EBS/S3 retention continues while compute is stopped. No free-tier or lab-credit assumption is made. [Cost assumptions and official sources](research-cost-assumptions.md) were checked 2026-11-29; M5 must validate actual rates and permissions. Single-instance downtime, unverified IAM/S3/EBS, public-write abuse, secure admin transport and image advisories are open risks.

## Team responsibilities

Names and student IDs are **unconfirmed placeholders** for all six members; roles below are proposed, not evidence of participation.

| Role | Name / ID | Responsibility |
|---|---|---|
| M1 | To be confirmed | Architecture, local foundation, research, proposal and contracts |
| M2 | To be confirmed | EC2, VPC, routing, security groups and network evidence |
| M3 | To be confirmed | IAM, EBS, S3, backup and recovery |
| M4 | To be confirmed | Production Docker, Compose, hardened deployment |
| M5 | To be confirmed | CLI automation, monitoring, cost and cleanup |
| M6 | To be confirmed | Independent system tests and team submission |

Names and IDs, complete as-built documentation, production deployment and cloud acceptance tests remain pending. The separate EBS data volume and IAM profile association now have live Phase 03 evidence; see the Member 3 report. Assignment requirements R1–R8 are on pp. 3–5 and test requirements T1–T8 are on p. 7.
