# Final live demo

Use the existing **us-east-1** Learner Lab deployment. Allow setup and cleanup time outside the 12–15 minute discussion. M5 owns the guarded window and M6 records observed results. Keep the private manifest, SSH materials, address, admin credentials and signed URL queries off the shared screen. [Rubric and prior evidence](FINAL_RUBRIC_MATRIX.md)

## 1. Windows operator workstation

From the review checkout in PowerShell 7, use the existing active `campus-lab` profile. Start only when EC2 is stopped and there is no existing guarded run.

```powershell
.\scripts\check-aws.ps1
.\scripts\start-aws.ps1 -EnableInstanceConnect -StartAdmin -Confirm:$false
.\scripts\verify-aws-network.ps1
.\scripts\verify-aws-storage.ps1
```

If the guarded session is already running, skip start. For a changed network use `.\scripts\switch-aws-network.ps1 -EnableInstanceConnect`. The verifier checks VPC routes, the exact SG and the current operator source. Expect HTTP 200 ready on 8080, timeouts or refusal on external 5432/8001, corroborating absent ingress and guest bindings, and a tunneled admin HTTP 401 challenge. Operator storage checks use the private manifest for the exact encrypted EBS attachment, completed snapshot and S3 controls. [Network and connection procedure](DISCUSSION_NETWORK_SWITCH.md)

Setup only, for an authorized operator if the installed helpers need refreshing:

```powershell
.\scripts\install-aws-iam-demo.ps1
.\scripts\install-aws-live-demos.ps1
```

## 2. Inside EC2

Connect through the existing trusted SSH path or the signed-in EC2 browser console. Session Manager is a browser shell alternative. Run in order:

```bash
sudo campus-lf-deployment-demo
sudo campus-lf-iam-demo
sudo campus-lf-storage-demo
sudo campus-lf-recovery-demo --preflight
```

**The only disruptive command** is below. Run outside the timed slot if needed, with the owner and examiner ready. Enter `RECOVER CAMPUS` only when authorized for the interruption. The default invocation is read-only preflight.

```bash
sudo campus-lf-recovery-demo --execute
```

Expect an intentional app stop, healthy PostgreSQL, Nginx HTTP 502 and a sanitized diagnosis, followed by guarded recovery with new app/DB/migration container IDs. The command compares the same EBS identity, PostgreSQL cluster, existing rows, resolved fixture and photo checksum. It checks HTTP 200 after recovery and preserves admin loopback availability if previously enabled. If recovery fails, keep the guard active, inspect `campus-lf-compose.service` and the XFS guard, and follow the [guarded recovery procedure](FINAL_DEMO_COMMANDS.md#diagnose-and-recover). Avoid a second fault injection while investigating.

## Shared rubric sequence

| Shared rubric item | Lead | Exact step and expected result | Verification |
| --- | --- | --- | --- |
| EC2 deployment | M4 | `campus-lf-deployment-demo` confirms EC2 Linux, revision `72a371c` and HTTP 200. | Live PASS |
| Full workflow | M4/M6 | Browser create → search/filter → detail/photo → resolve through SSH-tunneled admin → read public status. Use synthetic data only. The retained resolved fixture supports a read-only discussion; the full write workflow was verified in Phase 03. | Historical full browser PASS; live photo GET and resolved-row persistence |
| Two or more Compose containers | M4 | Deployment demo shows app and PostgreSQL running, and the exited one-shot migration. | Live PASS |
| Health checks and logs | M4 | Deployment demo shows app/DB readiness, Alembic revision and sanitized bounded logs. | Live PASS |
| Data survives recreation | M4/M6 | Confirmed recovery shows changed container IDs, same EBS and cluster, matching existing rows and synthetic fixture/photo. | Live PASS |
| VPC, subnet, routing and SG | M2 | `verify-aws-network.ps1` shows public IGW route, private local-only route and exact source-scoped rules. | Live configuration PASS |
| One allowed and two blocked paths | M2 | Same verifier probes 8080, 5432 and 8001 from the workstation and checks SG/guest isolation. | Live PASS from the operator workstation |
| LabRole allowed and denied | M3 | `campus-lf-iam-demo` shows `iam-role`, `HeadObject` 200 and `iam:GetPolicy` 403 `AccessDenied`. | Live PASS |
| Mounted EBS | M3/M4 | `campus-lf-storage-demo` verifies exact device serial, XFS UUID guard and DB bind. | Live PASS |
| Snapshot and restore | M3 | `verify-aws-storage.ps1` shows retained completed snapshot. Present the historical read-only snapshot sample-file checksum and separate synthetic logical restore. Full production data was never restored. | Live snapshot check PASS; historical scoped restores PASS |
| S3 versioning | M3 | Operator storage verifies current versioning, encryption and all four public-access blocks. The prior-version retrieval evidence is historical. | Live configuration PASS; historical two-version retrieval PASS |
| Presigned URL | M3 | Guest storage requests the app photo route, checks a current SigV4 URL, signed 200, unsigned 403 and matching PNG checksum. | Live PASS |
| CLI automation | M5 | `check-aws.ps1` and the guarded start, switch, verify and stop scripts use fixed-profile read/write scopes. | Live PASS |
| Failure diagnosed and fixed | M4/M6 | Confirmed recovery shows controlled 502, app graceful exit, healthy DB and guarded return to HTTP 200. | Live PASS on the separately confirmed corrected run |
| Cost table and monitoring | M5 | Network demo shows EC2 system/instance checks and available CPU data. Use `free -m`, `df -h /srv/campus-lf/postgres` and `sudo docker stats --no-stream campus-lf-app-1 campus-lf-db-1` for guest measurements. Explain that the 2026-12-01 us-east-1 estimates assume $0.0518 for two hours of compute and IPv4 and about $1.68/month retained storage. The account-wide billing observation is separate. | Dated estimate; live monitoring PASS |
| Cleanup | M5/M6 | Use the stop sequence below to verify stopped EC2, original SSH-only ingress and retained storage. | Live guarded stop and independent baseline check PASS |

[Phase 03 browser, persistence and cleanup evidence](PHASE_03_LIVE_REHEARSAL_REPORT.md) · [Historical sample file restore](../member-3/PHASE_05_FINAL_REPORT.md) · [Historical synthetic logical restore](../member-4/PHASE_03_REPORT.md#postgresql-logical-backup-and-restore) · [Dated cost model and sources](../research-cost-assumptions.md)

### Verification

The fresh controlled run demonstrated HTTP 502 with PostgreSQL healthy, then HTTP 200, new app/DB/migration IDs, all seven preexisting rows preserved, and the same resolved fixture and photo checksum. An earlier run restored service but failed an immediate post-restart readiness check before completing its assertions. The bounded readiness check and a separate, explicitly confirmed run resolved that issue. Fresh operator checks verified network reachability and isolation, SSH-tunneled HTTP 401, CloudWatch CPU availability, and retained storage controls. After the guarded EC2 stop/start, a new guest boot ID and unchanged installed-file checksums were verified. Deployment, IAM, storage and recovery preflight all passed without reinstalling. The real browser create/update workflow remains the dated Phase 03 result. [Confirmed recovery transcript](../../evidence/milestone-c/live-demo/recovery-verified.txt) · [Lifecycle and persistence transcript](../../evidence/milestone-c/live-demo/lifecycle.txt)

## Physical checks and shutdown

On **university Wi-Fi** and then **the mobile hotspot**, finish any captive portal, run the guarded switch, and rerun the network verifier. Check the AWS browser shell and fallback independently. These networks require physical testing. If direct 8080 or SSH is filtered after AWS rules pass, try the hotspot or show the dated evidence for the unavailable path. If authentication expires, refresh the existing profile privately and rerun preflight. A direct 5432 or 8001 connection is a blocker.

Close your browser sessions and loopback tunnel. From Windows:

```powershell
.\scripts\stop-aws.ps1 -Confirm:$false
.\scripts\verify-aws-iam.ps1 -PreflightOnly
.\scripts\verify-aws-storage.ps1
```

Expect stopped EC2, the saved SSH-only rule, no temporary SSH/web/EIC rules, and retained EBS, snapshot and S3. The final independent stopped-state check passed at 23:22 UTC on December 19, 2026. If the guard reused an already running instance, use `-StopPreexistingInstance` only for an authorized stop. Individual explanations, actual contributions and academic assessment remain for each team member and the instructor.
