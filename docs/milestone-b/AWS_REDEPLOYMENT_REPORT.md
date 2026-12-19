# AWS redeployment report

**PASS.** The existing EC2 deployment ran and served application commit `72a371c3220e7bacfdc9aca03954f7ebbc84bc1b`. Live acceptance passed, including real private S3 presigned URLs. EC2 was stopped after validation.

## Release identity and rollback

- The latest verified `origin/main` contained PRs #6 and #7. The previous guest's 38 application and migration files matched the application tree from documented release `4da2c20`. The old image had no revision label. Its inspected ID was `sha256:4f43a259e2f8a89c4ccdd45979c8bf98128906e8cec810f0c80ad82af6ffc6a5`.
- The locally built `linux/amd64` image was transferred with tracked source over strict SSH. The checked source matched the staged archive. OCI provenance and the running app and migration image matched the target. The running image ID was `sha256:803640a8c9caad573dc8f7db09f1d4561dcc7d20f5ee1d4598ba1b4bb58701bd`. The target and image were verified again after service restart.
- A root-only previous release and protected configuration copy, retained image, and rollback script were established before switching. The first switch reached healthy status, then rolled back when a check required the PostgreSQL container ID to stay constant. Compose recreates it to apply the new log rotation settings. The rollback restored the previous image and health. The successful retry verified the same PostgreSQL cluster identity, same EBS data bind mount, and unchanged preexisting row count. The rollback artifacts remain available.
- Existing database, S3 and admin credentials and the protected configuration were retained. The guarded startup updated only the ephemeral public origin. The release left the migration set unchanged and Alembic exited 0 at revision `20261129_01`.

## Live acceptance

| Check | Result |
| --- | --- |
| Release and public health | PASS. Guarded Compose app and PostgreSQL healthy. Operator-scoped HTTP health returned 200 with `ready` before and after restart. |
| Redesigned front end and PostgreSQL | PASS. Edge tested the form, search and detail. The synthetic report was found by title and a mixed-case category with surrounding spaces. An unrelated category excluded it. Desktop and mobile checks passed with zero page errors. Direct SQL confirmed the saved report and photo reference. |
| Real S3 | PASS. The app used instance-role credentials. Edge loaded the uploaded 320 × 220 image. SigV4 expiry was 900 seconds. The signed request returned 200 and the unsigned request returned 403. After restart, the served photo had the same SHA-256. The bucket stayed private and versioned. |
| S3 listing and image limits | PASS within scope. The deployed source uses the tested listing path that signs outside the database session and does not download photo bodies on listing. Focused offline tests passed. Live request volume reduction and OOM behavior were outside this test. Deployed app memory was limited to 768 MiB and a normal-size synthetic photo passed. |
| Admin and access restrictions | PASS. Strict SSH tunnel returned 401 without credentials and with a wrong password, 200 with valid credentials, 403 for invalid CSRF and invalid Origin, and 303 for the authorized update. The public admin route returned 404. TCP 5432 and 8001 were not externally connectable and host bindings confirmed isolation. CSP and nosniff passed. |
| Persistence | PASS. Service restart retained the same deployed image, the resolved fixture, and its photo hash. Six preexisting database rows remained. The EBS guard passed, and the attached encrypted volume and existing snapshot were retained. |

The generated resolved fixture was retained for traceability. Report ID `[synthetic report ID redacted]`. No existing records or photos were removed.

## Closeout

Closed the previous demo with its guarded cleanup, removing only recorded temporary rules. Fixed cleanup for older records without an optional tunnel PID and verified the missing, empty and exited process cases. The release removed its private transfer files, closed the owned SSH tunnel, and used the guarded stop workflow to restore the exact SSH-only ingress baseline and stop EC2. The retained deployment is unavailable until the instance is started again. No infrastructure was created.

[Sanitized release evidence](../../evidence/milestone-b/aws-live-acceptance.md) and [initial preflight](../../evidence/milestone-b/aws-preflight.md).
