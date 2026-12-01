# Member 4 Phase 02 — AWS Deployment and Integration

**Result: PASS**
**Completed:** 2026-12-01
**Branch:** `member-4/docker-deployment`
**Deployed source revision:** `4da2c20`

## Deployment

Used the existing healthy `t3.small` x86_64 instance in `us-east-1`, the existing encrypted EBS data volume and completed snapshot, the existing private S3 bucket, and `LabInstanceProfile`. The attached instance role was verified from inside the app as `LabRole`; the local `campus-lab` CLI session role was `voclabs`.

The tracked project archive was transferred over strict SSH/SCP with the trusted ED25519 host key. No `.env`, AWS credentials, private key, or session token was included. The API image was loaded from a prebuilt Linux/amd64 image. Docker Compose v5.8.1 and Nginx were installed on the instance. A random database password was generated on the instance and stored in `/opt/campus-lf/.env`, owned by root with mode `0600`.

The guarded systemd Compose stack passed the existing M3 EBS mount check. PostgreSQL used only the dedicated EBS child directory; the existing filesystem and volume were preserved. The database and app became healthy, and the migration exited successfully. The app listens on loopback port 8000; Nginx proxied HTTP on port 8080. The database had no published port, the admin endpoint returned 404, and `ADMIN_ENABLED=false` was confirmed.

IMDSv2 remained required. App-container metadata requests passed the host firewall but timed out with the existing response hop limit of 1; the host itself obtained metadata successfully. The instance hop limit was therefore raised to 2, after an authorized dry run, and reverified as applied. The firewall allows metadata access only from the app container's fixed egress address and denies other Docker workloads. A separate temporary container on the app egress network was blocked from IMDS.

## Live validation

- The external UI form created a synthetic report with a generated PNG.
- The public UI search, report detail page, API detail/search, and photo retrieval all passed.
- The returned photo was `image/png`, confirming the app's S3 upload and read path through its instance role and database reference.
- The admin endpoint returned 404. The app remained loopback-bound and the database unpublished.
- Regression suite: `python -m pytest infra/member-4/test_start_aws_compose.py -q` — **8 passed**.
- `ruff check` on the startup helper and its tests passed. The AWS Compose configuration check passed.

The demo used HTTP because no trusted TLS endpoint was available. The web ingress was restricted to the approved operator `/32` during the synthetic-only test. The synthetic report and photo remain in the project database and private S3 bucket as evidence; no real personal data was used.

## Cleanup and final AWS state

The Compose service and Nginx were stopped, and zero containers remained running. The temporary TCP/8080 rule was removed and the original SSH `/32` restored; it is the only ingress rule. The EC2 instance was stopped, then independently confirmed stopped with the AWS CLI waiter and a separate `describe-instances` read.

The encrypted data volume remains attached and retained, its snapshot remains completed, and `LabInstanceProfile` remains associated. The S3 bucket remains private, versioned, and encrypted. No EC2, NAT gateway, Elastic IP, load balancer, bucket, or other AWS resource was created or deleted. IMDSv2 is still required and the hop limit remains 2 so the app can reach the role endpoint after a later start.

The instance uses an ephemeral public IPv4 address. After a future start, update `PUBLIC_ORIGIN` to the new address with port 8080 and add only the approved source-restricted web ingress before using the UI. No endpoint is available while the instance is stopped.

## Runtime fixes found during deployment

- Replaced `Path.stat(follow_symlinks=False)` with `os.stat`; the host Python does not accept that `Path.stat` keyword.
- Normalized `iptables -S` match-option ordering so the metadata firewall check is idempotent across repeated starts.
- Removed Compose's remote `--build` request so deployment uses the verified preloaded image.
- Configured the non-default HTTP port because the app requires an explicit origin port. Restarted the active oneshot service so Compose recreated the app with the updated protected environment value.

These fixes are covered by the eight passing regression tests. No AWS permission denial or policy bypass occurred.
