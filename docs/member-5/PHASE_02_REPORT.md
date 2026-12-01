# Member 5 Phase 02 — Live Operations, Monitoring and Cost

**Date:** 2026-12-01
**Branch:** `member-5/automation-cost`
**Result:** Completed; the existing instance is stopped and the saved ingress baseline is restored.

## Execution results

| Requirement | Result | Evidence |
|---|---|---|
| Preflight and identity | **PASS.** `campus-lab` authentication succeeded as role `voclabs`; verified `us-east-1`; the private manifest matched the existing project resources. | Sanitized run below; `scripts/check-aws.ps1` output. |
| Reusable AWS operations (R7/T7) | **PASS.** The real read-only check, guarded start, monitoring reads, and guarded stop used EC2, EBS/S3 and CloudWatch operations. | Commands and expected/actual summary below. |
| Existing application and secure admin | **PASS.** Website root and `/health` returned HTTP 200 on operator-restricted TCP/8080. Admin returned HTTP 401 without authentication through a strict SSH tunnel at `127.0.0.1:18001`; public 8001 and 5432 ingress were absent. No password was retrieved or logged. | Sanitized live-validation evidence. |
| Monitoring | **PASS.** EC2 system and instance status were `ok`. Nine CPU samples in the preceding hour averaged 3.51%, with a 9.27% maximum. Seven datapoints for each EC2 status-failure metric had maximum 0. Detailed monitoring was disabled. Guest sample: 23% memory used and 2% EBS mount used. | CloudWatch CLI and strict-SSH read-only diagnostics. |
| Failure and recovery (R8/T8) | **PASS with reused evidence.** No new failure was injected. M4's prior controlled stopped-container diagnosis and guarded systemd recovery are recorded in its Phase 03 report; this run confirmed the guarded Compose, Nginx and admin services, app/database health, and UUID-mounted EBS path. Recovery remains operator-driven. | [M4 Phase 03 report](../member-4/PHASE_03_REPORT.md). |
| Invalid-input path | **PASS.** A synthetic incomplete manifest was rejected before any AWS write; no cloud operation was attempted by that start invocation. | `start-aws.ps1 -WhatIf` with a temporary private malformed manifest. |
| Cleanup and retained data | **PASS.** Services stopped, the tunnel closed, only temporary run-owned ingress removed, original single SSH `/32` baseline restored, and the pre-existing EC2 instance stopped. A second stop passed as a read-only idempotent check. | Independent post-cleanup CLI reads below. |
| Cost review | **PASS with limits.** Actual inventory and Cost Explorer were read. The observed USD 0.1178298847 is account-wide for the query window `2026-11-01`–`2026-12-01`; it cannot be attributed to this project or treated as a final invoice. | [Updated cost assumptions](../research-cost-assumptions.md). |

## Commands and observed behavior

Commands ran from the Member 5 worktree in Windows PowerShell 5.1; the scripts pin `--profile campus-lab --region us-east-1` and suppress identifiers. Expected behavior was an exact project inventory, healthy web/admin access, then stopped state with the original SSH-only ingress. Actual results matched.

```powershell
.\scripts\check-aws.ps1
.\scripts\start-aws.ps1 -StartAdmin
aws ec2 describe-instance-status --instance-ids <private-instance-selector> --include-all-instances --profile campus-lab --region us-east-1
aws cloudwatch get-metric-statistics --namespace AWS/EC2 --metric-name CPUUtilization --dimensions Name=InstanceId,Value=<private-instance-selector> --start-time <UTC-one-hour-window> --end-time <UTC-now> --period 300 --statistics Average Maximum --profile campus-lab --region us-east-1
.\scripts\stop-aws.ps1 -StopPreexistingInstance -Confirm:$false
.\scripts\stop-aws.ps1 -Confirm:$false
```

The inventory check reported one EC2 instance, two EBS volumes, and one S3 bucket; the attached data volume was encrypted, its snapshot completed, and the bucket versioning and all four public-access-block flags passed. The current bucket has 8 object versions totaling 723,342 bytes. The live stack had active guarded Compose, Nginx and admin services; the PostgreSQL EBS mount was present, two project containers were running, and the host showed 2% mount use. The website remained HTTP-only and source-restricted during the test window.

The initial guarded start attempts exposed a Windows PowerShell 5.1 native-argument bug: it removed JSON quotes from a security-group permission argument, so AWS CLI rejected the request with `Invalid JSON: Expecting property name enclosed in double quotes` before mutation. The script now passes a short-lived ACL-restricted `file://` JSON input and deletes it afterward; a synthetic AWS CLI `--dry-run` returned the expected `DryRunOperation`. A cleanup attempt then exposed an overly narrow tunnel-owner matcher that did not accept an explicitly loopback-bound `-L 127.0.0.1:18001:...` command. The stop script now recognizes that exact loopback prefix; regression checks accept both local-only forms and reject a wildcard bind. Services had already been stopped over strict SSH; ingress removal and EC2 stop had not yet run. The corrected cleanup passed.

The empty/malformed-manifest test returned the sanitized failure `Private AWS resource configuration is incomplete; no cloud operation was attempted.` No broad ingress, application rebuild, new AWS infrastructure, or destructive data operation was used. The EC2 instance was already running when this phase began, so the approved `-StopPreexistingInstance` option was used at closeout.

## Independent closeout verification

Separate read-only CLI calls after `stop-aws.ps1` verified: instance state `stopped`; exact single SSH-only baseline restored; zero public TCP/8001 and TCP/5432 rules; encrypted root and data EBS volumes still attached; encrypted snapshot still `completed`; `LabInstanceProfile` still associated; S3 versioning, server-side encryption, bucket-owner enforcement and all four public-access-block settings intact; 8 versions/723,342 bytes retained; and private run state removed. The tunnel listener was closed. A second `stop-aws.ps1` call returned PASS without changing resources.

No EC2, EBS, snapshot, S3, IAM, NAT or load-balancer resource was created or deleted. The actual data/photo set was not read into Git or changed. The existing M4 synthetic report/photo and PostgreSQL restore evidence was reused; no duplicate integration test was run.

## CLI and console tradeoffs

The pinned AWS CLI scripts make exact selectors, profile/region, errors, repeatable cleanup and sanitized evidence easy to review. The Learner Lab console is useful for a human to inspect dashboards and visual resource relationships, but its clicks are harder to reproduce and it can show sensitive identifiers. The console was not needed for this run. CloudWatch basic metrics do not provide guest memory or filesystem usage; those were sampled over strict SSH instead.

## Evidence and handoff

- [Sanitized live-validation evidence](../../evidence/member-5/phase-02/live-validation.json)
- [Private manifest field schema](aws-resources.example.json)
- [Cost assumptions and formulas](../research-cost-assumptions.md)
- [M4 controlled recovery evidence](../member-4/PHASE_03_REPORT.md)

The instance must be started only for another authorized test window. Its retained EBS and snapshot storage and versioned S3 objects can continue to incur charges while compute is stopped. For eventual teardown after all demonstrations and records are confirmed, first stop the guarded services, verify and back up required data, then separately authorize and review deletion order for the S3 versions, snapshot and EBS volumes; no teardown was performed here.
