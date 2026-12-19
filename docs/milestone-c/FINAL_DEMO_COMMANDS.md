# Milestone C final demonstration commands

Run from the review checkout on the approved operator workstation in PowerShell 7. Start a fresh authorized Learner Lab window with cleanup time reserved. Keep the terminal with the private manifest, public address, SSH materials, admin secret and presigned URLs off the shared display. The rehearsal showed an app image at `72a371c`, the same AWS application source as main `de566ea`. [Live rehearsal report](PHASE_03_LIVE_REHEARSAL_REPORT.md)

## Start

```powershell
git fetch origin main
git log -1 --oneline origin/main
git diff --name-status 72a371c..origin/main
pwsh -NoProfile -File .\scripts\check-aws.ps1
pwsh -NoProfile -File .\scripts\verify-aws-iam.ps1 -PreflightOnly
pwsh -NoProfile -File .\scripts\start-aws.ps1 -StartAdmin '-Confirm:$false'
```

The rehearsal saw both EC2 checks OK and operator HTTP 200 `ready`. The earlier `git diff` showed only the Azure bonus ZIP; reconcile any later deployable change before claiming a match. Privately obtain the current address from the exact instance selector using the [README procedure](../../README.md#member-5-aws-operations). Set `$publicIp` from that result. Open the README's strict SSH admin tunnel in a separate terminal and leave it open until closeout.

## Monitor and demonstrate

```powershell
$ready = Invoke-WebRequest "http://${publicIp}:8080/health" -TimeoutSec 5
"TCP 8080 HTTP $([int]$ready.StatusCode), ready=$((ConvertFrom-Json $ready.Content).status -eq 'ready')"
foreach ($port in 5432, 8001) {
    $conn = [Net.Sockets.TcpClient]::new()
    try { $result = if ($conn.ConnectAsync($publicIp, $port).Wait(3000)) { 'CONNECTED' } else { 'TIMEOUT' } }
    catch { $result = 'SOCKET_ERROR_' + $_.Exception.GetBaseException().SocketErrorCode }
    finally { $conn.Dispose() }
    "TCP $port $result"
}
```

Expected and observed in rehearsal: 8080 HTTP 200 ready, 5432 timeout, 8001 timeout. From the authorized AWS workstation, read the exact project's SG rules using the private manifest and show only the approved port summary. Match them against the guest bindings below. For the standalone IAM demonstration, run the tested command **before** opening the main window, then confirm its automated closeout. It owns the guarded start and stop; use only its preflight when planning a separate active-window workflow. [Phase 01 commands](PHASE_01_IAM_VERIFICATION.md#live-demonstration-for-member-3) · [Phase 03 repeated IAM output](../../evidence/milestone-c/phase-03/iam.txt)

```powershell
pwsh -NoProfile -File .\scripts\verify-aws-iam.ps1
```

From the saved strict SSH target during the main window, run these guest commands under the existing authorized operator account. Share only redacted or bounded summaries.

```bash
cd /opt/campus-lf
sudo docker compose --project-name campus-lf -f compose.yaml -f compose.aws.yaml ps --all
sudo docker image inspect "$(sudo docker inspect -f '{{.Image}}' campus-lf-app-1)" -f '{{index .Config.Labels "org.opencontainers.image.revision"}}'
sudo docker exec campus-lf-db-1 sh -c 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
sudo docker exec campus-lf-db-1 sh -c 'psql -XAt -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT version_num FROM alembic_version;"'
sudo docker compose --project-name campus-lf -f compose.yaml -f compose.aws.yaml logs --tail 20 app db
sudo docker inspect --format '{{json .HostConfig.PortBindings}}' campus-lf-db-1
sudo ss -Hltn 'sport = :8001'
sudo python3 /usr/local/sbin/campus-lf-ebs-guard.py
findmnt -n -o FSTYPE --mountpoint /srv/campus-lf/postgres
sudo docker inspect --format '{{range .Mounts}}{{println .Type .Source .Destination}}{{end}}' campus-lf-db-1
free -m
df -Pm /srv/campus-lf/postgres
sudo docker stats --no-stream campus-lf-app-1 campus-lf-db-1
```

Those checks showed two healthy containers, migration exit 0, Alembic `20261129_01`, no DB host binding, admin loopback 8001 and an XFS-backed PostgreSQL bind. For the CloudWatch check, use the exact private selector with the [Member 5 command](../member-5/PHASE_02_REPORT.md#commands-and-observed-behavior), then display only aggregate values. Installed logging uses bounded Docker log rotation; keep raw logs containing requests or environment context out of the evidence.

In a browser, open the authorized endpoint, create one synthetic report with a small generated PNG, search its title and select the matching category/kind. Open the detail, check the image, then use the private admin tunnel at `http://127.0.0.1:18001/admin` to update only that fixture to **Returned**. Confirm the API status `resolved` and the user-facing detail. When writing is outside the specific live window's authorization, use the retained synthetic fixture and play back the sanitized creation/update evidence. Show the signed photo loading over HTTPS and the sanitized HTTP status without the signed query. [Create results](../../evidence/milestone-c/phase-03/browser-create.json) · [Admin results](../../evidence/milestone-c/phase-03/browser-resolve.json)

To verify the DB row, select only the exact fixture's `kind`, `category`, `status` and whether a photo key exists from `reports`, using a validated private fixture UUID. The rehearsal's pre-admin query returned `lost:Keys:open:true`; after the update the fixture verified as resolved. Use the guard result, scoped EBS inventory and DB bind to explain the persistent path, then show the retained snapshot and historical results. No new restore is required for this sequence. [Sample snapshot restore](../member-3/PHASE_05_FINAL_REPORT.md) · [Synthetic DB restore](../member-4/PHASE_03_REPORT.md#postgresql-logical-backup-and-restore)

## Diagnose and recover

This interrupts the running app. Run only within an authorized controlled rehearsal and after recording the exact synthetic row, image checksum, preexisting row count/fingerprint, cluster identifier, XFS UUID and current app/DB container identities privately.

```bash
cd /opt/campus-lf
sudo python3 /usr/local/sbin/campus-lf-ebs-guard.py
sudo docker stop --time 10 campus-lf-app-1
sudo docker inspect -f '{{.State.Status}}' campus-lf-app-1
sudo docker inspect -f '{{.State.Health.Status}}' campus-lf-db-1
curl -sS --max-time 6 -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8080/health
sudo docker logs --tail 35 campus-lf-app-1
sudo tail -n 30 /var/log/nginx/error.log
```

Observed: exited app, healthy DB, HTTP 502, graceful process exit and Nginx upstream connection failure. Once the mount guard passes, use the existing unit and remove only the three stopped application containers:

```bash
sudo python3 /usr/local/sbin/campus-lf-ebs-guard.py
sudo systemctl stop campus-lf-compose.service
sudo docker inspect -f '{{.Name}} {{.State.Status}}' campus-lf-app-1 campus-lf-db-1 campus-lf-migrate-1
# Continue only when all three exact project containers show exited.
sudo docker compose --project-name campus-lf -f compose.yaml -f compose.aws.yaml rm -f app db migrate
sudo systemctl start campus-lf-compose.service
sudo docker compose --project-name campus-lf -f compose.yaml -f compose.aws.yaml ps --all
curl -fsS --max-time 6 http://127.0.0.1:8080/health
```

Compare the new app and database IDs, same cluster/UUID/bind, identical preexisting row fingerprint and same fixture fields. Reload the synthetic detail and compare resolved status and the fresh signed PNG checksum. The rehearsal passed all of those checks. If any recovery command fails after interrupting the app, recheck the EBS guard and the exact project unit state, then restore service with the guarded unit before resuming. [Recovery evidence](../../evidence/milestone-c/phase-03/recovery.txt)

## Stop and verify

Close the tunnel with Ctrl+C in its own terminal, then run:

```powershell
pwsh -NoProfile -File .\scripts\stop-aws.ps1 '-Confirm:$false'
pwsh -NoProfile -File .\scripts\verify-aws-iam.ps1 -PreflightOnly
pwsh -NoProfile -File .\scripts\check-aws.ps1
Test-NetConnection 127.0.0.1 -Port 18001 -InformationLevel Quiet -WarningAction SilentlyContinue
```

Confirm stopped EC2, SSH-only ingress, removed run state, attached encrypted EBS, completed snapshot, and versioned S3 with public blocks. The local tunnel check should return `False`. The new synthetic fixture was retained intentionally. [Rehearsal closeout](../../evidence/milestone-c/phase-03/closeout.txt)

## Member handoffs

| Member | Demonstration step |
| --- | --- |
| M1 | Trace the request from browser through VPC/EC2, Compose, PostgreSQL and S3. Explain one cited design trade-off and identify the intended AWS revision. |
| M2 | Run the three network probes and corroborate each with approved ingress and the actual guest bindings. |
| M3 | Run the standalone LabRole demo before the main window. Explain XFS/UUID, the approved snapshot sample scope, private S3 and the fresh photo access results. |
| M4 | Drive report create/search/detail and the tunneled status update. Show app, DB and migration status, then explain the controlled 502 and guarded recreation. |
| M5 | Operate the guarded start/stop window, show CPU/memory/disk use and the dated cost scenarios, and confirm independent closeout. |
| M6 | Independently reproduce the health and fixture checks after recovery, present the evidence matrix and confirm what each member can personally defend. |
