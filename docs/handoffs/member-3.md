# M3 handoff: IAM, EBS and S3

## Current status — 2026-11-30

The user confirmed instructor and full-team approval for the project and assignment-required AWS resources. The [approval record](../member-3/PROJECT_APPROVAL_RECORD.md) documents that confirmation and the CSE363 page 8 LabInstanceProfile/LabRole alternative. Older pending-approval and profile-gate notes are historical and superseded.

### Phase 03 EBS

**Live mount and stop/start file-persistence checks passed; R4 remains partial overall.** The existing EC2 instance has one separate encrypted same-AZ 8 GiB gp3 data volume mounted at /srv/campus-lf/postgres with XFS and UUID-based fstab. The root-owned guard, remount checksum, and post-stop/start fixture check passed. The instance is stopped, the data volume remains attached with delete-on-termination disabled, the original SSH source is restored, and the root mapping is unchanged. No database/container or snapshot/restore test was performed in Phase 03. See the [Phase 03 report](../member-3/PHASE_03_REPORT.md), [mount contract](../member-3/PHASE_03_EBS_MOUNT_CONTRACT.md), and sanitized [live evidence](../../evidence/member-3/phase-03/live-results.json).

### Phase 04 S3

**Private S3 adapter and live host-role access passed.** One private versioned bucket uses all four Block Public Access settings, BucketOwnerEnforced ownership, and default SSE-S3. Synthetic current/prior object retrieval, presigned HTTPS retrieval, anonymous 403, and host-level LabRole put/get passed. The safe IAM list-users read was allowed, so no denied permission is demonstrated. The existing instance is stopped; the encrypted 8 GiB gp3 volume and LabInstanceProfile remain attached. M4 still needs to verify credential delivery inside its container. See the [Phase 04 report](../member-3/PHASE_04_REPORT.md) and sanitized [live results](../../evidence/member-3/phase-04/live-results.json).

### Phase 05 snapshot and restore

**T5 sample-file restore passed; R3 denied-action evidence remains incomplete.** One tagged encrypted snapshot of the dedicated data volume is retained. A temporary same-AZ encrypted gp3 clone was identified by EBS serial, mounted read-only with `nouuid,norecovery`, checksum-verified against the Phase 03 fixture, then detached and deleted. The instance is stopped, original disks/profile remain, and baseline SSH ingress is restored. No PostgreSQL or database-consistent recovery is claimed. No safe expected-deny read was found; the known simulated IAM denial is mutating and was not attempted. See the [Phase 05 final report](../member-3/PHASE_05_FINAL_REPORT.md) and sanitized [live evidence](../../evidence/member-3/phase-05/live-results.json).

### Phase 02 IAM

The existing LabInstanceProfile is associated and verified under the course page 8 alternative. LabRole remains broad and was not modified; three customer-managed policy documents were denied on read, and prior simulator outcomes remain simulations only. Phase 04 verified a host-level LabRole S3 put/get. The safe IAM list-users read was allowed, so a live denied operation remains unverified. No least-privilege or prefix-isolation claim is made. See the [Phase 02 reconciliation](../member-3/PHASE_02_REPORT.md#course-brief-and-approval-reconciliation), [IAM matrix](../member-3/PHASE_02_IAM_MATRIX.md), and [Phase 04 report](../member-3/PHASE_04_REPORT.md).

## Remaining M3 scope

Phase 04 S3 privacy, versioning, controlled photo retrieval, and host-level role access are complete. Phase 05's sample-file snapshot/restore is complete; database-consistent recovery, IAM denied-action evidence, and database/container persistence remain open. M4 should use the mounted host path only after confirming the PostgreSQL image UID/GID and should validate IMDSv2 credential delivery before relying on the attached profile from a container. M6 independently verifies cross-member acceptance. No overall assignment completion is claimed.

## Historical Phase 01 observation

The Phase 01 read-only IAM/storage preflight recorded the project instance stopped with no profile association, only its encrypted root disk, and no project S3 bucket or snapshot. Those statements describe the observation at 2026-11-30T13:13:52Z. They are superseded for the current profile and EBS state by the later Phase 02/03 evidence. See the [Phase 01 report](../member-3/PHASE_01_REPORT.md), sanitized [preflight](../../evidence/member-3/phase-01/preflight.json), [implementation contracts](../member-3/PHASE_01_IMPLEMENTATION_CONTRACTS.md), and [test/cleanup matrix](../member-3/PHASE_01_TEST_MATRIX.md).

## M2 infrastructure coordination

Reuse the existing VPC, subnets, and EC2 instance. M3 has associated LabInstanceProfile and attached the separate data volume; do not recreate these resources. The final live M3 cleanup check independently confirmed that the instance is stopped. Recheck state and lab session before any later authorized phase. Use exact private manifests/tags and the fixed campus-lab profile in us-east-1.
