# Member 2 Phase 01 report

Date: 2026-11-29. **Status: PASS for the authorized read-only preflight and proposed plans; deployment and live traffic tests are pending.** This phase made no AWS resource changes and did not initiate Phase 02.

## Repository baseline and scope

PR #1 was observed merged at `4ecf7af816d098b7bc5d2dba5d19f0ebd95dbad9`; reviewed Member 1 head `e300ab5acf1f57482a3323d4d50f4e5e64bb1e1c` was verified as an ancestor of fetched `origin/main`. The Member 2 remote branch started at `707203abfbb6172ee72472a20b3bf502678bf19d`, 23 commits behind and with no commits ahead of main. It was fast-forwarded locally to merged main in a separate linked worktree, preserving the original running demo and unrelated untracked evidence. No other branch was changed. The implementation and evidence commit is `25e4c8fd1d1e3b6eae704b6dbff86556d8bc0708`; its normal push succeeded and `git ls-remote` confirmed the same remote head before this report was committed.

Reviewed local `AGENTS.md`, the CSE363 assignment and confirmed blueprint, Member 1 final and integration reports, architecture, traceability, integration contracts, security design, ADRs, and M2 handoff. The assignment permits `us-east-1`, describes four-hour lab sessions and the restricted lab role, and indicates EBS and S3 can persist after sessions. Actual credit, team/instructor approval, allowed image/type, quotas and launch permissions remain unverified. Existing default resources are not part of the proposed project deployment.

## Commands and actual results

`git fetch origin`, `gh pr view 1` (merge state), `git merge-base --is-ancestor` (reviewed head), divergence inspection, worktree creation, and `git merge --ff-only origin/main` succeeded. The implementation `git commit`, `git push origin member-2/aws-compute-networking`, and `git ls-remote origin refs/heads/member-2/aws-compute-networking` each returned exit code 0. AWS CLI 2.42.5, uvx 0.13.10 and OpenSSH for Windows 9.5p2 were available.

All 13 read-only AWS operations in the [inventory](../../../evidence/member-2/phase-01/aws-inventory.json) returned exit code 0 using `--profile campus-lab --region us-east-1 --no-cli-pager --output json`; inherited credential/profile overrides were removed and metadata fallback disabled. The exact commands, projections and in-memory redaction are in the [inventory script](../../../evidence/member-2/phase-01/aws-inventory.py); [source provenance](../../../evidence/member-2/phase-01/source-provenance.md) lists the operations. STS role: `voclabs`. No credentials, account IDs, raw identity identifiers, unrelated resource identifiers, or key material were recorded.

Actual sanitized results: six available AZs; one default VPC, six subnets, one route table, one attached internet gateway, one security group and zero EC2 instances; no inspected VPC or subnet CIDR overlaps `10.0.0.0/16`. All six subnets have auto-public IPv4 enabled. The security group inventory had zero world-open ingress rules covering 22, 80, 5432 or 8001; this is not a connectivity test. One RSA key pair exists, but possession is unverified. `LabInstanceProfile` contains `LabRole`; attachment permissions and policies were not established. `t3.small` is offered in `us-east-1a`, `b`, `c`, `d`, and `f`; `us-east-1a` is proposed. The returned public Amazon Linux 2023 x86-64 image is `ami-0ba6f88277b01a779`; recheck before use. No AWS API write, dry-run creation, instance start/stop, IAM change or credential modification was performed.

The native AWS Knowledge tool `mcp__aws_knowledge__aws___search_documentation` returned [official internet gateway documentation](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Internet_Gateway.html), [T3 specifications](https://aws.amazon.com/ec2/instance-types/t3/) and [AL2023 IMDSv2 guidance](https://docs.aws.amazon.com/linux/al2023/ug/imdsv2.html). Documentation MCP results do not establish account state; actual account inventory was from the CLI.

## Decisions, cost and handoffs

The proposed R1/R2 layout uses a custom `10.0.0.0/16` VPC, public `10.0.1.0/24` and private `10.0.2.0/24`, explicit route tables, an internet gateway on the public default route, no direct private internet route and no NAT gateway. One public-subnet EC2 instance is proposed. SSH would be limited to an approved student `/32`; HTTP 80 would be limited to approved synthetic-demo sources only after release. No public 5432, 8001 or independent 8000 ingress is planned. PostgreSQL stays on internal Docker networking and admin on loopback. M3 owns the same-AZ EBS/storage integration; M4 confirms application port mapping, database service and admin transport; M6 independently verifies actual T6 allowed and blocked paths. None of these proposed resources, rules or traffic tests exists as a result of this phase.

The documented illustrative cost is $2.347 for 30 instance/IP hours or $20.218 for 720 hours, with 8 GiB root plus 10 GiB data gp3 retained for a month, 2 GiB-month snapshots and a small example S3 workload. These are known-item subtotals, not complete quotes: transfer, taxes, T3 excess CPU credits and other costs are excluded; rates and usage require M5 review. The AWS T3 product page and another AWS example differ on the hourly figure, as noted in the cost plan. Current credit is unknown; no free tier or available credit is assumed.

## Deliverables and validation

Files created by this phase:

- [AWS preflight](../../member-2/aws-preflight.md)
- [Network plan](../../member-2/network-plan.md)
- [EC2 bootstrap plan](../../member-2/ec2-bootstrap-plan.md)
- [Network test plan](../../member-2/network-test-plan.md)
- [Resource, cost and cleanup plan](../../member-2/resource-cost-and-cleanup-plan.md)
- [Proposed Mermaid diagram source](../../member-2/network-diagram.mmd)
- [Sanitized AWS inventory](../../../evidence/member-2/phase-01/aws-inventory.json), [inventory script](../../../evidence/member-2/phase-01/aws-inventory.py), and [source provenance and AI attribution](../../../evidence/member-2/phase-01/source-provenance.md)
- This final report, committed separately from the implementation.

Python `ipaddress` validation passed: both proposed /24s are contained by the /16 and do not overlap one another. Local links and diagram source structure were checked successfully; the Mermaid source was inspected but not rendered. The 13 recorded checks were validated as PASS. A scan of the phase files for common credential/private-key, raw identity, account-number and email patterns found no matches; this is not proof that all possible sensitive data is absent. `git diff --cached --check` passed for the implementation, and its staged list contained only the nine intended phase files. Network paths, application endpoints, live SG behavior, deployment, and recovery remain untested.

Before Phase 02, obtain separate authorization and applicable instructor/team approvals; confirm lab credit, region/AMI/type restrictions, capacity and quotas; recheck credentials, pricing, AZ offerings and CIDR overlap; privately confirm the authorized SSH `/32`, key possession and demo CIDRs; coordinate M3/M4/M5/M6 responsibilities, data retention and costs. A read permission does not establish creation permission. Do not change IAM or bypass a lab denial.
