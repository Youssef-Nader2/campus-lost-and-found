# Member 3 Phase 03 — EBS data volume and mounting report

**Outcome: PASS for the live EBS mount and stop/start file-persistence validation. R4 remains PARTIAL overall.** The existing project EC2 instance has a dedicated encrypted 8 GiB gp3 data volume mounted as XFS at /srv/campus-lf/postgres by filesystem UUID. The fail-closed guard passed before and after an EC2 stop/start. A synthetic file checksum matched after an unmount/remount and after the instance restart. The EC2 instance is stopped, the original SSH ingress source is restored, the data volume remains attached, and the LabInstanceProfile association is present.

## Approval and course alignment

The [project approval record](PROJECT_APPROVAL_RECORD.md) documents the user's confirmation that instructor and full-team approvals cover the CSE363 project scope and required AWS resources. The course brief's page 8 LabInstanceProfile/LabRole alternative supersedes the former self-imposed requirement for a separate least-privilege role before associating a profile. The existing role was not modified and is not represented as least privilege. The earlier Phase 02 report is preserved as a historical record with a [course-brief reconciliation](PHASE_02_REPORT.md#course-brief-and-approval-reconciliation).

The operational window was limited to the user's newly authorized 60-minute window, subject to an active lab and cleanup reserve. This report records AWS state from final independent reads; it does not claim a live dashboard credit value or actual billed cost.

## Live work performed

All AWS CLI calls used the fixed campus-lab profile and us-east-1. Exact instance and volume selectors, source addresses, key material, host-key fingerprint, filesystem UUID, checksum, and client token remain in restricted local files and are omitted from Git.

- Reconciled the exact tagged project instance and existing storage before writing. The inventory had the existing root disk and no separate application data disk. Inventory showed only the existing root disk and no separate application data volume, so one encrypted 8 GiB gp3 volume was created in the instance's Availability Zone, tagged for this phase, and attached once. That same volume was reused for all guest work and was not recreated. It has DeleteOnTermination=false; the root mapping is unchanged.
- Associated the pre-provisioned LabInstanceProfile once. Fresh AWS reads confirmed the association and profile name.
- Reused the previously trusted ED25519 host key. Its stored fingerprint matched the locally retained approved handoff. SSH used strict host-key checking and the existing private key. No new host key was accepted and no key scan was used.
- Opened a temporary SSH ingress source under the user's prior authorization, verified that rule, then restored the previously saved source. A fresh security-group-rule read confirmed restoration.
- Before formatting, mapped the exact attached EBS volume serial to one guest whole disk and proved that disk was not the root disk, had no partitions, mounts, holders, or filesystem signatures, and had the expected capacity. XFS was formatted once, without force. The device was not formatted again during recovery.
- Created the mountpoint before validating the fstab entry, installed one UUID-based XFS fstab row, and verified it with findmnt --verify. Installed the root-owned UUID file and fail-closed mount guard, mounted the volume, and verified the exact mount target, XFS type, and UUID-to-device match.
- Wrote a synthetic persistence fixture only on the mounted filesystem, synced it, unmounted and remounted the volume, and verified the fixture checksum. Stopped and independently verified the EC2 instance; then started the same instance, waited for both EC2 health checks, and used strict SSH with the same trusted ED25519 key. The guard, UUID mount, fstab entry, and fixture checksum passed again after restart.
- Stopped the instance after validation and independently read stopped. Final reads confirmed that the encrypted gp3 data volume remains attached in the same AZ with deletion on instance termination disabled, the root mapping is unchanged, the LabInstanceProfile remains associated, and the original SSH source is restored.

Sanitized final AWS and guest results are in [live-results.json](../../evidence/member-3/phase-03/live-results.json). The initial read-only denial and earlier local-only evidence remain in [preflight.json](../../evidence/member-3/phase-03/preflight.json) as historical evidence; they do not describe the final live state.

## Recoverable issues and resolution

The first guest setup attempted findmnt --verify before creating the empty mountpoint directory. That ordering failed validation and the setup safely restored the previous fstab; it did not mount the volume, write the fixture, or repeat formatting. I reproduced the failure with the same fstab candidate before and after creating the empty mountpoint. After correcting the order, findmnt --verify passed and the rest of the workflow completed.

A diagnostic initially treated a null lsblk mountpoint field as a mounted device; its filter was corrected to ignore non-string empty values. No formatting or mount decision relied on that incorrect diagnostic. A local stop wrapper also treated AWS's expected nonzero DryRunOperation response as failure; the response was classified correctly, and the actual authorized stop then succeeded. These were local workflow issues, not AWS permission denials.

## Requirements and handoff

| Requirement | Phase 03 result | Remaining acceptance |
| --- | --- | --- |
| R4 — dedicated EBS, mount and recovery | **PARTIAL.** Dedicated encrypted same-AZ volume, UUID mount, guard, fstab validation, remount checksum, and EC2 stop/start fixture persistence passed. | M4/M6 must prove a meaningful PostgreSQL record survives container recreation and feasible restart. Snapshot/restore remains pending until its assigned phase and separate safe scope. |
| T3 — persistence | **PARTIAL.** Synthetic file persisted through unmount/remount and EC2 stop/start. | Container recreation and database-level persistence have not been tested. |
| T5 — snapshot and restore | **PENDING.** No snapshot was created in this phase. | Later authorized, database-consistent snapshot and restore to a separate volume, with original data retained. |
| R3/T6 — IAM | **PARTIAL.** LabInstanceProfile association passed under the page 8 course alternative. | Do not call LabRole least privilege. Live runtime allowed and denied operations against the later S3 integration remain untested. |
| R5 — S3 | **PENDING.** No bucket or object was created. | Continue in the assigned phase with private access, versioning, and controlled retrieval. |

### M4 handoff

M4 can use /srv/campus-lf/postgres as the host-side persistent mount. Keep PostgreSQL startup behind the root-owned guard, use Compose bind syntax with create_host_path: false, and confirm the selected PostgreSQL image's numeric UID/GID before changing ownership. No PostgreSQL process or container has been deployed. LabInstanceProfile is associated on the instance; M4 must validate the approved lab role's actual credential behavior and the IMDSv2 hop-limit interaction without broadening IAM. See the [M4 handoff](../handoffs/member-4.md).

## Cost and lab restrictions

AWS's EBS pricing page gives an example rate of USD 0.08 per GB-month for gp3 in a region with that rate, bills provisioned storage by the second with a 60-second minimum, and includes baseline gp3 performance. At that example rate, the 8 GiB volume is approximately USD 0.64 per 30-day month before credits, taxes, or other account-specific adjustments. This is a planning estimate, not an account bill or a claim that credits covered the charge. The volume continues to incur storage charges while retained, including while EC2 is stopped. See [AWS EBS pricing](https://aws.amazon.com/ebs/pricing/).

The lab exposed access limits during the earlier IAM review, including three customer-managed policy reads denied. The profile association and this EBS workflow were allowed through the pinned approved lab profile. No IAM policy, role, or principal was created or changed. No AWS permission restriction was bypassed.

## Verification commands

Commands below show the operation forms with private selectors and values replaced by placeholders. All AWS commands used --profile campus-lab --region us-east-1.

    aws sts get-caller-identity --profile campus-lab --region us-east-1 --no-cli-pager --output json
    aws ec2 describe-instances --instance-ids <private-journal-target> --profile campus-lab --region us-east-1 --no-cli-pager --output json
    aws ec2 describe-volumes --volume-ids <private-phase-volume> --profile campus-lab --region us-east-1 --no-cli-pager --output json
    aws ec2 describe-iam-instance-profile-associations --filters Name=instance-id,Values=<private-journal-target> --profile campus-lab --region us-east-1 --no-cli-pager --output json
    aws ec2 create-volume --availability-zone <verified-instance-az> --size 8 --volume-type gp3 --encrypted --client-token <private-stable-token> --tag-specifications <sanitized-project-phase-tags> --profile campus-lab --region us-east-1
    aws ec2 attach-volume --volume-id <private-phase-volume> --instance-id <private-journal-target> --device /dev/sdf --profile campus-lab --region us-east-1
    aws ec2 associate-iam-instance-profile --instance-id <private-journal-target> --iam-instance-profile Name=LabInstanceProfile --profile campus-lab --region us-east-1
    aws ec2 start-instances --instance-ids <private-journal-target> --profile campus-lab --region us-east-1
    aws ec2 stop-instances --instance-ids <private-journal-target> --profile campus-lab --region us-east-1
    aws ec2 describe-security-group-rules --filters Name=group-id,Values=<private-project-security-group> --profile campus-lab --region us-east-1 --no-cli-pager --output json
    aws ec2 modify-security-group-rules --group-id <private-project-security-group> --security-group-rules <private-SSH-rule-and-saved-source> --profile campus-lab --region us-east-1

Guest operations used strict SSH with the existing trusted known-hosts file. The target and key paths are private. Operations included exact NVMe serial inventory, non-forced one-time mkfs.xfs on the verified blank data disk, UUID/fstab installation, findmnt --verify, guard execution, mount/remount, sync, checksum comparison, and post-start revalidation. No PostgreSQL deployment or ownership change was performed.

## Local verification and delivery

The Member 3 regression suite passed 34 tests, the Member 2 regression suite passed 74 tests, and Python compilation passed; commands and counts are in [local-tests.json](../../evidence/member-3/phase-03/local-tests.json). The phase changes are committed and pushed normally to member-3/iam-storage, and the remote branch head was verified to match the local head after push. No merge was performed.