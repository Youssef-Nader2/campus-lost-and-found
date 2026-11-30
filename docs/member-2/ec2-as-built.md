# Member 2 EC2 as built

**Last verified run: 2026-11-30.** The Phase 03 guest bootstrap and Phase 04 network validation passed on the existing project instance. The instance was stopped during cleanup and its encrypted root volume was retained. This is a historical observation, not a claim about its live state today; Phase 05 made no AWS writes, and its optional read-only check did not yield a retained result.

| Property | Verified value |
| --- | --- |
| Instance | One existing project instance; `t3.small`; Amazon Linux 2023; x86-64; `us-east-1a`; custom public subnet |
| Root storage | One attached, retained 8 GiB encrypted `gp3` root volume; delete-on-termination was enabled |
| Bootstrap | Cloud-init completed without recorded error markers; Docker package installed, service enabled and active; `docker ps` succeeded with no containers |
| Metadata | IMDSv2 required; endpoint enabled; hop limit 1 |
| Instance profile | None attached in the recorded final verification |
| Ingress | Baseline inbound rule was one TCP/22 rule from the privately approved source `/32`; no HTTP, PostgreSQL 5432 or admin 8001 ingress |
| Address | Temporary public IPv4 was present while running; there is no project Elastic IP. A later start may assign a different public address. |
| Final cleanup observation | Instance stopped; temporary EC2 Instance Connect ingress absent; original SSH source restored; no temporary positive-control listeners; root volume preserved. Result captured at `2026-11-30T11:43:35.063410Z`. |

The guest identity was obtained through the signed-in EC2 console and pinned before strict SSH validation. No host fingerprint, source address, local key path or credential is published here. Docker readiness is not an application deployment: no project container, web endpoint, database service or admin endpoint was deployed or tested on EC2.

The evidence and private project manifest contain exact resource identifiers. Operators should match ownership tags and those private records before acting; do not identify or recreate the instance by name alone. See the [combined Phase 03–04 report](../reports/member-2/PHASE_04_REPORT.md), [sanitized Phase 03 result](../../evidence/member-2/phase-03/direct-console/phase03-result-5364c448ba30.json), [sanitized Phase 04 result](../../evidence/member-2/phase-03/direct-console/phase04-result-e295a81c994f.json), and [operator runbook](network-recovery-and-cleanup.md).

M3 owns any separately approved instance-profile integration, dedicated same-AZ data volume, snapshot/restore and private S3. The root disk is not the dedicated application data volume. M4 owns deployment and must obtain review for any public HTTP exposure; ports 5432 and 8001 must remain unpublished. No NAT gateway, EIP, additional EC2 instance or S3 bucket was created by M2.
