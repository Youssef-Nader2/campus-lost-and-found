# Member 3 Phase 01 — IAM and storage contracts

**Status:** design contract for later approved phases. Nothing in this document claims IAM, EBS data-volume, or S3 implementation. The latest read-only observation is in the [Phase 01 report](PHASE_01_REPORT.md).

## Integration boundary

M1's current `PhotoStorage` contract is `put(bytes) -> key`, `read(key) -> bytes | None`, `delete(key)`, and `exists(key)`. Existing object keys are generated as `reports/<32 lowercase UUID hex>/photo`. The API does not accept or return a raw `photo_key`; callers use a report ID. The present adapter is local storage. Keep that contract and its image validation, cleanup/compensation and failure behavior when an S3 adapter is later implemented. The database and object store do not share a transaction, so ambiguous commit outcomes need the existing reconciliation behavior; do not eagerly remove an object when commit outcome is uncertain.

The current public photo route resolves a report ID to its stored key and streams the image through the application. This keeps S3 private and hides keys, but the route itself is public today. M1/M4 must decide whether course acceptance requires an authenticated or short-lived-link authorization change before production; a private bucket alone does not authorize the public application route. If presigned links are chosen, their duration, cache behavior, logging and revocation limits need a reviewed API contract. Never put an S3 key or credentials in a browser response.

## R3 — IAM actors and permissions

| Actor | Desired access | Resource scope and explicit limits | Current evidence |
| --- | --- | --- | --- |
| Student / public browser | Use the public application API; receive a photo only through its report route under the agreed API authorization rules. | No AWS principal or credentials in the browser; no direct S3 calls, bucket listing, object-key input or ACL operations. | API contract is local; cloud deployment and authorization behavior remain pending. |
| Application runtime on EC2 | Use the instance profile's temporary role credentials for the photo adapter. | `s3:GetObject`, `s3:PutObject`, and `s3:DeleteObject` on `<approved-bucket-arn>/reports/*`. `HeadObject`/`exists` should be covered by `s3:GetObject`. No `s3:ListBucket` is needed when the database supplies the generated key. Do not grant `s3:GetObjectVersion`, `s3:DeleteObjectVersion`, bucket configuration, IAM, EC2, KMS administration, or public ACL actions to the app role. | No profile is attached to the existing instance. A read-only simulation of four S3 actions on `*` returned `allowed` for LabRole; this is not live authorization or proof of prefix access. |
| Application administrator | Use the existing app's administrative status workflow and any separately reviewed photo view. | Application authorization only. No AWS console/API credentials are placed in the admin UI or app configuration. | Current admin route is local and isolated; cloud deployment is pending. |
| Student / infrastructure operator | Use the fixed Learner Lab profile for specifically approved, tagged infrastructure work and read-only verification. | No AWS writes in Phase 01. Future role/profile, EBS, snapshot and bucket operations must be restricted to this project and individually authorized. Never infer `iam:PassRole`, profile-association, EBS, bucket-policy, KMS or cleanup rights from an S3 simulation. | Identity, role/profile presence and read-only inventory succeeded. Operator write permissions were not tested or established. |

The educational lab's `LabRole` and `LabInstanceProfile` are available. The role has seven attached managed policies and no inline policies at the latest observation. Policy names and documents were not retained in the sanitized evidence. The existing EC2 instance has no instance profile. The `LabRole` simulator returned `allowed` for `s3:ListBucket`, `s3:GetObject`, `s3:PutObject` and `s3:DeleteObject` with resource `*`. This says nothing about actual bucket policies, object-prefix constraints, account/organization controls, live access, or whether the operator can attach the profile. Simulated allows are not permission to proceed with writes.

For actual deployment, request or use only the course-approved role and policy path. If the lab prevents a least-privilege role, scoped policy, or profile association, stop and document the exact denied action; ask the instructor/team for an approved alternative such as a reviewed lab-provided role or a local S3-compatible test. Do not embed long-term keys in source, container images, `.env` files on EC2, or reports. AWS recommends instance roles and temporary credentials for applications on EC2 ([IAM: roles for EC2 applications](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_switch-role-ec2.html)).

## R4 — separate EBS data volume and recovery

### Proposed baseline

- Create one separate encrypted `gp3` volume of **8 GiB** in the instance's verified Availability Zone (`us-east-1a` in the Phase 01 observation). The demonstration stores small PostgreSQL metadata and uses S3 for photos, so 8 GiB is a compact initial capacity; measure free space and database growth before increasing it. This volume is additional to the retained 8 GiB root disk. Do not claim the root disk satisfies R4.
- Tag it with the project, owner/member, phase, run and purpose before attachment. Record its exact volume ID only in the approved private journal, not this repository's public report.
- Before attachment, independently verify the instance, volume, project tags, AZ, encryption, size and state. Discover the guest device by stable EBS volume identity (`ebsnvme-id`/NVMe serial on AL2023, plus `lsblk`/`blkid`); `/dev/sdX` request names can map to different guest NVMe names.
- Format only the newly created, positively matched, blank data device after checking that it has no filesystem or partition. Never run `mkfs` against an existing root, unknown or already formatted disk. Use the team-approved Linux filesystem (proposed `xfs`) and keep the filesystem UUID in the durable mount configuration. AWS recommends mounting by filesystem UUID because guest device names can change ([EBS volume setup](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-using-volumes.html)).
- Mount at `/srv/campus-lf/postgres`. Set the directory owner to the numeric UID/GID of the actual PostgreSQL container image selected by M4, with restrictive database permissions. Do not guess the image UID in advance.
- Require the EBS mount before starting the database: a systemd unit should require the mount and run `mountpoint`/expected-UUID checks before `docker compose up`; Compose should use a long bind specification with `create_host_path: false`. Fail closed when the data mount is absent so PostgreSQL cannot silently create its data directory on the root filesystem. M4 owns the Compose and service ordering integration.

### Persistence and restore acceptance

1. Record a synthetic fixture row and checksum through the running application/database, and verify the expected database path resolves to the mounted EBS filesystem.
2. Recreate only the tagged database container using the same EBS-backed data directory; verify the row and checksum remain. If course time and M2/M4 approval permit, also test instance stop/start, verifying mount ordering and data after reboot.
3. Quiesce writes, take a clean PostgreSQL checkpoint, stop the database cleanly, and unmount if the runbook can do so safely. Create a snapshot only after the data volume is verified and quiesced, then wait until the snapshot completes. AWS recommends pausing writes (or unmounting) to make a snapshot consistent ([EBS snapshot consistency](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-creating-snapshot.html)).
4. Create a separate, tagged restore volume in the same AZ from the completed snapshot. Preserve the original volume and snapshot. Attach the restored volume only to an isolated validation path, mount it without the production database writing to it, and verify the fixture row/checksum using a controlled clone or recovery copy. Record the result without IDs. Do not attach a cloned PostgreSQL data directory to two running database servers.
5. Retain the restore artifact until evidence is reviewed. Remove only a disposable restore volume that has been independently matched to its private run journal and approved cleanup plan. Keep the original volume and backup unless the instructor/team explicitly approves disposal.

## R5 — private, versioned S3 photo storage

- Use one project-tagged general-purpose bucket in `us-east-1`. Keep all four bucket-level S3 Block Public Access controls enabled, set Object Ownership to **Bucket owner enforced** (ACLs disabled), enable versioning, and use default SSE-S3 unless the instructor approves a supported KMS design. Do not make objects public. AWS documents the Block Public Access controls and ACL-disabled ownership model ([Block Public Access](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html), [Object Ownership](https://docs.aws.amazon.com/AmazonS3/latest/userguide/about-object-ownership.html)).
- Require TLS in the bucket policy. Limit the runtime role's object permissions to the `reports/*` key prefix. Do not grant runtime `ListBucket`; app reads use the stored key. Do not grant runtime version listing, version reads, version deletion, bucket configuration, or ACL permissions. An operator may need separate, time-bounded recovery permissions for version inspection/restoration; that does not justify adding those actions to the app role.
- Keep the generated key pattern `reports/<32 lowercase UUID hex>/photo`. Set the validated PNG/JPEG content type on upload, preserve M1's image normalization and size/pixel limits, and never accept a caller-supplied S3 key or return one in JSON/UI. Object metadata must not include student PII unless M1 approves it.
- Preserve `put/read/delete/exists` semantics. With versioning, `DeleteObject` normally creates a delete marker; previous versions remain until explicitly removed. Runtime deletion must not erase prior versions. Treat `HeadObject` as the `exists` operation and verify missing-object behavior maps to `None`/false. Document that a later lifecycle/cleanup policy can create storage costs and must be approved.
- Keep the M1 public API's report-ID photo lookup as an application proxy only if that public access semantics is explicitly accepted. If a private-user authorization rule is required, coordinate it with M1/M4 before enabling S3. A short-lived presigned URL is an alternative for one object, not a substitute for an application authorization decision.

## Phase sequencing

1. **Phase 01 (this delivery):** read-only inventory, contracts, tests and sanitized evidence.
2. **Phase 02:** only after approved scope and course permission: integrate an approved instance role/profile; collect real least-privilege and allowed/denied evidence.
3. **Phase 03:** only after approval: provision and verify the separate same-AZ EBS data volume, durable mount and persistence.
4. **Phase 04:** only after approval and M1/M4 coordination: private versioned S3 adapter/configuration and access/version tests.
5. **Phase 05:** coordinate consistent snapshot/restore and M6 independent acceptance; document deployment-dependent tests honestly.

No later phase is performed by this Phase 01 delivery.
