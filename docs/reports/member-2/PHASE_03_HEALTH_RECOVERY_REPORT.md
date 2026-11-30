# Member 2 Phase 03 Health-Gate Recovery Report

**Date:** 2026-11-30 (Africa/Cairo)
**Starting branch commit:** `7d19457bebf899b2d84c76585f37ad1b6f10539f` (matched the fetched remote before these edits).
**Outcome:** **BLOCKED — Phase 03 did not pass. Phase 04 was NOT STARTED. The existing instance is STOPPED and independently verified.**

## Scope and prior result

This recovery followed the supplied Phase 03/04 health-gate instructions on the existing member-2/aws-compute-networking branch and linked worktree. The CSE363 project brief was not available in the repository or the checked course materials; unrelated course assignments were not substituted. The previous Phase 03 report and private lifecycle journal were reviewed.

The previous authorized validation window ended after its 180-second health wait with system status ok and instance status initializing. That was an inconclusive readiness timeout. The instance was stopped and independently verified then. No trusted guest SSH host key, authenticated guest login, or live bootstrap validation was established in that window.

During a later read-only recheck, the exact journal-owned instance was found running after an additional StartInstances event had occurred. CloudTrail showed the event at **2026-11-29 23:28:32 UTC** (2026-11-30 01:28:32 Africa/Cairo); the actor is withheld. At that time, the observed instance, system, and attached-volume health statuses were ok. The latest system log contained a bootstrap completion marker but no trusted guest host fingerprint or public-key block. Serial Console access was enabled at the account level, but no serial session or ephemeral key submission occurred. These observations do not satisfy guest identity or bootstrap acceptance.

Using the prior explicit stop authorization, the existing instance was stopped. A later independent describe confirmed stopped at **2026-11-29 23:57:18 UTC** (2026-11-30 01:57:18 Africa/Cairo). The instance and its root volume were preserved; nothing was terminated. No new start was performed during this recovery work. Since the instance is currently stopped, current EC2 instance/system status checks were not treated as a failed running health check.

## Read-only live checks

The fresh profile-pinned preflight passed **15 of 16** checks. Identity matched the Learner Lab role voclabs; project VPC, DNS attributes, subnets, internet gateway, routes, instance inventory, security-group inventory, key-pair metadata, t3.small offering, instance type, and candidate Amazon Linux 2023 image checks passed. The optional EC2 vCPU service-quota lookup returned AccessDeniedException; it was not bypassed and no permission was changed. Details are in [preflight-live.json](../../../evidence/member-2/phase-03/health-recovery/preflight-live.json).

A fresh exact-target describe confirmed the instance is stopped. The attached root volume remains encrypted, 8 GiB, gp3, and in-use; the volume health status is ok. Sanitized current-state evidence is in [post-stop-live.json](../../../evidence/member-2/phase-03/health-recovery/post-stop-live.json). Its health-check field is explicitly “not evaluated” because the instance was stopped.

All AWS CLI operations used --profile campus-lab --region us-east-1 --no-cli-pager --output json; inherited AWS_* environment overrides were removed and CLI history was checked. Resource identifiers, addresses, raw identity data, credentials, tokens, and raw console output are withheld.

| Read-only command or operation | Result |
|---|---|
| python -B evidence/member-2/phase-03/preflight.py (fresh output path; profile/region pinned by the script) | PASS for all mandatory topology/ownership checks; one optional quota read failed with AccessDeniedException. |
| aws sts get-caller-identity --profile campus-lab --region us-east-1 --no-cli-pager --output json | PASS; expected role voclabs; identity values withheld. |
| aws ec2 describe-instances --instance-ids \<private-journal-target\> --query 'Reservations[].Instances[]' --profile campus-lab --region us-east-1 --no-cli-pager --output json | PASS; exact owned instance returned stopped. |
| aws ec2 describe-volumes --volume-ids \<private-journal-root\> --query 'Volumes[0]' --profile campus-lab --region us-east-1 --no-cli-pager --output json | PASS; encrypted gp3 root remains attached and in-use. |
| aws ec2 describe-volume-status --volume-ids \<private-journal-root\> --query 'VolumeStatuses[0]' --profile campus-lab --region us-east-1 --no-cli-pager --output json | PASS; volume health ok. |
| CloudTrail LookupEvents (read-only; exact resource filter withheld) | PASS; reconciled the StartInstances event time stated above; actor and resource identifiers withheld. |
| aws service-quotas get-service-quota --service-code ec2 --quota-code L-1216C47A --profile campus-lab --region us-east-1 --no-cli-pager --output json | FAIL; AccessDeniedException. |

The preflight and exact-target reads were performed through the project’s Python wrappers, which append the listed profile, region, pager, and output arguments. CloudTrail lifecycle reconciliation was also read-only; no actor or address is included here.

## Cost projection and session gate

The private journal accounts for **3,336.33 conservatively padded running seconds** across recorded historical intervals. The updated cumulative known-cost projection is **USD 0.8368** for the historical intervals, the retained root volume through an additional 30 days, two possible future 15-minute windows plus one minute per start, and a USD 0.15 uncertainty buffer. This remains below the USD 1 cumulative cap, but it is an estimate rather than billing data or a spend guarantee.

The previously reported dashboard reading is no longer treated as current. The current available credit and remaining session minutes have not been freshly supplied, so no additional start is authorized by this report. A new Phase 03 window requires fresh dashboard values and explicit approval. Phase 04 remains conditional on every mandatory Phase 03 check passing and sufficient time, credit, and stop margin.

## Local health-gate changes

The scoped implementation now polls both exact-instance EC2 system and instance status every 15 seconds, and checks attached EBS health where available. Empty/missing status and initializing remain pending; impaired health or failed details stop the gate. The wait is bounded to eight minutes inside the phase deadline and preserves a seven-minute final reserve for diagnostics, validation, stopping, and independent verification. Requests and local subprocesses have explicit timeouts.

A bounded Serial Console boot diagnostic can run alongside health polling. It verifies the AWS-published us-east-1 Serial Console endpoint fingerprint before submitting a temporary local key, uses strict host checking, and removes temporary key files during cleanup. This connection path was not exercised in this recovery. The AWS endpoint fingerprint is not evidence of the guest SSH fingerprint. Guest SSH remains blocked until trusted guest host-key material is obtained and matched.

The strict guest check now requires allowlisted results for AL2023/x86_64, uptime, cloud-init state and log-error marker count, the bootstrap completion marker, Docker package and enabled/active service state, daemon version/info and container count, CPU/memory, root filesystem size, and filesystem type. No live SSH or guest check was run in this recovery. Historical cost accounting also accepts a specifically marked unreconciled running interval while retaining conservative billing padding.

## Local verification

Command:

    python -m pytest -q infra\member-2\test_compute_recovery.py infra\member-2\test_compute.py

Result: **PASS — 48 passed in 1.35s.** The scoped tests cover delayed/missing health responses, impaired health, expired credentials, bounded deadlines, serial-diagnostic concurrency, host-key mismatch, strict bootstrap output, lifecycle cleanup failures, and conservative cost intervals. No unrelated tests were added or run.

## Phase result and next step

**Phase 03: BLOCKED.** The previous health gate timed out while instance status remained initializing. A later running observation reached ok system/instance/EBS status, but trusted guest identity, strict SSH, and guest/bootstrap validation were not completed. These missing mandatory checks prevent a Phase 03 PASS.

**Phase 04: NOT STARTED.** It remains gated on a full Phase 03 PASS. No Phase 04 report is created. The existing instance remains stopped and preserved.

Before any further start, supply the current Learner Lab available credit and remaining session minutes and explicitly authorize one new Phase 03 window of at most 15 minutes. If Phase 03 passes, Phase 04 can use at most 15 minutes only if its fresh time/credit check still leaves the required safety and cleanup margin. No automatic retry is permitted.

Official references consulted:

- [AWS CLI instance-status-ok waiter](https://docs.aws.amazon.com/cli/latest/reference/ec2/wait/instance-status-ok.html)
- [AWS CLI system-status-ok waiter](https://docs.aws.amazon.com/cli/latest/reference/ec2/wait/system-status-ok.html)
- [EC2 status checks](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/monitoring-system-instance-status-check.html)
- [EC2 Serial Console connection](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/connect-to-serial-console.html)
- [EC2 Serial Console access configuration](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configure-access-to-serial-console.html)
- [EC2 connection prerequisites and host-key verification](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/connection-prereqs-general.html)

OpenAI Codex assisted with the bounded local changes, tests, read-only AWS checks, and this report. No work by other team members is asserted.
