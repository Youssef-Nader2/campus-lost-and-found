# Member 3 Phase 03 — EBS data-volume mount contract

**Live result: mounted and verified.** The approved project instance has one separate encrypted 8 GiB gp3 data disk mounted as XFS at /srv/campus-lf/postgres. The stable mount uses the filesystem UUID, a root-owned UUID record, and a fail-closed guard. The volume and synthetic fixture survived an EC2 stop/start. The instance is stopped and the original SSH ingress rule is restored. See the [Phase 03 report](PHASE_03_REPORT.md) and sanitized [live evidence](../../evidence/member-3/phase-03/live-results.json).

## Selected storage contract

| Setting | Contract | Live result |
| --- | --- | --- |
| Volume | Separate 8 GiB encrypted gp3 data volume in the exact instance AZ. | Attached to the existing project instance; deletion on termination is disabled. |
| Filesystem | XFS; never force-format. | The exact blank attached EBS whole disk was positively identified and formatted once without force. |
| Mount point | /srv/campus-lf/postgres. | Mounted and verified after guest setup and after EC2 stop/start. |
| Stable mount key | UUID-based fstab entry and root-owned /etc/campus-lf/postgres-data-volume.uuid. | Installed; exact device UUID matched the mounted disk and fstab entry. |
| Startup safety | Root-owned guard verifies expected UUID, mount target, and XFS type before database startup. | Installed at /usr/local/sbin/campus-lf-ebs-guard.py; passed after restart. |
| Database owner | M4 selects PostgreSQL image and verifies numeric UID/GID before ownership changes. | No PostgreSQL container or ownership change was made. |

On Nitro instances, the requested attachment path may not equal the Linux NVMe path. The disk was selected by exact EBS volume serial and rejected unless uniquely matched, a whole 8 GiB disk, not the root disk, and without children, mounts, signatures, or holders. AWS documents [identifying EBS NVMe volumes](https://docs.aws.amazon.com/ebs/latest/userguide/identify-nvme-ebs-device.html) and [making an EBS volume available](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-using-volumes.html).

## Mount and persistence checks

The fstab entry is one UUID-based XFS row for /srv/campus-lf/postgres using defaults,nofail 0 2. The empty mountpoint was created before findmnt --verify; after correcting this ordering, validation passed. The guard verifies one root-owned UUID record, a mounted target, matching filesystem UUID, and XFS. It emits generic status only and does not print UUIDs.

A synthetic proof file was created only on the EBS mount. After sync, the volume was unmounted and remounted; the checksum matched. EC2 was stopped and independently confirmed stopped, then the same instance was started. Both health checks became ok; strict SSH reused the locally trusted ED25519 host key. The guard and fixture checksum passed again. This proves file-level EBS persistence through remount and instance stop/start only. It does not prove PostgreSQL, container recreation, snapshot consistency, or restore.

## M4 contract

M4 may bind the host path to the selected PostgreSQL data directory only after confirming the image's numeric UID/GID. Use long Compose bind syntax with create_host_path: false; make service startup depend on the EBS mount and invoke /usr/local/sbin/campus-lf-ebs-guard.py before PostgreSQL starts. Do not recursively change ownership until the runtime UID/GID is known. Test that startup fails closed if the EBS mount is absent.

The pre-provisioned LabInstanceProfile remains attached as the assignment page 8 AWS Academy alternative. M4 must validate the real credential-provider behavior and IMDSv2 hop-limit constraints before relying on role credentials from a container. The role was not modified and is not least privilege.

## Scope boundaries

The separate EBS volume is retained and must not be deleted or replaced. The EC2 instance is stopped. The root volume and mapping were independently verified unchanged. The original SSH source is restored. No snapshot, S3 bucket, database, container, public application endpoint, or IAM policy was created or modified. Snapshot/restore and database/container persistence remain in their assigned later phases.