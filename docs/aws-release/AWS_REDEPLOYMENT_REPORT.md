# AWS redeployment report

**BLOCKED.** The release image was built locally. The guarded start workflow stopped at the existing-run check before any AWS write.

## Release identity

- Target: `72a371c3220e7bacfdc9aca03954f7ebbc84bc1b`, fetched from `origin/main`. PR #6 and PR #7 are both in its history.
- Previous documented AWS deployment: `4da2c20` ([Member 4 deployment record](../member-4/PHASE_02_REPORT.md)). The current guest revision and running image were inaccessible, so the deployed revision is unverified. No new revision was deployed.
- Local build: `linux/amd64` runtime image with the target SHA in its OCI revision label. Local image ID: `sha256:857ec7262c5b4c12cbb43704640598ca3910270c1d27f4f871ea2067f468bbe5`. No transfer to EC2.
- Source comparison found no migration or dependency lockfile changes between the previous documented release and the target. App, image, startup helper, and Compose differences still need comparison with the actual guest before replacement.

## Verification

| Check | Result |
| --- | --- |
| Learner Lab read-only preflight | PASS. STS and exact project checks succeeded with `campus-lab` in `us-east-1`. |
| EC2, EBS and S3 control plane | PASS. EC2 running, instance profile attached, encrypted 8 GiB data volume attached, encrypted snapshot completed, S3 versioning and all four public-access blocks enabled. |
| Existing run and protected access | BLOCKED. The saved run belongs to this project and both of its temporary rules remain. Its recorded address differs from the current instance address. The workstation's current source matches none of the three ingress rules. The guarded workflow refused a new run while the saved run exists. |
| Focused local tests and runtime build | PASS. 30 focused tests passed across deploy consistency, guarded startup, admin startup, photo URLs and image handling. The runtime build succeeded. |
| Guest identity, EBS mount and rollback point | BLOCKED. Current source and running images, guest filesystem and database, and a usable rollback point require strict SSH access. |
| Live smoke checks | BLOCKED. No live release, health, browser, PostgreSQL, real S3, admin, or restart persistence result was obtained. Local tests do not establish live S3 behavior. |

## Closeout and required decision

EC2 was observed running before deployment work and was left running. The saved run, services and security group were left in place. This mission added no ingress, transferred no files, and changed no AWS resources or application data. No rollback was needed. No demo URL was verified.

The saved run records that it started the instance. Its normal stop workflow may therefore stop EC2 and remove the prior run's access. Confirm the earlier session is finished and authorize retiring that run, including its owned EC2 stop, before attempting cleanup. If it is still in use, arrange a handoff with the current operator before a deployment or service restart.

[Sanitized preflight evidence](../../evidence/aws-release/preflight.md).
