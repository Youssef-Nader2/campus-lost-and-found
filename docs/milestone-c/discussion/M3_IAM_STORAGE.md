# M3 — IAM and storage

## Responsibilities

Own the instance-profile, EBS and S3 explanation, verified permissions and the scope of recovery. The Phase 01 and 03 runtime checks use boto3 credentials from EC2 metadata inside the app container.

## Live demonstration

[Guest IAM demo](../GUEST_IAM_DEMO.md) · [EBS contract](../../member-3/PHASE_03_EBS_MOUNT_CONTRACT.md) · [Snapshot report](../../member-3/PHASE_05_FINAL_REPORT.md) · [S3 implementation](../../../app/storage/s3.py). During the main run, enter the trusted EC2 terminal and execute `sudo campus-lf-iam-demo`. Show the role, credential provider, HTTP 200 allowed request, HTTP 403 denied request, and overall result. Then show the XFS UUID guard, current S3 controls, fresh signed photo and historical restore result.

## Questions and model answers

**Which calls were allowed and denied?** LabRole signed an existing synthetic object's HeadObject and received HTTP 200 under s3:GetObject. The same app-session IAM GetPolicy on an attached policy returned HTTP 403 AccessDenied. The operator's CLI identity was separate.

**What did the restore actually prove?** The November 30 snapshot restore mounted a separate temporary volume read-only and matched a sample-file checksum. The December 1 logical exercise verified schema and one synthetic row. The live production dataset was never fully restored.

**Cross-area — Why can EC2 be healthy while the app is unready?** EC2 health covers the instance and underlying system. App readiness depends on its container, PostgreSQL and the migration path. Check Compose and /health separately.

## What-if troubleshooting

A photo fails with 403. Check whether the request is signed and still valid, then check the private bucket and workload identity separately using the guarded probe. A missing object, expired token or unsigned request is not evidence of an IAM denial.

## Design justification

Use the EBS versus S3 ADR for block persistence and controlled object access. Explain instance-profile rotation versus embedded access keys, and why the lab-provided role demonstrates one boundary while remaining broader than the app needs.

## Contribution confirmation

`7424e43` IAM review, `70a99f1` EBS guard, `6395122` S3 adapter, `7fb2c92` snapshot audit, merged through `627827c`. Phase 01 `f7d5b78` is separate. Confirm actual S3 and snapshot participation, which the original individual log leaves open.

Record one independent explanation, one successful live step and one cross-area answer with reviewer and date. [Master runbook](../MASTER_DEMO_RUNBOOK.md) · [Contribution record](../../../CONTRIBUTIONS.md)
