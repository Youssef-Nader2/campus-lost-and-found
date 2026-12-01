# Member 5 Phase 01 — Operations and Automation

**Date:** 2026-12-01

**Branch:** `member-5/automation-cost`

**Status:** Local implementation and validation complete. Live AWS verification is blocked by an expired `campus-lab` session and missing private resource configuration.

## Scope and result

Implemented Windows PowerShell 5.1 workflows for local operation, read-only AWS inventory, guarded AWS app start/stop, and cost tracking. No AWS resource was started, modified, created, or deleted. Phase 02 was not started.

The project AWS CLI is pinned in the shared helper to profile `campus-lab` and region `us-east-1`. The scripts do not accept credential, account, or endpoint overrides. Resource-specific lifecycle operations require a private manifest under `%LOCALAPPDATA%\CampusLostFound\aws-resources.json` (or `CAMPUS_LF_AWS_CONFIG`) and trusted local SSH material outside the Git worktree.

## Implemented files

- `scripts/start-local.ps1` — creates a new protected `.env` only when no project data volume exists, starts the app and migrations, prompts for a masked 32-character minimum admin password, launches the host-native admin on loopback, and checks health/authentication.
- `scripts/stop-local.ps1` — stops only containers with matching project and repository labels, verifies they are stopped, and retains database/photo volumes.
- `compose.local-admin.yaml` — publishes PostgreSQL only at `127.0.0.1:15432` for the host-native admin. Because the production backend network is internal, the opt-in overlay attaches the DB to a separate bridge with IP masquerading disabled. The admin remains on `127.0.0.1:8001` and is never published from a container.
- `scripts/check-aws.ps1` — reports only the caller role name and aggregate EC2/EBS/S3 counts, then checks exact project resources if the private manifest exists.
- `scripts/start-aws.ps1` / `scripts/stop-aws.ps1` — scope operations to manifest selectors, strict ED25519 host-key verification, the saved SSH baseline and temporary rule IDs. Stop preserves resources and stops an instance only when this run started it, unless explicitly overridden.
- `scripts/ops/common.ps1` — validates private configuration paths, rejects AWS credential/profile/endpoint overrides, sanitizes AWS CLI errors, and writes local state with restrictive ACLs.

## Verification

| Check | Result |
|---|---|
| Windows PowerShell 5.1 parser | PASS — all 6 PowerShell scripts parsed. |
| Local Compose configuration | PASS — base, local, and local-admin overlays validated. |
| Local app health | PASS — `/health` returned HTTP 200. |
| Admin isolation and authentication | PASS — unauthenticated request returned 401; authenticated loopback request returned 200. |
| Admin CSRF/status workflow | PASS — valid same-origin CSRF form changed a synthetic report to `resolved`; public API confirmed the status. |
| Synthetic photo workflow | PASS — uploaded PNG decoded to the expected pixels; the app re-encodes uploads, so byte equality to the original was not expected. The stored photo hash matched after restart. |
| Start/stop persistence | PASS — repeat start, stop, restart, and idempotent stop succeeded. The synthetic resolved record and photo survived restart; at least two named project volumes remained. Final checks found no running project containers, admin process record, or listeners on project loopback ports. |
| Python unit suite | PASS — `pytest -q tests/unit`: 52 passed, 1 skipped. One upstream Starlette/httpx deprecation warning was emitted. |
| AWS CLI versions | Observed `aws-cli/2.42.5` and `uvx 0.13.10`. |
| Read-only AWS authentication | BLOCKED — `scripts/check-aws.ps1` reported `ExpiredToken`. It stopped at STS; EC2/S3 inventory calls were not made. |
| AWS lifecycle preflight | BLOCKED — both AWS lifecycle scripts fail closed because the external private manifest is absent. The start check issued no AWS writes. |
| AWS profile/endpoint guard | PASS — synthetic non-`campus-lab` profile and endpoint overrides were rejected before an AWS call. |
| Native AWS service MCP | BLOCKED — the session exposed regional availability and documentation/region tools only (`mcp__aws__aws___get_regional_availability`, `mcp__aws__aws___list_regions`, `mcp__aws__aws___read_documentation`, `mcp__aws__aws___search_documentation`, `mcp__aws__aws___retrieve_skill`, `mcp__aws__aws___get_tasks`). No live AWS service tool such as `run_script` was exposed or invoked; CLI evidence is not represented as MCP evidence. |

### PowerShell 5.1 native-command follow-up (2026-12-01)

The reported `FAILED: Image campus-lost-and-found-api:local Building` was a false failure. Windows PowerShell 5.1 turns native stderr into error records, and normal Docker BuildKit progress on stderr was being treated as failure before the command's actual exit code was checked. The shared native-command wrapper now captures stdout and stderr separately, reads `$LASTEXITCODE` immediately, and makes all M5 native command calls decide success from that exit code. `start-local.ps1` also reuses the existing local image and only builds if it is absent.

Verified directly with Windows PowerShell 5.1.26100.9818: a synthetic native command that wrote progress to stderr and exited 0 passed; one that wrote to stderr and exited 7 returned failure with exit code 7. `start-local.ps1` started the existing image without rebuilding it; website root and `/health` returned HTTP 200; the loopback admin returned 401 without credentials and 200 with the existing local test password. `stop-local.ps1` stopped the project while retaining both named volumes. After restart, admin authentication still worked, and the pre-existing synthetic resolved report and photo hash matched. Final verification found zero running project containers, zero project listeners, and both data volumes retained.

The commands used for the read-only AWS attempt were:

```powershell
aws sts get-caller-identity --profile campus-lab --region us-east-1 --no-cli-pager --output json
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\check-aws.ps1
```

The first command's identity fields were not printed. The second pins the same profile and region for each CLI call and sanitizes errors. Do not switch profiles or bypass the expired-session result.

## Cost and remaining AWS evidence

The [cost assumptions](../research-cost-assumptions.md) now carry a date-stamped planning scenario based on published AWS prices. They are not a current bill, a lab-credit balance, or an upper bound. The actual resource inventory, stopped/running state, billed storage, snapshot bytes, S3 version growth, and Cost Explorer totals remain unverified because authentication expired. Historical M4 closeout evidence records EC2 stopped, but this report makes no fresh live-state claim.

## Handoff

Local services are stopped. Two synthetic reports and their photos remain in the ignored local test volumes as persistence fixtures; no personal data was used. The local `.env` and Docker volumes are ignored and the `.env` ACL is restricted. Do not delete volumes or use a global Docker prune.

Before an AWS phase, refresh the `campus-lab` session through the authorized lab workflow, place the exact resource manifest and strict SSH files outside the Git worktree, then rerun `scripts/check-aws.ps1`. Continue only if the role, region, exact resource selectors, instance state, volume/snapshot encryption, and S3 controls match the project handoff. M6 should witness the reusable operations and sanitized outputs. Do not treat this report as authorization to start EC2.
