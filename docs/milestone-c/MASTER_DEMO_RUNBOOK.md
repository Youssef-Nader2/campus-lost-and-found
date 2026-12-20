# Master runbook for the final discussion

Reserve a setup and cleanup window around a 14-minute discussion. M5 owns each guarded AWS window. M6 records UTC, expected and actual observations. Use the approved operator workstation, current private lab session and synthetic fixtures only. Keep the private terminal, admin secret, live address and signed URL queries off-screen. [One-command demos](FINAL_LIVE_DEMO_CHEAT_SHEET.md) · [Full command reference](FINAL_DEMO_COMMANDS.md)

## Before the discussion

M5 launches the discussion from the designated checkout in PowerShell 7:

```powershell
.\scripts\start-discussion.ps1
```

The launcher detects the network, enables EC2 Instance Connect, verifies application and database health and opens the loopback-only admin tunnel. It prints the website, admin and guest connection instructions. Use it again after changing networks. [Network switch and browser access](DISCUSSION_NETWORK_SWITCH.md)

## 14-minute sequence

| Time | Member | Ordered action and expected output |
| --- | --- | --- |
| 00:00–01:30 | M1 | Trace browser, network, containers and storage on the as-built diagram. Identify the release and explain one trade-off. |
| 01:30–03:30 | M2 | Run `/health` and the bounded probes in the command reference. Show TCP 8080 HTTP 200/ready, direct TCP 5432 and 8001 unavailable, matching SG rules and guest bindings. |
| 03:30–06:30 | M4 | Show Compose app/database healthy and migration exit 0. Create one authorized synthetic report or use the retained fixture, search, filter, retrieve its photo and update only the synthetic report through SSH-tunneled admin. Confirm public `resolved` status. |
| 06:30–09:00 | M3 | In the EC2 guest, run `sudo campus-lf-iam-demo`. Expect LabRole via `iam-role`, `HeadObject` HTTP 200, `iam:GetPolicy` HTTP 403 `AccessDenied`, and overall PASS. Show the XFS check, DB bind, S3 controls and fresh signed photo GET. Distinguish both scoped historical restores. [Guest demo instructions](GUEST_IAM_DEMO.md) |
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

Close browser-based guest shells, then run:

```powershell
.\scripts\stop-aws.ps1 -StopPreexistingInstance -Confirm:$false
```

M6 records that EC2 is stopped, the tunnel is closed and the original SSH-only ingress is restored. EBS, S3 and the snapshot are retained. [Submission checklist](SUBMISSION_CHECKLIST.md)
