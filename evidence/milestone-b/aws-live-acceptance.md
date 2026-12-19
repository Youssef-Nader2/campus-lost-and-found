# Sanitized AWS release acceptance

- Candidate source and image were transferred with strict host-key verification. SHA-256 verified both archives before unpacking. Guest activation used the existing EBS guard and Compose systemd service with a retained rollback image and source.
- Release SHA `72a371c3220e7bacfdc9aca03954f7ebbc84bc1b`. Guest app and migration image `sha256:803640a8c9caad573dc8f7db09f1d4561dcc7d20f5ee1d4598ba1b4bb58701bd`. PostgreSQL 18.6, schema `20261129_01`, migration exit 0. App and PostgreSQL health were healthy. App memory limit was 805306368 bytes.
- The original verification compared database container IDs. The container was recreated after the log configuration change, which triggered and verified rollback. The retry checked PostgreSQL system identity, EBS bind mount, and persisted row count.
- Real browser: GET health 200 ready, POST report 303, GET detail 200 after reload, title and mixed-case padded category matched, unrelated category excluded it, 1200 px desktop and 375 px mobile verified, zero page errors. Public GET admin 404.
- Private S3: app credential provider `iam-role`, SigV4 with temporary role credentials, expiry 900 seconds, signed object GET 200, unsigned GET 403, 320 × 220 decoded image. Retrieved SHA-256 `47a6c523e1301905f32ba3c04ac811dc3c16b5860d85947e24367560dfc4168f` matched after restart.
- Strict SSH tunnel admin HTTP codes in order: 401 without credentials, 401 with incorrect credentials, 200 with valid credentials, 403 invalid token, 403 invalid Origin, 303 accepted transition. The synthetic row was confirmed as `lost | Keys | resolved | photo present` and six preexisting rows remained. External TCP 5432 and 8001 were not connectable.
- Focused local preflight: 30 tests passed across deploy consistency, guarded startup, admin startup, photo URLs and image handling. No live S3 request reduction or peak memory claim was made.
- Normal Compose service restart: target image unchanged, public HTTP 200 ready, fixture resolved, signed image HTTP 200 with the same hash. The guest upload archives and owned tunnel were removed before guarded stop.

```powershell
.\scripts\check-aws.ps1
.\scripts\stop-aws.ps1 -Confirm:$false
.\scripts\start-aws.ps1 -StartAdmin -Confirm:$false
# After the guarded release and live verification:
.\scripts\stop-aws.ps1 -Confirm:$false
.\scripts\stop-aws.ps1 -Confirm:$false  # Read-only stopped/baseline recheck
.\scripts\check-aws.ps1
```

[Filtered search screenshot](aws-search.png) · [Synthetic report photo screenshot](aws-detail.png)
