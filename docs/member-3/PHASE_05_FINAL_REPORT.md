# Member 3 Phase 05 — snapshot, restore, and final audit

**Outcome: PARTIAL overall; T5 sample-file snapshot restore PASS.** One encrypted snapshot of the dedicated 8 GiB data volume was completed and retained. A temporary encrypted gp3 restore volume was read-only mounted, its filesystem and retained Phase 03 fixture were verified, then it was detached and deleted. The original instance is stopped, and the original data/root volumes and `LabInstanceProfile` remain attached. No database-consistent recovery is claimed.

## T5 snapshot and restore

The preflight used `campus-lab` in `us-east-1`. It confirmed the project instance was stopped, the tagged encrypted 8 GiB gp3 data volume was attached in the same AZ, the root volume was a distinct resource, no prior snapshot of the data volume existed, and the private Phase 03 fixture checksum was valid. No database or other writer was running. The root disk was not snapshotted.

| Event | UTC | Expected | Actual |
| --- | --- | --- | --- |
| Snapshot requested | 2026-11-30 17:18:21 | Tagged snapshot of data volume only | Request succeeded |
| Snapshot completed | 2026-11-30 17:19:25 | Completed and encrypted | Completed; encryption and source-volume association verified |
| Restore volume created | 2026-11-30 17:19:56 | Encrypted gp3, 8 GiB, same AZ, from this snapshot | Verified; distinct from root and original data volume |
| Guest restore check | 2026-11-30 17:27:17 | Serial-identified XFS mounted read-only; fixture SHA256 matches | Passed with `ro,nouuid,norecovery`; UUID, source, checksum and unmount verified |
| Final cleanup verification | 2026-11-30 17:31:54 | Temporary restore deleted; instance stopped; baseline retained | Passed; snapshot retained |

The restore NVMe device was selected by matching its `lsblk` EBS serial to the private restore-volume record, not by assuming its kernel device name. The mount used a unique temporary path separate from `/srv/campus-lf/postgres`; no UUID, fstab entry, original volume, or root disk was changed. The verified restore volume was detached and deleted only after the read-only fixture comparison. The tagged snapshot remains and may incur ongoing storage charges; no current billing amount was checked.

Sanitized live evidence is in [live-results.json](../../evidence/member-3/phase-05/live-results.json). The private journal retains exact resource selectors, client token, device paths, fixture checksum, and timestamps; none are included in Git.

## Commands used

Selectors, tags containing the run token, and IDs below are replaced with private placeholders. Every AWS CLI command used the fixed profile and region.

```text
aws ec2 create-snapshot --volume-id <private-data-volume> --tag-specifications <phase-05-project-tags> --profile campus-lab --region us-east-1
aws ec2 wait snapshot-completed --snapshot-ids <private-snapshot> --profile campus-lab --region us-east-1
aws ec2 create-volume --snapshot-id <private-snapshot> --availability-zone <private-instance-az> --size 8 --volume-type gp3 --encrypted --client-token <private-stable-token> --tag-specifications <temporary-restore-tags> --profile campus-lab --region us-east-1
aws ec2 attach-volume --volume-id <private-restore-volume> --instance-id <existing-project-instance> --device /dev/sdg --profile campus-lab --region us-east-1
aws ec2 start-instances --instance-ids <existing-project-instance> --profile campus-lab --region us-east-1
aws ec2 wait instance-status-ok --instance-ids <existing-project-instance> --profile campus-lab --region us-east-1
aws ec2 stop-instances --instance-ids <existing-project-instance> --profile campus-lab --region us-east-1
aws ec2 detach-volume --volume-id <private-restore-volume> --instance-id <existing-project-instance> --device /dev/sdg --profile campus-lab --region us-east-1
aws ec2 delete-volume --volume-id <verified-temporary-restore-volume> --profile campus-lab --region us-east-1
```

Guest validation used strict SSH with the previously accepted ED25519 host key. It verified the EBS serial, mounted XFS with `ro,nouuid,norecovery`, compared the file SHA256 to retained Phase 03 evidence, and unmounted before detach. The temporary exact-source SSH rule was removed; the original rule was independently verified present.

## R3/IAM denial evidence

Phase 04 already verified the live `LabRole` identity and allowed S3 put/get; its safe `iam:ListUsers` read was allowed and was not repeated. The prior policy review showed the explicit deny for `iam:AttachRolePolicy`, which is a mutating action. No safe read-only action with a supported expected denial was identified, so no live IAM `AccessDenied` was demonstrated in Phase 05. No IAM action or policy was changed. The role remains broad and is not least privilege; the denied-action portion of R3/T6 remains open.

## Final state, tests, and remaining work

- **Snapshot:** one tagged encrypted snapshot of the dedicated data volume is retained; no root snapshot was made.
- **Temporary restore volume:** detached and independently verified absent after successful restore.
- **Instance:** stopped. Original encrypted root and data volumes remain attached; data-volume delete-on-termination remains disabled; `LabInstanceProfile` remains associated.
- **Network:** temporary SSH ingress is absent and the baseline source remains.
- **Focused tests:** no application code or persistent script changed in Phase 05, so no unit suite was rerun. The Phase 04 adapter tests remain documented as 25 passing in the prior report.
- **M4–M6:** container credential delivery, deployed photo workflow, app/DB persistence, database-consistent backup/restore, independent testing, and cost review remain pending. This sample-file restore does not prove database consistency or overall assignment completion.

## Git delivery

The Phase 05 report and sanitized evidence were committed and pushed on `member-3/iam-storage`. Review PR [#2 — Member 3 Phase 05: snapshot restore and final audit](https://github.com/Youssef-Nader2/campus-lost-and-found/pull/2) is open; it has not been merged.
