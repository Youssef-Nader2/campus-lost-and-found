# Member 4 Phase 03 — Persistence, Recovery, and Final Closeout

**Overall result: PASS.** The existing deployment passed persistence, recovery, security, and tunnel-only admin validation. The user confirmed that manual website and admin testing was complete and successful. A PostgreSQL-specific logical backup/restore was then verified using the live schema and synthetic-only data. Cleanup completed without terminating or deleting retained project resources.

**Date:** 2026-12-01 (Africa/Cairo)
**Branch:** `member-4/docker-deployment`
**Deployed application revision:** `4da2c20` (unchanged; no rebuild)
**Sanitized evidence:** [live validation](../../evidence/member-4/phase-03/live-results.json), [PostgreSQL logical restore](../../evidence/member-4/phase-03/postgres-logical-restore.json), and [final cleanup](../../evidence/member-4/phase-03/final-cleanup.json)

## PostgreSQL logical backup and restore

The live application database was queried only for its schema. `pg_dump --schema-only --format=custom --no-owner --no-privileges` exported no application rows and no write was made to the live database. That schema was restored with `pg_restore` into a new isolated temporary database. One synthetic report was inserted there, and that synthetic-only database was backed up with `pg_dump --format=custom --no-owner --no-privileges` and restored with `pg_restore` into a second isolated temporary database.

The restored database contained the expected one synthetic report. Its public schema matched the source fingerprint across 2 tables, 20 constraints, and 5 indexes. A digest of the synthetic row matched between source and restore. Both temporary databases were dropped; the mode-0600 custom archives and schema archive were removed from a private `/run` tmpfs directory. Post-cleanup checks confirmed no temporary database names or artifacts remained. No live report rows, photos, passwords, or other credentials were included in the backup or Git evidence.

The remote validation emitted its complete `PASS` result after all data, schema, and cleanup assertions. The Windows-to-SSH stdin stream then delivered a trailing carriage return as a separate shell command, so SSH returned exit code 127 after the successful result. This transport-only error did not occur during the dump, restore, verification, or cleanup operations; the sanitized evidence records it.

## Existing deployment, persistence, and recovery

The existing instance and storage were reused. Prior live checks confirmed the `LabInstanceProfile`, required IMDSv2 token settings, encrypted 8 GiB gp3 data volume mounted by UUID at `/srv/campus-lf/postgres`, and private versioned encrypted S3 bucket with all Block Public Access controls enabled. No AWS resources were created, terminated, or deleted during Phase 03.

| Check | Actual result |
|---|---|
| Report retrieval after the prior EC2 stop/start | HTTP 200; the existing synthetic report was readable. No pre-stop photo hash exists, so an exact pre/post-stop photo hash is not claimed. |
| Guarded app/database container recreation | PASS. The stable report-field digest matched; the existing S3 photo returned as `image/png` with matching byte count and SHA-256. No report or photo was recreated. |
| EBS data path | PASS. The UUID-based XFS mount guard and Docker bind source verified the existing EBS path before and after recreation. |
| Controlled app failure | Compose did not restart the stopped app automatically. Operator recovery through the guarded systemd unit recreated only the project app/database/migration containers; the EBS guard, migration, app, and database then passed. Recovery is operator-driven. |

## Admin panel and manual testing

The public app retained `ADMIN_ENABLED=false`; public `/admin` returned 404. The separate `campus-lf-admin.service` used the existing image and host networking, with its listener bound only to EC2 loopback `127.0.0.1:8001`. There was no Docker port publication, security-group ingress, or Nginx route for admin port 8001. The admin process ran as UID/GID 10001 with a read-only filesystem, dropped capabilities, no-new-privileges, resource limits, and IMDS credentials disabled. Authentication, Host/Origin checks, signed CSRF forms, and the loopback peer check were preserved.

During live validation, the authenticated admin page returned 200, the CSRF-protected status form returned 303, and the public API confirmed the existing synthetic report as `resolved`; other report fields and its photo remained unchanged. The public app health, home, and new-report pages returned 200. The user separately confirmed successful manual website and admin testing before closeout. The strong admin password remained root-owned with mode `0600`; the runtime environment file was removed when the admin service stopped.

## Security and final cleanup

- The public site was HTTP-only and restricted to the operator `/32` during the demo; it was not a TLS or production design. Temporary TCP 8080 ingress was removed at closeout.
- The saved SSH `/32` baseline was restored and independently matched. Public TCP 8001 and 5432 were absent. The local SSH tunnel listener on `127.0.0.1:18001` was closed.
- `campus-lf-admin.service`, Nginx, and `campus-lf-compose.service` are inactive; no project containers are running. Their data was retained.
- The existing EC2 instance was stopped and its stopped state independently verified. It was not terminated. Its encrypted root and data EBS volumes remain attached; the encrypted 8 GiB gp3 data snapshot remains completed. The instance profile remains associated.
- The existing S3 bucket remains present, private, versioned, and encrypted with all four Block Public Access controls enabled. No photos or records were deleted.
- A harmless read-only `iam:GetPolicy` call from the actual app role returned `AccessDenied`; no IAM policy or role was changed. `LabRole` remains broad and is not least privilege. The DOCKER-USER/IMDS isolation evidence remains as previously recorded.

The public website is unavailable while the instance is stopped. Starting it again requires a separate authorized lifecycle action. No current bill or exact AWS cost is asserted.

## README and handoffs

The README documents the local Compose startup, private environment settings, and local website URL `http://127.0.0.1:18080/`. Docker Compose intentionally does not start or publish the admin service. The separate host-native admin procedure remains loopback-bound and retains authentication and CSRF protections. Member 5 owns a secure one-command local workflow for starting that host-native admin process alongside the local development database without weakening peer, origin, authentication, or CSRF checks.

**Member 5:** include the retained EBS volume, snapshot, S3 bucket, and stopped-instance storage in the cost/operations review. Do not infer an invoice from these checks. Implement and document the one-command local admin workflow if needed for the team demo.

**Member 6:** use the sanitized validation and cleanup evidence for the integrated audit. Independently review the operator-driven recovery limitation, source-restricted HTTP demo, broad LabRole, and final stopped state.

## Focused checks

No application code or image was changed or rebuilt for closeout. The earlier focused admin launcher checks remain valid: `python -m pytest infra/member-4/test_start_aws_admin.py -q` (**4 passed**), Ruff check and format passed, and `git diff --check` was clean before the closeout documentation/evidence edits. No full suite or completed deployment test was repeated.
