# Master runbook for the final discussion

Reserve a setup and cleanup window around a 14-minute discussion. M5 owns each guarded AWS window. M6 records UTC, expected and actual observations. Use the approved operator workstation, current private lab session and synthetic fixtures only. Keep the private terminal, admin secret, live address and signed URL queries off-screen. [Full command reference](FINAL_DEMO_COMMANDS.md)

## Before the discussion

1. M1 and M5 confirm the exact application revision and lab baseline from the review checkout in PowerShell 7.

   ```powershell
   git fetch origin main
   git log -1 --oneline origin/main
   git diff --name-status 72a371c..origin/main
   pwsh -NoProfile -File .\scripts\check-aws.ps1
   pwsh -NoProfile -File .\scripts\verify-aws-iam.ps1 -PreflightOnly
   ```

   Expect the intended AWS code to match the released `72a371c`, inventory checks to pass, and the instance to be stopped with the saved SSH-only baseline. At the rehearsal, the main difference was an Azure bonus ZIP. Pause on any deployable difference until release identity is reconciled.

2. M3 runs the standalone IAM segment. It starts and stops internally, so run it before the team application window. Save the signed app-runtime results for M3's on-screen segment.

   ```powershell
   pwsh -NoProfile -File .\scripts\verify-aws-iam.ps1
   ```

   Expected runtime `LabRole`, allowed `HeadObject` HTTP 200, denied `iam:GetPolicy` HTTP 403 `AccessDenied`, followed by verified closeout. Reuse the dated Phase 03 evidence if the instructor allows presentation of the verified run. [Live IAM result](../../evidence/milestone-c/phase-03/iam.txt)

3. M5 starts the main window. In a separate private terminal, open the loopback-only admin tunnel using the saved host alias and the current exact EC2 address. Keep that terminal open until cleanup. [Private address lookup and tunnel command](../../README.md#member-5-aws-operations)

   ```powershell
   pwsh -NoProfile -File .\scripts\start-aws.ps1 -StartAdmin '-Confirm:$false'
   ```

   Expect both EC2 status checks OK, HTTP 200 ready and a loopback-only admin path. If tunnel setup or guest health fails, keep the stopped-state cleanup procedure available and resolve the actual guard failure first.

## 14-minute sequence

| Time | Member | Ordered action and expected output |
| --- | --- | --- |
| 00:00–01:30 | M1 | Trace browser, network, containers and storage on the as-built diagram. Identify the release and explain one trade-off. |
| 01:30–03:30 | M2 | Run `/health` and the bounded probes in the command reference. Show TCP 8080 HTTP 200/ready, direct TCP 5432 and 8001 unavailable, matching SG rules and guest bindings. |
| 03:30–06:30 | M4 | Show Compose app/database healthy and migration exit 0. Create one authorized synthetic report or use the retained fixture, search, filter, retrieve its photo and update only the synthetic report through SSH-tunneled admin. Confirm public `resolved` status. |
| 06:30–09:00 | M3 | Show the LabRole allowed/denied results, the UUID-based XFS check and DB bind, current S3 controls and a fresh signed photo GET. Distinguish the historical sample snapshot restore from the isolated logical restore. |
| 09:00–11:00 | M5 | Show `check-aws.ps1`, an aggregate CPU sample, guest memory/disk, a redacted log sample, and the dated cost table. Explain storage charges after shutdown. |
| 11:00–14:00 | M6 with M4 | Present the controlled 502 evidence, guarded recreation with new app/DB container IDs, 200 recovery, same cluster and seven preexisting rows, and the resolved fixture with an unchanged image hash. Perform a fresh read of the preserved fixture. Start closeout. |

If asked to repeat the controlled failure, budget it outside the 14-minute slot and obtain authorization for the interruption. Record the fixture and image baseline, stop the app, observe exited app/healthy DB/HTTP 502, and execute the guarded recreation steps from the command reference. Use `rm -f app db migrate` only for the exact stopped project containers. Do not pass volume-removal flags. [Failure and recovery commands](FINAL_DEMO_COMMANDS.md#diagnose-and-recover)

## Common failures

| Symptom | First check | Recovery |
| --- | --- | --- |
| `ExpiredToken` | Verify the fixed `campus-lab` profile | Refresh in Learner Lab privately and rerun preflight. Reserve time for cleanup before retrying a start. |
| Health times out | Confirm current address, approved source, EC2 checks and saved host alias | Check guarded start results and Nginx/app health over trusted SSH. Keep ingress limited to the approved source. |
| HTTP 502 or app exited | Compose status, app logs, Nginx upstream logs and PostgreSQL health | Verify the EBS guard, recover through the systemd unit and recheck readiness and fixture. |
| Admin 401 or 403 | Check loopback tunnel, protected credentials, current form/Origin | Use the tunnel and reload the live form. Avoid printing secrets or bypassing admin protections. |
| Photo 403 | Check fresh signature, expiry, exact fixture and workload identity | Reload to obtain a fresh signed URL. Record anonymous and IAM-denial checks separately. |
| Closeout error | Inspect the exact private run record and fresh EC2/rules | Retry the guarded stop while lab access remains active. Independently confirm baseline. |

## Mandatory closeout

1. M5 closes the owned admin tunnel with Ctrl+C in its terminal.

   ```powershell
   pwsh -NoProfile -File .\scripts\stop-aws.ps1 '-Confirm:$false'
   pwsh -NoProfile -File .\scripts\verify-aws-iam.ps1 -PreflightOnly
   pwsh -NoProfile -File .\scripts\check-aws.ps1
   Test-NetConnection 127.0.0.1 -Port 18001 -InformationLevel Quiet -WarningAction SilentlyContinue
   ```

2. M6 records stopped EC2, restored SSH-only ingress, closed port (`False`), removed private run state and retained EBS/snapshot/bucket. Use the override for a preexisting running instance only with the owner's stop authorization. Preserve the fixture and retained resources. [Verified rehearsal closeout](../../evidence/milestone-c/phase-03/closeout.txt)

Use the documented isolated local workflow if AWS is unavailable, and label any live cloud paths that could not be demonstrated. Ask each student one cross-area question and one what-if question. [Submission checklist](SUBMISSION_CHECKLIST.md)
