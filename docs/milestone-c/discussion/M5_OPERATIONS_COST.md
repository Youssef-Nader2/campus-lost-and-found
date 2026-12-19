# M5 — Automation, monitoring and cost

## Responsibilities

Own operator workflow, scoped lifecycle scripts, monitoring signals, cost assumptions and final cleanup. Explain how a private manifest and saved host identity make the operations repeatable.

## Live demonstration

[CLI inventory](../../../scripts/check-aws.ps1) · [Guarded start](../../../scripts/start-aws.ps1) · [Guarded stop](../../../scripts/stop-aws.ps1) · [Dated cost table](../../research-cost-assumptions.md). Run preflight, authorized start and closeout from the master runbook. Show only aggregate CPU, guest memory/disk and Compose health.

## Questions and model answers

**Which AWS operations make this reusable?** The fixed-profile check reads EC2 identity/status, EBS attachment and snapshot state, and S3 baseline controls. The lifecycle scripts record temporary ingress and reverse the project-owned changes at closeout.

**Can we give an exact project bill?** No. The table is a dated model for us-east-1. The $0.0518 two-hour estimate covers compute and public IPv4; storage persists independently. The older Cost Explorer observation was account-wide.

**Cross-area — Does a successful snapshot sample-file restore prove PostgreSQL consistency?** No. The filesystem sample checks a recovered file. Logical restore checked a schema and isolated synthetic row. Full production database restoration has a different scope.

## What-if troubleshooting

If the profile reports ExpiredToken, stop, refresh the already authorized Learner Lab profile privately and rerun preflight. If closeout still fails, reconcile the private run record and only remove recorded run-owned ingress through the guarded stop.

## Design justification

Compare CLI replayability, bounded error output and private selectors with console visibility. CloudWatch distinguishes EC2 CPU/status from guest memory and disk, which are sampled locally.

## Contribution confirmation

`8f98807` workflow, `43bfd03` PowerShell native-error handling, `f48f796` operations/cost, merged through `51823f7`. Confirm the operator tasks, cost assumptions and exact scripts the student independently verified.

Record one independent explanation, one successful live step and one cross-area answer with reviewer and date. [Master runbook](../MASTER_DEMO_RUNBOOK.md) · [Contribution record](../../../CONTRIBUTIONS.md)
