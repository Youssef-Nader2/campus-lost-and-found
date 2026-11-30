# Member 4 Phase 03 — Persistence, Recovery, and Final Validation

**Overall result: PARTIAL.** The existing deployment passed the live EBS/database and S3-photo persistence checks, controlled container recovery, security checks, and tunnel-only admin login/status update. The user asked to keep the instance and services running for manual testing and defer final ingress cleanup and shutdown. A database-specific logical dump/restore was not performed because the live database may contain records added during manual testing; the retained M3 snapshot is file-level evidence, not a PostgreSQL restore.

**Date:** 2026-12-01 (Africa/Cairo)
**Branch:** `member-4/docker-deployment`
**Deployed application revision:** `4da2c20` (unchanged from Phase 02; no rebuild)
**Sanitized live evidence:** [live-results.json](../../evidence/member-4/phase-03/live-results.json)

## Existing deployment and storage

Fresh reads used only `campus-lab` in `us-east-1`. The existing instance was already running and passed both EC2 status checks. The existing `LabInstanceProfile` remained associated, IMDSv2 tokens remained required with hop limit 2, the encrypted 8 GiB gp3 data volume remained attached, and its retained encrypted snapshot remained completed. The S3 bucket remained private, versioned, and encrypted with all four Block Public Access controls enabled. No AWS resources were created, deleted, or replaced.

The UUID-based XFS mount guard passed at `/srv/campus-lf/postgres`; PostgreSQL's data directory resolved to the existing EBS child directory, not a Docker named volume or the root disk. The root-owned environment file remained mode `0600`. The existing app and database reported healthy, the guarded Compose and Nginx units were active, and the migration container exited successfully.

## Persistence and recovery results

| Check | Expected | Actual |
|---|---|---|
| Existing synthetic report after the prior EC2 stop/start | Same record remains readable; no replacement record | HTTP 200; the unambiguous existing synthetic record was recovered. No pre-stop photo hash was retained, so the post-start photo was compared by type/fixture; an exact before/after EC2 photo hash is not claimed. |
| Guarded app/database container recreation | Same EBS-backed report fields and S3 photo remain | PASS. Stable report-field digest matched before/after recreation; photo returned HTTP 200 as `image/png` with matching byte count and SHA-256. No report or photo was recreated. |
| Controlled app failure and recovery | Observe actual recovery behavior | The app container stopped while the Compose oneshot remained active; it did not auto-restart the app. Operator recovery through the guarded systemd unit stopped and recreated only the project app/database/migration containers. EBS guard, migration, app, and database then passed. This recovery is operator-driven, not automatic. |
| Existing data path | Database files stay on the mounted EBS child | PASS. The mount guard and Docker bind source verified the existing EBS path before and after recreation. |

## Isolated admin panel

The public app retains `ADMIN_ENABLED=false`; public `/admin` returned 404. A separate `campus-lf-admin.service` now runs the existing application image on EC2 host networking, with the app server bound to `127.0.0.1:8001`. Docker has no admin port mapping, the security group has no 8001 or database 5432 ingress, and the admin container has `AWS_EC2_METADATA_DISABLED=true`. It runs as UID/GID 10001 with a read-only filesystem. The shared DB host name is mapped to the currently running Compose DB container address at service start; the database port remains unpublished.

The admin origin is `http://127.0.0.1:18001`, matching the local end of the SSH tunnel. Authentication, Host/Origin checks, signed CSRF form protection, and the loopback peer check remain enabled. The password was generated on the instance, stored root-owned mode `0600`, and was not printed or committed. A root-only mode-0600 `/run` environment file exists only while the admin unit runs; `ExecStopPost` removes it at service exit. The admin process does not receive the broad LabRole metadata credentials; the public app's existing standard instance-role access remains intact.

Live tunnel checks passed: unauthenticated admin access returned 401, authenticated admin page returned 200, and the CSRF-protected status form returned 303. The public API then confirmed the existing synthetic report status as `resolved`; other report fields and the S3 photo remained unchanged. Public `/admin` continued to return 404.

## Security, IAM, and external checks

- External `GET /health`, `/`, and `/ui/new` returned HTTP 200. The running app's `PUBLIC_ORIGIN` matched the current ephemeral public address and port 8080.
- TCP 8080 and the temporary SSH rule were each limited to the current verified operator `/32`. No ingress was present for 8001, 5432, or `0.0.0.0/0`. The SSH source remains temporarily changed to the current `/32` so the user can continue manual admin testing; final restoration is deferred by the user.
- The public app continued to obtain `LabRole` through its normal credential chain. A separate controlled Docker workload on the egress network could not obtain an IMDSv2 token; the existing DOCKER-USER metadata rules were present after startup. These rules isolate ordinary containers, not privileged host users.
- A harmless read-only `iam:GetPolicy` call from the actual app role returned AccessDenied. No policy or role was changed. LabRole remains broad and is not least privilege.
- No trusted TLS endpoint exists. The public website remains a synthetic-only HTTP demo, restricted to the operator source. Administrative browser traffic is carried through SSH; no credentials are sent through the public website.

## Backup, cleanup, and handoffs

Database-specific logical dump/restore remains **PARTIAL / handoff**. The live database includes multiple reports and may contain records entered during the user's manual testing. To avoid copying potentially user-entered data into a temporary restore environment, no database dump was made. M3's existing sample-file snapshot/restore evidence remains valid but does not prove PostgreSQL-consistent backup or database restore.

The user explicitly deferred final cleanup. At report time the EC2 instance, Compose app/database, Nginx, and loopback admin service remain running; TCP 8080 and the temporary SSH `/32` rule remain for manual testing. No final AWS stop, web-rule removal, or SSH-source restoration was performed. The encrypted EBS volume, snapshot, S3 bucket, and records remain retained. No current bill or exact cost is asserted.

After the user confirms manual testing is complete, stop the admin service, Nginx, and guarded Compose stack; remove only the temporary TCP/8080 rule; restore the saved SSH source; stop the existing EC2 instance; and verify the stopped state independently. Do not terminate the instance or remove its volumes, snapshot, profile, or bucket.

Minimal guest commands:

```bash
# Start for a later authorized demo; the admin unit requires the guarded Compose unit.
sudo systemctl start campus-lf-compose.service nginx campus-lf-admin.service

# Stop guest services only after manual testing is confirmed complete.
sudo systemctl stop campus-lf-admin.service nginx campus-lf-compose.service
```

**M5 handoff:** the demo remains active for manual checks. Reconcile current lab status and retained EBS/snapshot/S3/public IPv4 costs before any later lifecycle work; no invoice or actual cost was measured here.

**M6 handoff:** independently verify the current tunnel-only admin path, app/DB persistence evidence, IAM denial, and final cleanup after the user confirms testing. Database backup/restore, public TLS, institutional admin identity, and production acceptance remain open.

## Focused local checks

The new launcher tests passed: `python -m pytest infra/member-4/test_start_aws_admin.py -q` (**4 passed**). Ruff check and format checks passed for the launcher and tests. No historical full suite was repeated and no application image was rebuilt.

The first admin unit start exposed a missing interpreter in `ExecStart` (`Exec format error`, systemd status 203/EXEC). The unit was corrected to invoke `/usr/bin/python3`; the service then started and passed the live checks above. No password or other secret appeared in the unit logs.
