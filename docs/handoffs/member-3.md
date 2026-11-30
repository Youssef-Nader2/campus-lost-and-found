# M3 handoff: IAM, EBS and S3

## Current status — 2026-11-30

The user confirmed instructor and full-team approval for the project and assignment-required AWS resources. The [approval record](../member-3/PROJECT_APPROVAL_RECORD.md) documents that confirmation and the CSE363 page 8 LabInstanceProfile/LabRole alternative. Older pending-approval and profile-gate notes are historical and superseded.

### Phase 03 EBS

**Live mount and stop/start file-persistence checks passed; R4 remains partial overall.** The existing EC2 instance has one separate encrypted same-AZ 8 GiB gp3 data volume mounted at /srv/campus-lf/postgres with XFS and UUID-based fstab. The root-owned guard, remount checksum, and post-stop/start fixture check passed. The instance is stopped, the data volume remains attached with delete-on-termination disabled, the original SSH source is restored, and the root mapping is unchanged. No database/container, snapshot, restore, or S3 test was performed. See the [Phase 03 report](../member-3/PHASE_03_REPORT.md), [mount contract](../member-3/PHASE_03_EBS_MOUNT_CONTRACT.md), and sanitized [live evidence](../../evidence/member-3/phase-03/live-results.json).

### Phase 02 IAM

The existing LabInstanceProfile is associated and verified. The course page 8 alternative supersedes the earlier self-imposed narrow-role attachment gate. LabRole remains broad and was not modified; three customer-managed policy documents were denied on read, and prior simulator outcomes remain simulations only. No least-privilege or live S3 access claim is made. R3/T6 remain pending live runtime allowed/denied tests. See the [Phase 02 reconciliation](../member-3/PHASE_02_REPORT.md#course-brief-and-approval-reconciliation) and [IAM matrix](../member-3/PHASE_02_IAM_MATRIX.md).

## Remaining M3 scope

S3 privacy/versioning and controlled photo retrieval, snapshot/restore, and database/container persistence remain unimplemented. M4 should use the mounted host path only after confirming the PostgreSQL image UID/GID and should validate IMDSv2 credential delivery before relying on the attached profile from a container. M6 independently verifies cross-member acceptance. No later M3 phase is claimed complete.

## Historical Phase 01 observation

The Phase 01 read-only IAM/storage preflight recorded the project instance stopped with no profile association, only its encrypted root disk, and no project S3 bucket or snapshot. Those statements describe the observation at 2026-11-30T13:13:52Z. They are superseded for the current profile and EBS state by the later Phase 02/03 evidence. See the [Phase 01 report](../member-3/PHASE_01_REPORT.md), sanitized [preflight](../../evidence/member-3/phase-01/preflight.json), [implementation contracts](../member-3/PHASE_01_IMPLEMENTATION_CONTRACTS.md), and [test/cleanup matrix](../member-3/PHASE_01_TEST_MATRIX.md).

## M2 infrastructure coordination

Reuse the existing VPC, subnets, and EC2 instance. M3 has associated LabInstanceProfile and attached the separate data volume; do not recreate these resources. The final live M3 cleanup check independently confirmed that the instance is stopped. Recheck state and lab session before any later authorized phase. Use exact private manifests/tags and the fixed campus-lab profile in us-east-1.