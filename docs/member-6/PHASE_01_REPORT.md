# Member 6 Phase 01 — Integrated Audit and Local Validation

**Date:** 2026-12-01 (Africa/Cairo)
**Result:** Local validation PASS; integrated audit PARTIAL only for the specifically identified live-network and final-package gaps.
**Scope:** Local repository/evidence audit and synthetic testing only. No AWS CLI/MCP, cloud writes, instance start, credential refresh, or new resources.

## Work completed

- Reviewed the official CSE363 assignment, repository guidance, README, integration contracts, ADRs, and M1–M5 reports/evidence. The official assignment was left unchanged.
- Confirmed M5 is integrated into the `origin/main` base used by this branch. Work was isolated in the existing `member-6/testing-documentation` worktree; other member worktrees and data were not changed.
- Inspected the recorded VPC, IAM, EBS, snapshot, S3, Compose, recovery, operations, cost, contribution and AI evidence. Reconciled historical statuses in the [requirements/test matrix](REQUIREMENTS_AND_TEST_MATRIX.md), including the exact temporary-listener network test results and the post-PASS SSH carriage-return note.
- Reproduced the local Windows workflow with Windows PowerShell 5.1 and Docker Desktop from a clean source archive under an isolated Compose project and unique ports. Used synthetic reports and a synthetic PNG only. The build reused normal Docker layer cache; this is not claimed as a no-cache build.
- Exercised the M5 start/stop scripts, health/home, lost/found creation, search, detail, photo upload/retrieval, public-admin 404, unauthenticated admin 401, authenticated admin access, Origin/CSRF denials and a CSRF-protected transition to Resolved. Repeated checks after normal stop/start and confirmed records/status/photo hash persisted.
- Captured two actual local UI screenshots in Microsoft Edge 158.0.4370.45. No Playwright MCP was available; the screenshots used the installed Edge headless browser. Admin auth and CSRF were checked over HTTP without saving a password or taking an authenticated screenshot.
- Completed the regression checks once: 143 passed, 1 Windows-only FIFO test skipped because `os.mkfifo` is unavailable, zero pytest warnings reported; Alembic upgrade/check and Ruff passed; 7 PowerShell 5.1 scripts parsed. `pip check` found no broken dependency requirements.
- Stopped all M6-owned containers and verified stopped state. Retained the two M6 synthetic test volumes; existing M5 project containers and volumes were not modified. No application-code defect was found or changed. The test-only Compose copy needed a port correction because the admin runner hardcodes 8001, and the helper was aligned to the app's actual healthy value `ready`; neither changed tracked product code.

## Actual local results

| Check | Actual result |
|---|---|
| Windows PowerShell | 5.1.26100.9818; startup, stop and restart succeeded; 7 scripts parsed. |
| Docker image and stack | Build and startup PASS; app and DB used loopback bindings; DB health/status `ready`; migration completed. |
| Before restart | 17 checks passed: health/home, synthetic lost/found create, filter/search/detail, photo upload/retrieval and hash, public admin route hidden, unauthenticated 401, authenticated admin, Origin/CSRF rejection and valid CSRF status update to Resolved. |
| Persistence | 10 post-restart checks passed; report/status/filter/photo remained; photo SHA-256 matched. Both test volumes remained. |
| Regression | 143 passed, 1 skipped, 0 warnings reported; Alembic upgrade/check and Ruff passed. PostgreSQL 18.6 test service used tmpfs and was removed after the run. |
| Cleanup | M6 containers stopped; 2 M6 volumes retained. No existing M5 volumes or AWS resources were changed. |

Machine-readable evidence and screenshot hashes are in [evidence/member-6/phase-01](../../evidence/member-6/phase-01/). The detailed per-test results and prior-member provenance are in the [matrix](REQUIREMENTS_AND_TEST_MATRIX.md).

## Audit findings and remaining work

R1, R3–R5, R7 and R8 have evidence for the stated scopes. R6 has the measured M1 slim-vs-standard result and verified multi-stage/non-root runtime choices, but the M4 image measured 11.84% larger than M1's earlier candidate and the scan still had medium/low/unspecified findings; no improvement is claimed from that final comparison. R2/T6 is PARTIAL: M2's strict SSH allow path passed; TCP/5432 and TCP/8001 timed out while temporary positive-control listeners were active and SG configuration denied those ports. This is prior-member evidence, not a Phase 01 live re-test; a timeout alone does not identify the filtering layer. M4 `/admin` returning 404 is an application result, not a network block. Actual app-role S3 Put/Get and iam:GetPolicy denial are recorded separately.

The only Phase 02 handoff items are a bounded integrated T6 live check on the existing deployment, rendering/reconciling the AWS as-built diagram, creating the 5–10 page report and demo plan, and confirming student names/contributions and human review. Milestone B is complete; A and C are partial as detailed in the matrix. The student's confirmation of approval is retained as a statement and is not represented as independent sign-off.

## Evidence files

- [Local validation](../../evidence/member-6/phase-01/local-validation.json)
- [Pre-restart workflow](../../evidence/member-6/phase-01/local-workflow-before.json)
- [Post-restart workflow](../../evidence/member-6/phase-01/local-workflow-after.json)
- [Regression results](../../evidence/member-6/phase-01/local-regression.json)
- [Screenshot manifest](../../evidence/member-6/phase-01/local-ui-manifest.json)
- [Requirements and test matrix](REQUIREMENTS_AND_TEST_MATRIX.md)

No merge or Phase 02 execution is included in this report.
