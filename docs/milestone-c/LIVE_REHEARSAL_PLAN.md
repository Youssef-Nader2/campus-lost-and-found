# Milestone C live rehearsal plan

Target 14 minutes for the team walkthrough, plus questions. Reserve setup and shutdown time outside the speaking slot. This plan is for a separately authorized live window. Phase 02 performed only read-only checks. [Rubric matrix](FINAL_RUBRIC_MATRIX.md)

## 1. Preflight with M5 and M6

Use the review branch at the workstation. Check the agreed revision against the most recent AWS evidence, the active Learner Lab time and credit, the approved operator workstation/source, and the existing manifest and strict SSH files. Keep the private terminal and browser addresses off the shared display. Locate the known synthetic report, small synthetic PNG and private admin access. Have the architecture diagram, recovery results, cost table and sanitized evidence open before the slot.

```powershell
git log -1 --oneline origin/main
pwsh -NoProfile -File .\scripts\check-aws.ps1
pwsh -NoProfile -File .\scripts\verify-aws-iam.ps1 -PreflightOnly
```

Expected baseline is the stopped project instance, saved SSH rule, retained encrypted data EBS and completed snapshot, versioned bucket with public access blocked, and the expected instance profile. Treat a revision mismatch, expired lab token or unmatched ingress state as an operational blocker and record the sanitized result.

## 2. Run the standalone IAM segment with M3

```powershell
pwsh -NoProfile -File .\scripts\verify-aws-iam.ps1
```

M3 runs the actual demo before opening the main guided window. This command owns start and stop and expects no earlier run record. Capture the UTC-stamped LabRole identity, S3 `HeadObject` HTTP 200 and IAM `GetPolicy` HTTP 403 `AccessDenied`, then check the closeout line. For the formal discussion, agree the IAM live slot in advance or present the just-run sanitized terminal result during M3's segment. The separate end-to-end window avoids competing for the same EC2 guard. [Phase 01 procedure and evidence](PHASE_01_IAM_VERIFICATION.md)

## 3. Start the main window and run the 14-minute walkthrough

Run in PowerShell 7. Use `-StartAdmin` when authorized to use the tunnel-only admin workflow. Establish the strict loopback SSH tunnel following the README. Use the saved host alias/key and the current address already verified by the guarded workflow. [AWS operations and tunnel command](../../README.md#member-5-aws-operations)

```powershell
pwsh -NoProfile -File .\scripts\start-aws.ps1 -StartAdmin '-Confirm:$false'
```

| Time | Presenter | Actions |
| --- | --- | --- |
| 0:00–1:30 | M1 · architecture | Trace create/retrieve with the [as-built diagram](../member-6/aws-as-built.png) and open the current app health page. Explain EC2/Compose versus a managed alternative and the single-host trade-off. |
| 1:30–3:30 | M2 · deployment network | Explain public/private subnets, IGW and stateful SG, then run the three external checks below from the same operator workstation. Show the sanitized guest binding and security-group corroboration. |
| 3:30–6:30 | M4 · application and Docker | Create one synthetic report/photo when approved, search/filter and open it, then resolve that same report via the tunnel and re-read status. Show Compose app and DB health, one-shot migration, and a bounded log excerpt. Verify the running image revision privately. |
| 6:30–9:00 | M3 · identity and storage | Show the just-run IAM results, mounted EBS/DB bind, retained snapshot and historical checksum match, S3 versioning plus prior-version evidence, and a fresh signed photo GET from M4's fixture. Explain the scope of the sample snapshot and separate logical restore. |
| 9:00–11:00 | M5 · CLI, cost and recovery | Run the inventory command and show the [cost table](../research-cost-assumptions.md). Explain retained storage, the recent operator-driven recovery and log/status tools. The dated two-hour compute-plus-IPv4 estimate is USD 0.0518 under its stated assumptions. |
| 11:00–14:00 | M6 · independent validation | Independently re-read the chosen synthetic record, image and ready status, and compare the outcome with the test matrix. Show before/after recreation evidence. If a guarded recreation is scheduled, run it outside speaking time, confirm container IDs changed privately, then present the same record/status/photo hash and ready response. Lead the limit summary and start closeout. |

### Network paths from one authorized workstation

In a private PowerShell terminal, set `$publicIp` using the exact instance lookup from the README. Run the following while the app is healthy and, for the admin path, the loopback admin service is enabled. Share the status summary only.

```powershell
$health = Invoke-WebRequest -Uri "http://${publicIp}:8080/health" -TimeoutSec 5
$ready = ($health.Content | ConvertFrom-Json).status -eq 'ready'
"$([DateTime]::UtcNow.ToString('o')) TCP/8080 HTTP $([int]$health.StatusCode) ready=$ready"
foreach ($port in 5432, 8001) {
    $client = [Net.Sockets.TcpClient]::new()
    try {
        $probe = $client.ConnectAsync($publicIp, $port)
        $outcome = if ($probe.Wait(3000)) { 'CONNECTED' } else { 'TIMEOUT' }
    }
    catch {
        $errorType = $_.Exception.GetBaseException()
        $outcome = if ($errorType -is [Net.Sockets.SocketException]) {
            "SOCKET_ERROR_$($errorType.SocketErrorCode)"
        } else { 'PROBE_ERROR' }
    }
    finally { $client.Dispose() }
    "$([DateTime]::UtcNow.ToString('o')) TCP/${port} $outcome"
}
```

Expected: HTTP 200/ready on TCP/8080 and no connection on direct TCP/5432 or TCP/8001. An HTTP error on 8080 or client/tool error leaves that test incomplete. A timeout or connection refusal alone cannot attribute the filtering layer. Corroborate with absence of SG ingress for both internal ports, no DB host port binding, DB-backed health, and an SSH-tunneled admin 401 challenge or authenticated response. Record commands, UTC timestamps and actual outcomes with addresses removed. If a direct port connects, halt the demonstration and reconcile that boundary without trying to log in through it.

### Strict-SSH guest checks and persistence

Run privately on the verified EC2 host through the [existing strict SSH procedure](../../README.md). Show only selected sanitized output. The Compose project and existing working directory are fixed.

```bash
cd /opt/campus-lf
sudo docker compose --project-name campus-lf -f compose.yaml -f compose.aws.yaml ps --all
sudo docker inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' campus-lf-app-1
sudo docker inspect --format '{{json .HostConfig.PortBindings}}' campus-lf-db-1
sudo mountpoint -q /srv/campus-lf/postgres && echo 'EBS mount present'
sudo docker inspect --format '{{range .Mounts}}{{println .Source .Destination}}{{end}}' campus-lf-db-1
sudo docker compose --project-name campus-lf -f compose.yaml -f compose.aws.yaml logs --tail 20 app db
```

The DB bindings should be empty. Distinguish Docker's declared container ports from published host ports. For persistence, take a synthetic record/status and photo SHA-256 baseline, then compare after an already authorized guarded recreation or use the actual M4 recorded before/after results. A normal service restart only counts as recreation if identities changed. Keep current logs and signed URLs private, and share facts such as HTTP status, image type, hashes and healthy state.

For the earlier S3 versions, use the private synthetic key and exact bucket selector with `aws s3api list-object-versions` on `campus-lab` and `us-east-1`, filtering to that exact key and projecting only count and current/prior indicators. Use the saved M3 checksum evidence if the private fixture selector is unavailable. Open the public application record detail to exercise its freshly signed HTTPS image load. Show status and display the synthetic image while holding the signed query off-screen. If the examiner wants restore evidence, show the completed snapshot and the saved sample checksum equality. Reuse the restore records without allocating a restore volume or altering the project dataset.

## 4. Closeout with M5 and M6

Close the owned admin tunnel with Ctrl+C. Run the guarded stop, then both read-only checks below. Only use the stop override for a pre-existing running instance when its owner has authorized that stop. Verify EC2 is stopped, the saved SSH-only rule is restored, the private run record and tunnel are gone, and retained EBS, snapshot and S3 controls are visible. No termination, volume/snapshot deletion, S3 purge or `docker compose down -v` belongs in this rehearsal.

```powershell
pwsh -NoProfile -File .\scripts\stop-aws.ps1 '-Confirm:$false'
pwsh -NoProfile -File .\scripts\verify-aws-iam.ps1 -PreflightOnly
pwsh -NoProfile -File .\scripts\check-aws.ps1
```

If AWS is unavailable, capture the blocker and use the documented synthetic local Compose workflow via `start-local.ps1` and `stop-local.ps1`. Leave the live cloud criteria as pending. Practice the failure drill only on the isolated local stack. Stop its app service, use Compose status, health and recent logs to diagnose it, bring the app back with the existing local workflow, and repeat health and record retrieval. [Local operations](../../README.md)

## Individual rehearsal

Each student independently explains one design and limitation, drives their own live step above, answers one cross-area prompt, diagnoses the what-if with an appropriate tool, and points to a dated contribution plus source or measurement. Record the actual answer and result against the verified student name and commit/evidence reference in the team's contribution records.

| Student role | Cross-area prompt and expected concept | What-if and tool | Justification evidence |
| --- | --- | --- | --- |
| M1 | Why does a DB host port remain unreachable even in a public subnet? Explain Compose isolation and security-group ingress. | Board search returns unexpected rows. Reproduce the exact category filter and inspect the request and response; confirm trimmed case-insensitive matching. | [EC2 versus managed compute ADR](../adr/001-compute-selection.md) |
| M2 | Why does the application photo remain after recreating the DB container? Discuss EBS report metadata and S3 object storage. | TCP/8080 times out after startup. Check the guarded health result, current address and authorized source rules, then inspect Nginx/app health via strict SSH. | [As-built network and AWS references](../member-2/network-as-built.md) |
| M3 | Why can the Docker node be running while the app is unready? Discuss app/DB checks and migration. | S3 photo signing fails. Verify profile/IMDS settings and the app credential provider and STS result; distinguish expiration from a real denial. | [EBS versus S3 ADR](../adr/002-storage-selection.md) |
| M4 | Which charges can continue after EC2 is stopped? Identify retained gp3, snapshot and S3. | App stopped. Use Compose `ps`, bounded logs and `/health`, then explain guarded recovery and data verification. | [Base image ADR and measured comparison](../adr/003-python-base-image.md) |
| M5 | Why does a successful snapshot sample restore have a narrower scope than database recovery? Explain the checksum and logical restore distinction. | `ExpiredToken` on preflight. Classify the failure before proceeding, refresh the authorized local profile privately and re-run inventory. | [Cost assumptions and dated rates](../research-cost-assumptions.md) |
| M6 | Why do successful STS and S3 calls establish the role check only when the runtime credential provider is verified? Contrast operator and app identities. | HTTP ready is green but a photo fails. Inspect sanitized request outcome and signature timing, then distinguish a response error from missing fixture or connectivity using the integration evidence. | [Integrated reproduction evidence](../member-6/REQUIREMENTS_AND_TEST_MATRIX.md) |
