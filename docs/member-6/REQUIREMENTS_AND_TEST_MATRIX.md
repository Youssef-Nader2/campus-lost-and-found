# Member 6 integrated requirements and test matrix

**Audit date:** 2026-12-01 (Africa/Cairo)
**Scope:** final M6 live verification of existing resources in `campus-lab` / `us-east-1`, plus M1–M5 evidence and M6 local synthetic validation. No new infrastructure resource, IAM policy, or application change was made; two temporary source-restricted security-group rules were added and removed through the existing guarded M5 workflow. No credentials, user records, or S3 photos were exported.
**Authority:** the official CSE363 assignment takes precedence over the proposed blueprint. The student confirmed team/instructor approval; this audit does not treat that statement as independently verified approval evidence.

## Status and evidence rules

- **PASS** means the stated test/evidence succeeded for its recorded scope. It does not extend beyond the scope described below.
- **PARTIAL** means useful evidence exists but a required integrated or independently attributable result remains open.
- **M6 live** means the final integrated run used the existing approved AWS profile/resources; **M6 local** means a local synthetic test. **Prior-member evidence** means the earlier result was reused, not rerun. Every status is limited to the described input and observation.
- The final state below is a fresh read after Phase 02 cleanup, not an assumption based on an earlier report.

## Requirements R1–R8

| ID | Finding | Status | Evidence and qualification |
|---|---|---|---|
| R1 — EC2 deployment and access | The existing Linux EC2 application was deployed and exercised from the approved operator source during M4. M6 restarted the same instance, verified current HTTP health on TCP/8080, then stopped it. The demo used source-restricted HTTP, not production HTTPS. | PASS, scoped | [M4 deployment](../member-4/PHASE_02_REPORT.md), [M4 closeout](../member-4/PHASE_03_REPORT.md), [M5 operations](../member-5/PHASE_02_REPORT.md), and [M6 live evidence](../../evidence/member-6/phase-02/live-validation.json). Current final state: stopped. |
| R2 — VPC and network isolation | M6 reconciled the existing VPC, public/private subnet routes, security group, app path, direct DB/admin probes, and actual guest listener/publish configuration. TCP/5432 and TCP/8001 probes timed out; live SG reads showed no rules for them. A timeout does not identify a filtering layer. | PASS, scoped | [M6 live evidence](../../evidence/member-6/phase-02/live-validation.json), [guest listener check](../../evidence/member-6/phase-02/guest-listener-check.sh), and [rendered as-built diagram](aws-as-built.png). Final SG is back to its saved SSH-only ingress. No second authorized source was available for an unauthorized-source SSH probe. |
| R3 — IAM and permissions | Assignment page 8's LabInstanceProfile/LabRole alternative is used. The actual workload role's S3 put/get succeeded; M4 recorded a read-only iam:GetPolicy denial. LabRole is broad and not least privilege; no IAM user/role or lab policy was created or changed. | PASS under the course alternative, with limitation | [M3 Phase 02 IAM matrix](../member-3/PHASE_02_IAM_MATRIX.md), [M3 Phase 03](../member-3/PHASE_03_REPORT.md), [M3 Phase 04](../member-3/PHASE_04_REPORT.md), and [M4 closeout](../member-4/PHASE_03_REPORT.md). Evidence is reused from prior members; no credentials were placed in M6 evidence. |
| R4 — separate EBS and recovery | The encrypted separate EBS data volume is mounted by UUID and persisted synthetic data through remount and EC2 stop/start. M3's retained snapshot restored a sample file to a temporary volume. M4 separately completed an isolated synthetic-only PostgreSQL logical backup/restore. | PASS for documented synthetic/sample recovery | [M3 EBS report](../member-3/PHASE_03_REPORT.md), [M3 snapshot report](../member-3/PHASE_05_FINAL_REPORT.md), [M4 PostgreSQL restore](../member-4/PHASE_03_REPORT.md). No real user rows were exported or restored. M4 records that SSH returned 127 after the remote PASS because a trailing carriage return was interpreted as a separate command; dump, restore, assertions, and cleanup had already completed successfully. |
| R5 — private versioned S3 | Bucket privacy controls, encryption, versioning, current/prior object retrieval, presigned access and anonymous denial were verified. The app photo path and checksum were validated. Retained object versions continue to use storage. | PASS, scoped | [M3 Phase 04 report](../member-3/PHASE_04_REPORT.md) and sanitized [S3 live evidence](../../evidence/member-3/phase-04/live-results.json); [M4 photo validation](../member-4/PHASE_02_REPORT.md) and [closeout](../member-4/PHASE_03_REPORT.md). |
| R6 — Docker and runtime | App and PostgreSQL cooperate through Compose with migrations, health checks, internal DB networking, persistence and restart/recovery procedures. The runtime image is multi-stage and runs as UID/GID 10001. M1's controlled standard/slim measurement was 1,590,349,451 bytes vs 306,461,774 bytes (slim 80.73% smaller); build times were not fairly compared. M4's final image was 348,125,348 bytes, 11.84% larger than M1's 311,269,126-byte candidate after the base changed from Bookworm to Trixie and hardening changed. M4's scan reported 0 critical/high, 6 medium, 29 low, and 1 unspecified at scan time; remaining findings are not cleared. | PASS with measured tradeoffs | [M4 Phase 01 report](../member-4/PHASE_01_REPORT.md), [image scan](../../evidence/member-4/phase-01/image-scan-full.md), [M1 research](../research-summary.md), and [ADR 003](../adr/003-python-base-image.md). M6 rebuilt the current source using ordinary Docker layer cache; it does not claim a no-cache build. |
| R7 — reusable AWS CLI operations | M6 used the existing fixed-profile scripts for preflight, guarded start, resource/status reads, and guarded cleanup. The final independent read confirmed stopped EC2, retained encrypted data volume/snapshot, S3 controls, restored ingress and removed private run state. | PASS, scoped | [M6 live evidence](../../evidence/member-6/phase-02/live-validation.json), [M5 Phase 02 report](../member-5/PHASE_02_REPORT.md), and [M5 live evidence](../../evidence/member-5/phase-02/live-validation.json). Private manifest and SSH material remained outside Git. |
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
- **Steps:** M6 reconciled the existing VPC/subnets/routes, project security group, profile, EBS/snapshot and S3 controls before start. It used the M5 guarded start workflow, issued an external GET to the operator-restricted app health endpoint and bounded TCP connect probes to ports 5432 and 8001, then correlated outcomes with live SG rules and a fresh strict-SSH guest check of systemd, Docker port publication and host listeners. It tested admin reachability through a loopback-only SSH tunnel. M3/M4 allowed/denied IAM and storage evidence was reused.
- **Expected:** allowed path works, blocked paths fail for an evidenced control, permitted workload action works, and an allowed-to-test denied action is recorded.
- **Actual:** the live external health endpoint returned HTTP 200 with body status `ready`. External TCP probes to 5432 and 8001 timed out. Live security-group reads showed no ingress for either port; the active rules during the bounded run were source-restricted SSH and temporary operator-scoped TCP/8080. Strict SSH passed using the stored ED25519 host key. Guest results: Compose, Nginx and admin services active; one app and one DB container; app published only as `127.0.0.1:8000`; admin listener at `127.0.0.1:8001`; no wildcard admin bind, PostgreSQL host listener, or DB port publication; local health 200. The strict-SSH admin tunnel reached `/admin` and returned 401, an authentication challenge. The tunnel used local loopback only and was closed. The final independent read confirmed EC2 stopped, the single saved SSH-only rule restored, run state removed, and local tunnel port closed. A timeout alone does not prove the security-group layer; the configuration and guest checks are separate corroborating evidence. No second authorized source was available for an unauthorized-source SSH test.
- **Expected:** one authorized app path succeeds, direct DB/admin paths are unavailable externally, and independent configuration/listener evidence shows the intended boundaries remain in place.
- **Date/result:** 2026-12-01; PASS, scoped to the current operator source and the observed deployment window.
- **Evidence/provenance:** M6 live evidence and sanitized guest script under `evidence/member-6/phase-02/`; [M2 network report](../member-2/network-as-built.md), [M4 deployment](../member-4/PHASE_02_REPORT.md), [M4 closeout](../member-4/PHASE_03_REPORT.md), [M3 IAM matrix](../member-3/PHASE_02_IAM_MATRIX.md), and [M6 diagram](aws-as-built.png). M3/M4 S3 Put/Get and IAM denial evidence is reused, not rerun.

### T7 — AWS CLI and reusable operations

- **Goal:** demonstrate repeatable AWS operations across services with safe inputs and observable results.
- **Steps:** M5 ran fixed-profile PowerShell 5.1 inventory, guarded start, CloudWatch and guest diagnostics, guarded cleanup, independent post-checks, malformed-manifest rejection and idempotent stop.
- **Expected:** scripts constrain profile/region and selectors, reject invalid input before mutation, return sanitized status and clean up safely.
- **Actual:** M5 recorded successful start/stop and monitoring, malformed input was rejected before an AWS write, and second stop passed. M6 separately ran the preflight, started only the existing EC2 instance through the guarded workflow, verified its status and guest, ran the guarded cleanup and independently confirmed the stopped state and retained data/security baselines.
- **Date/result:** 2026-12-01; PASS, scoped to the M6 guarded start/stop run and independent post-cleanup read.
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
| Milestone C — final submission | PARTIAL pending human completion | The technical report, editable/rendered diagram, demo plan, matrix, README and sanitized evidence are prepared. The six students must supply actual names/contributions and complete independent human review; retain separate approval evidence if required by the instructor. |
| Source, dependencies, Docker/Compose and README | PRESENT | README now gives the exact Windows PowerShell 5.1 commands from the repository root: `.\scripts\start-local.ps1` and `.\scripts\stop-local.ps1`. The site is `http://127.0.0.1:18080/`; host-native admin is `http://127.0.0.1:8001/admin`. The workflow preserves named volumes and does not call AWS. Dependency locks, `.env.example`, Dockerfile and Compose files are present. |
| As-built architecture | COMPLETE, scoped | M6 reconciled live topology and runtime boundaries and rendered an editable SVG plus PNG at [aws-as-built.svg](aws-as-built.svg) and [aws-as-built.png](aws-as-built.png). Diagram reflects the stopped final state and distinguishes temporary validation-window ingress from the restored baseline. |
| Research decisions and measurements | PRESENT, QUALIFIED | Four ADRs, research synthesis and cost assumptions exist. The M1 standard/slim size result is measured; build-time comparison is explicitly not fair. M4 final image grew 11.84% over the earlier candidate after OS/hardening changes, so it is not a size-improvement claim. |
| Test and backup evidence | PRESENT, QUALIFIED | M2–M6 reports and sanitized JSON/screenshots are present. T6 remains partial for the integrated current stack. T5 verifies sample-file and synthetic-only PostgreSQL recovery, not a live database restore. |
| Cost analysis | PRESENT, QUALIFIED | Planning scenarios and assumptions exist. The observed Cost Explorer amount is account-wide and cannot be attributed to the project. |
| Contributions and AI declaration | PRESENT, human fields open | [CONTRIBUTIONS.md](../../CONTRIBUTIONS.md) and [AI_ASSISTANCE.md](../../AI_ASSISTANCE.md) record attributed AI assistance and leave student identity/review fields for the team. M3 Phase 04/05 individual contributions remain unconfirmed. |
| Demo plan and final team report | COMPLETE, scoped | The 12–15 minute six-speaker run sheet is [DEMO_PLAN.md](DEMO_PLAN.md); the 5–10 page editable report and verified PDF are [FINAL_TECHNICAL_REPORT.docx](FINAL_TECHNICAL_REPORT.docx) and [FINAL_TECHNICAL_REPORT.pdf](FINAL_TECHNICAL_REPORT.pdf). |

## Phase 02 handoff

Phase 02 completed the bounded live T6 check, rendered the current AWS diagram, assembled the technical report/demo plan/checklist, and independently verified cleanup. Remaining human actions are to enter all six students' names and actual contributions, complete human review, and retain independent approval evidence if the instructor requires it. No further AWS or application work is claimed as pending.
