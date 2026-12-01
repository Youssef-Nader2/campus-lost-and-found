# Member 6 integrated requirements and test matrix

**Audit date:** 2026-12-01 (Africa/Cairo)
**Scope:** repository artifacts and local synthetic validation. No AWS command, instance start, cloud write, credential refresh, or new cloud resource was used for this phase.
**Authority:** the official CSE363 assignment takes precedence over the proposed blueprint. The student confirmed team/instructor approval; this audit does not treat that statement as independently verified approval evidence.

## Status and evidence rules

- **PASS** means the stated test/evidence succeeded for its recorded scope. It does not extend beyond the scope described below.
- **PARTIAL** means useful evidence exists but a required integrated or independently attributable result remains open.
- **M6 reproduced** means this phase ran the test locally using synthetic data. **Prior-member evidence** means the cited earlier report/evidence was inspected and reused, not rerun. **Pending** means no pass is claimed.
- The stopped AWS instance and M5 closeout are historical state evidence for this local-only phase, not a fresh cloud inventory.

## Requirements R1–R8

| ID | Finding | Status | Evidence and qualification |
|---|---|---|---|
| R1 — EC2 deployment and access | The existing Linux EC2 application was deployed and exercised from the approved operator source during M4. The public demonstration used HTTP on TCP/8080 restricted to the operator /32; no production HTTPS claim is made. | PASS, scoped | M4 Phase 02/03 reports and M5 Phase 02 live closeout. The instance is now stopped per M5 cleanup. See [M4 deployment](../member-4/PHASE_02_REPORT.md), [M4 closeout](../member-4/PHASE_03_REPORT.md), and [M5 operations](../member-5/PHASE_02_REPORT.md). |
| R2 — VPC and network isolation | The custom VPC, public/private subnet split, IGW/public route, private local-only route, and security groups are documented. App path was allowed; database/admin ingress was restricted. Historical negative probes and configuration evidence exist, but current integrated live negative paths were not independently rerun by M6. | PARTIAL | [As-built network notes](../member-2/network-as-built.md), [network diagram source](../member-2/network-diagram-as-built.mmd), M2 Phase 04 result `evidence/member-2/phase-03/direct-console/phase04-result-e295a81c994f.json`. A rendered as-built AWS diagram is still needed. T6 details below. |
| R3 — IAM and permissions | Assignment page 8's LabInstanceProfile/LabRole alternative is used. The actual workload role's S3 put/get succeeded; M4 recorded a read-only iam:GetPolicy denial. LabRole is broad and not least privilege; no IAM user/role or lab policy was created or changed. | PASS under the course alternative, with limitation | [M3 Phase 02 IAM matrix](../member-3/PHASE_02_IAM_MATRIX.md), [M3 Phase 03](../member-3/PHASE_03_REPORT.md), [M3 Phase 04](../member-3/PHASE_04_REPORT.md), and [M4 closeout](../member-4/PHASE_03_REPORT.md). Evidence is reused from prior members; no credentials were placed in M6 evidence. |
| R4 — separate EBS and recovery | The encrypted separate EBS data volume is mounted by UUID and persisted synthetic data through remount and EC2 stop/start. M3's retained snapshot restored a sample file to a temporary volume. M4 separately completed an isolated synthetic-only PostgreSQL logical backup/restore. | PASS for documented synthetic/sample recovery | [M3 EBS report](../member-3/PHASE_03_REPORT.md), [M3 snapshot report](../member-3/PHASE_05_FINAL_REPORT.md), [M4 PostgreSQL restore](../member-4/PHASE_03_REPORT.md). No real user rows were exported or restored. M4 records that SSH returned 127 after the remote PASS because a trailing carriage return was interpreted as a separate command; dump, restore, assertions, and cleanup had already completed successfully. |
| R5 — private versioned S3 | Bucket privacy controls, encryption, versioning, current/prior object retrieval, presigned access and anonymous denial were verified. The app photo path and checksum were validated. Retained object versions continue to use storage. | PASS, scoped | [M3 Phase 04 report](../member-3/PHASE_04_REPORT.md) and sanitized [S3 live evidence](../../evidence/member-3/phase-04/live-results.json); [M4 photo validation](../member-4/PHASE_02_REPORT.md) and [closeout](../member-4/PHASE_03_REPORT.md). |
| R6 — Docker and runtime | App and PostgreSQL cooperate through Compose with migrations, health checks, internal DB networking, persistence and restart/recovery procedures. The runtime image is multi-stage and runs as UID/GID 10001. M1's controlled standard/slim measurement was 1,590,349,451 bytes vs 306,461,774 bytes (slim 80.73% smaller); build times were not fairly compared. M4's final image was 348,125,348 bytes, 11.84% larger than M1's 311,269,126-byte candidate after the base changed from Bookworm to Trixie and hardening changed. M4's scan reported 0 critical/high, 6 medium, 29 low, and 1 unspecified at scan time; remaining findings are not cleared. | PASS with measured tradeoffs | [M4 Phase 01 report](../member-4/PHASE_01_REPORT.md), [image scan](../../evidence/member-4/phase-01/image-scan-full.md), [M1 research](../research-summary.md), and [ADR 003](../adr/003-python-base-image.md). M6 rebuilt the current source using ordinary Docker layer cache; it does not claim a no-cache build. |
| R7 — reusable AWS CLI operations | M5 used guarded PowerShell 5.1 scripts for inventory, start/monitor/stop, invalid-input rejection, ingress restoration and idempotent stop across EC2, EBS/S3 inventory and CloudWatch. CLI results were sanitized; private manifest and SSH material stayed outside Git. | PASS, prior-member evidence | [M5 Phase 02 report](../member-5/PHASE_02_REPORT.md) and [sanitized live evidence](../../evidence/member-5/phase-02/live-validation.json). M6 did not repeat AWS operations. |
| R8 — operations, monitoring, recovery and cost | M4 demonstrated guarded operator-driven recovery after a controlled container stop; M5 reused that evidence and read EC2/CloudWatch and guest diagnostics, then verified cleanup. Cost analysis is explicit: the USD 0.1178298847 Cost Explorer result is account-wide for its query window, not a project bill; retained EBS/snapshot/S3 storage can continue to cost while EC2 is stopped. | PASS with qualifications | [M4 recovery](../member-4/PHASE_03_REPORT.md), [M5 operations](../member-5/PHASE_02_REPORT.md), and [cost assumptions](../research-cost-assumptions.md). Recovery is operator-driven, not automatic; no final invoice is claimed. |

## Minimum tests T1–T8

### T1 — Deployed endpoint and meaningful workflow

- **Goal:** create and retrieve a meaningful lost/found workflow.
- **Steps:** M4 used the deployed public site from the restricted operator source; M6 ran health/home, synthetic lost and found creation, search/filter, API and UI detail retrieval, and synthetic photo upload/retrieval on the isolated local Compose stack.
- **Expected:** endpoint responds and created data can be searched and retrieved.
- **Actual:** M4 public workflow returned success over operator-restricted HTTP; M6 17/17 pre-restart checks passed, including health/home 200, create 201, search/detail 200, and PNG retrieval 200 with matching SHA-256. The M4 endpoint was HTTP-only, not public production HTTPS.
- **Date/result:** 2026-12-01; PASS for these scopes.
- **Evidence/provenance:** M6 reproduced: [before-restart results](../../evidence/member-6/phase-01/local-workflow-before.json), [home screenshot](../../evidence/member-6/phase-01/local-ui/home.png), [detail screenshot](../../evidence/member-6/phase-01/local-ui/report-detail.png). Prior evidence: [M4 Phase 02](../member-4/PHASE_02_REPORT.md).

### T2 — Compose cooperation, status, logs and health

- **Goal:** show two useful services communicate and report health.
- **Steps:** inspect Compose structure; build from a clean source archive; run app, PostgreSQL, migration and health checks; run the locked Python integration suite against an isolated PostgreSQL 18.6 test database.
- **Expected:** app/database cooperate, migration completes, service health is observable, tests pass.
- **Actual:** M6 image build/start passed; app and DB were running with loopback-only local app/database bindings and host-native loopback admin; DB-backed health returned 200 with status `ready`; migrations and Alembic check exited 0; 143 tests passed, 1 Windows-only FIFO test skipped, Ruff passed. Docker reused normal layer cache. Seven PowerShell 5.1 scripts parsed successfully.
- **Date/result:** 2026-12-01; PASS.
- **Evidence/provenance:** M6 reproduced: [local validation](../../evidence/member-6/phase-01/local-validation.json), [regression results](../../evidence/member-6/phase-01/local-regression.json); prior structure and recovery: [M4 Compose evidence](../../evidence/member-4/phase-01/compose-structure.json) and [recovery results](../../evidence/member-4/phase-01/recovery-results.json).

### T3 — Record and photo persistence

- **Goal:** retrieve data after container recreation or a normal stop/start.
- **Steps:** M4 recreated app/database containers; M3 remounted EBS and tested EC2 stop/start; M6 stopped and restarted the local system with the M5 scripts, then repeated record, status, filter, photo and hash checks.
- **Expected:** existing synthetic data remains readable and unaltered.
- **Actual:** prior-member checks passed; M6 10/10 post-restart checks passed, including all three synthetic records, resolved status, filtering and identical photo SHA-256. Both M6 project volumes remained after stop. Existing M5 containers/volumes were not touched.
- **Date/result:** prior evidence 2026-11-30 to 2026-12-01; M6 2026-12-01; PASS for synthetic/sample data.
- **Evidence/provenance:** M6 reproduced: [after-restart results](../../evidence/member-6/phase-01/local-workflow-after.json), [local validation](../../evidence/member-6/phase-01/local-validation.json). Prior evidence: [M3 EBS](../member-3/PHASE_03_REPORT.md), [M4 recovery](../../evidence/member-4/phase-01/recovery-results.json), and [M4 closeout](../member-4/PHASE_03_REPORT.md).

### T4 — S3 version history and controlled access

- **Goal:** demonstrate versioned object storage, retrieval and access control.
- **Steps:** M3 created two synthetic object versions, retrieved the prior/current version, used a presigned URL, and tried anonymous retrieval; M4 validated the app photo flow.
- **Expected:** versions differ and are retrievable through approved access; anonymous access is denied.
- **Actual:** private bucket controls and encryption were enabled; both versions were read; presigned content matched; anonymous GET returned 403; app photo returned image/png with matching bytes/hash.
- **Date/result:** 2026-11-30 to 2026-12-01; PASS.
- **Evidence/provenance:** prior-member evidence: [M3 live results](../../evidence/member-3/phase-04/live-results.json), [M3 report](../member-3/PHASE_04_REPORT.md), [M4 Phase 02](../member-4/PHASE_02_REPORT.md). M6's local photo test used a separate synthetic image and did not call S3.

### T5 — Snapshot and restore

- **Goal:** verify retained EBS snapshot recovery or a documented permitted equivalent.
- **Steps:** M3 snapshotted the separate encrypted data volume, restored it to a temporary encrypted volume, read-only mounted it, and compared a synthetic fixture checksum. M4 separately used pg_dump/pg_restore with live schema only and synthetic database records in isolated temporary databases.
- **Expected:** restored sample matches; temporary artifacts are removed; live data remains untouched.
- **Actual:** M3 sample-file checksum/UUID/source checks passed and temporary restore volume was removed; M4 restored schema and one synthetic row with matching schema and digest, removed temporary databases/archives. No real application rows were dumped or restored. M4's trailing-CR SSH exit 127 occurred after full remote PASS and cleanup.
- **Date/result:** 2026-11-30 to 2026-12-01; PASS for sample and synthetic-only recovery, not live-record recovery.
- **Evidence/provenance:** prior-member evidence: [M3 Phase 05](../member-3/PHASE_05_FINAL_REPORT.md), [M3 restore JSON](../../evidence/member-3/phase-05/live-results.json), [M4 PostgreSQL restore JSON](../../evidence/member-4/phase-03/postgres-logical-restore.json), [M4 closeout](../member-4/PHASE_03_REPORT.md).

### T6 — Network paths and IAM allowed/denied evidence

- **Goal:** show one allowed and two blocked network paths plus permitted IAM allow/deny evidence.
- **Steps:** M2 verified the approved SSH path with strict host-key checking and read SG configuration. During its temporary positive-control window, listeners on TCP/5432 and TCP/8001 were confirmed listening while external probes timed out; the temporary listeners were removed and SSH baseline restored. M4/M3 verified public app access, loopback-only admin, no public DB/admin rules, S3 Put/Get, and a read-only iam:GetPolicy denial. M6 did not run AWS tests.
- **Expected:** allowed path works, blocked paths fail for an evidenced control, permitted workload action works, and an allowed-to-test denied action is recorded.
- **Actual:** strict SSH passed; TCP/5432 and TCP/8001 probes timed out with temporary listeners active; SG configuration denied those ports. These outcomes are useful but historical. A timeout alone cannot identify the filtering layer or a particular SG rule. M4's public `/admin` HTTP 404 is an application route result, not a TCP denial. M4 records workload S3 Put/Get allowed and iam:GetPolicy AccessDenied. The public app worked on TCP/8080 from the restricted operator source. Current integrated direct network paths were not retested because Phase 01 forbade cloud operations and the instance was stopped at M5 closeout.
- **Date/result:** 2026-11-30 to 2026-12-01; PARTIAL for current integrated verification.
- **Evidence/provenance:** prior-member evidence: `evidence/member-2/phase-03/direct-console/phase04-result-e295a81c994f.json`, [M2 Phase 05](../member-2/PHASE_05_FINAL_REPORT.md), [M4 closeout](../member-4/PHASE_03_REPORT.md), [M3 IAM matrix](../member-3/PHASE_02_IAM_MATRIX.md). M6 pending.
- **Smallest Phase 02 close:** during one bounded approved session, use the existing M5 manifest/scripts and same authorized source to verify the current app path on 8080 and direct 5432/8001 denial while correlating each result with live SG rules and listener/bind state. Do not spoof an unauthorized SSH source. Retain the existing positive-listener evidence if repeating it would add risk or cost; record exactly which layer each check proves.

### T7 — AWS CLI and reusable operations

- **Goal:** demonstrate repeatable AWS operations across services with safe inputs and observable results.
- **Steps:** M5 ran fixed-profile PowerShell 5.1 inventory, guarded start, CloudWatch and guest diagnostics, guarded cleanup, independent post-checks, malformed-manifest rejection and idempotent stop.
- **Expected:** scripts constrain profile/region and selectors, reject invalid input before mutation, return sanitized status and clean up safely.
- **Actual:** M5 recorded successful start/stop and monitoring, malformed input was rejected before an AWS write, original ingress baseline/storage were retained, and second stop passed. M6 inspected the reports/evidence but did not rerun AWS CLI.
- **Date/result:** 2026-12-01; PASS, prior-member evidence.
- **Evidence/provenance:** [M5 report](../member-5/PHASE_02_REPORT.md), [M5 sanitized evidence](../../evidence/member-5/phase-02/live-validation.json), scripts under `scripts/`. No secret manifest or trusted SSH material is in Git.

### T8 — Failure diagnosis, recovery and monitoring

- **Goal:** diagnose a stopped/unhealthy container, recover safely, and report health/cost observations.
- **Steps:** M4 stopped PostgreSQL and observed app health 503, inspected status/logs, then used the guarded systemd recovery path; M5 reused that controlled failure evidence and read EC2/CloudWatch and guest diagnostics.
- **Expected:** failure is detectable, a guarded operator can recover it, and cleanup/cost limits are explained.
- **Actual:** PostgreSQL stop caused health 503; operator recovery restored healthy 200. M5 reported nine CPU samples (3.51% average, 9.27% maximum), zero maximum EC2 status-failure samples, guest memory 23% and EBS use 2%. Recovery is operator-driven, not automatic. Cost Explorer value is account-wide, not a project charge.
- **Date/result:** 2026-12-01; PASS with scope limits, prior-member evidence.
- **Evidence/provenance:** [M4 recovery](../../evidence/member-4/phase-01/recovery-results.json), [M4 closeout](../member-4/PHASE_03_REPORT.md), [M5 operations](../member-5/PHASE_02_REPORT.md), [cost assumptions](../research-cost-assumptions.md).

## Milestones and final deliverables

| Item | Status | Evidence and remaining work |
|---|---|---|
| Milestone A — proposal and architecture | PARTIAL | Proposal, scope, costs and architecture exist. Student-reported instructor/team approval is recorded, while proposal/ADR pages still show the original pending state; no independent approval record or six confirmed student names was found in this audit. Reconcile the final package without rewriting historical proposal evidence. |
| Milestone B — working system and vertical slice | COMPLETE | M4 deployment/local stack, M3 storage, M5 operations and M6 local synthetic workflow and regression evidence exist. |
| Milestone C — final submission | PARTIAL | Repository, source, dependencies, Docker/Compose, scripts, reports, sanitized evidence and cost analysis exist. A single 5–10 page team report and a dedicated 12–15 minute demo plan were not located. Final package must reconcile names/contributions and include the rendered as-built AWS diagram. |
| Source, dependencies, Docker/Compose and README | PRESENT | README now gives the exact Windows PowerShell 5.1 commands from the repository root: `.\scripts\start-local.ps1` and `.\scripts\stop-local.ps1`. The site is `http://127.0.0.1:18080/`; host-native admin is `http://127.0.0.1:8001/admin`. The workflow preserves named volumes and does not call AWS. Dependency locks, `.env.example`, Dockerfile and Compose files are present. |
| As-built architecture | PARTIAL | Logical app diagram [docs/architecture.svg](../architecture.svg) and AWS diagram source [network-diagram-as-built.mmd](../member-2/network-diagram-as-built.mmd) exist. Render and reconcile the AWS diagram against the final deployed state; the logical diagram is not by itself an AWS as-built diagram. |
| Research decisions and measurements | PRESENT, QUALIFIED | Four ADRs, research synthesis and cost assumptions exist. The M1 standard/slim size result is measured; build-time comparison is explicitly not fair. M4 final image grew 11.84% over the earlier candidate after OS/hardening changes, so it is not a size-improvement claim. |
| Test and backup evidence | PRESENT, QUALIFIED | M2–M6 reports and sanitized JSON/screenshots are present. T6 remains partial for the integrated current stack. T5 verifies sample-file and synthetic-only PostgreSQL recovery, not a live database restore. |
| Cost analysis | PRESENT, QUALIFIED | Planning scenarios and assumptions exist. The observed Cost Explorer amount is account-wide and cannot be attributed to the project. |
| Contributions and AI declaration | PRESENT, INCOMPLETE | [CONTRIBUTIONS.md](../../CONTRIBUTIONS.md) and [AI_ASSISTANCE.md](../../AI_ASSISTANCE.md) record AI-assisted work, but names and independent human reviews remain to be confirmed. This phase records only M6 work supported by this run. M3 Phase 04/05 individual contributions are not yet recorded. |
| Demo plan and final team report | NOT FOUND | Add a concise demo run sheet and 5–10 page report in Phase 02, using the existing safe startup/cleanup procedures and synthetic data. |

## Phase 02 handoff

Only these required items remain for the integrated audit/package: (1) bounded live verification of T6 on the existing deployment; (2) render/reconcile the AWS as-built diagram; (3) assemble the 5–10 page report and demo plan; and (4) confirm individual names/contributions and human review. Use the existing M5 scripts and private manifest for one bounded session, verify cleanup, and do not create new infrastructure. No additional approval is requested by this Phase 01 handoff.
