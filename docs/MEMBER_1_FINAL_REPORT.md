# Member 1 consolidated report: Campus Lost & Found

**Date:** 2026-11-29. **Status:** Member 1's local foundation, research, proposal and handoffs are ready for integration review with the open conditions below. This is an input to the team's required final technical report, not a team submission, instructor approval, deployed as-built record or production release. The authoritative assignment (pp. 3–5, 7–8) takes precedence over the student-confirmed proposed blueprint.

## Phase record

| Phase | Actual Member 1 outcome | Review artifact |
|---|---|---|
| 01 | Proposed requirements, architecture and team contracts | [Phase 01](reports/member-1/PHASE_01_REPORT.md) |
| 02 | Local PostgreSQL schema, migration and repository | [Phase 02](reports/member-1/PHASE_02_REPORT.md) |
| 03 | Local FastAPI public API and separate admin app | [Phase 03](reports/member-1/PHASE_03_REPORT.md) |
| 04 | Jinja2/original CSS UI, local photo storage and form controls | [Phase 04](reports/member-1/PHASE_04_REPORT.md) |
| 05 | Four ADRs, local image measurement and preliminary cost inputs | [Phase 05](reports/member-1/PHASE_05_REPORT.md) |
| 06 | Local security review, FIFO fix, dependency updates, browser/recovery tests | [Phase 06](reports/member-1/PHASE_06_REPORT.md) |
| 07 | Proposal, candidate image investigation, current validation and M2–M6 handoffs | [Phase 07](reports/member-1/PHASE_07_REPORT.md) |

## Implemented local foundation and proposed architecture

Students can create and browse synthetic lost/found reports, search literal case-insensitive title/description substrings, combine category/kind/status filters, paginate and open details. Reports contain UUID, title, description, kind, category, location, event date, status, created timestamp and optional internal photo key. PostgreSQL migration and SQLAlchemy repository enforce the local schema. FastAPI exposes `/health`, public JSON create/list/detail, multipart photo creation and safe report-based photo delivery. Jinja2 and original local CSS render the browser UI. See [database design](database-design.md), [contracts](integration-contracts.md) and [README](../README.md).

The local adapter validates image content/type/extension, bounds input and pixel dimensions, re-encodes PNG/JPEG without metadata, generates private object keys, rejects invalid paths and uses nonblocking/no-follow behavior where available. DB/filesystem transactions are not atomic: known failures trigger best-effort compensation and ambiguous commits retain files for reconciliation. The separate admin app is disabled by default, uses Basic authentication, rejects non-loopback peers, and protects browser forms with signed expiring CSRF cookies and exact origin/host checks. Anonymous public writes, institutional identity, secure remote transport and multiworker sessions remain unresolved. No S3 adapter is implemented.

The [proposed diagram](architecture.svg) shows one EC2, a custom VPC with public/private subnets, unpublished PostgreSQL, same-AZ EBS and private versioned S3 with role credentials; admin secure access remains planned. No AWS resources, as-built diagram, lab permission, EBS restore, S3 access or instructor approval are asserted. Topic and team names/IDs remain unconfirmed.

## Research, candidate and security

The sourced ADRs select [EC2 + Compose](adr/001-compute-selection.md), [EBS for DB / S3 for photos](adr/002-storage-selection.md), [a slim Python image as a research starting point](adr/003-python-base-image.md), and [PostgreSQL over DynamoDB for current access patterns](adr/004-database-selection.md). These are design decisions with trade-offs, not instructor approvals. Phase 05 measured a slim reduction of 80.7299%; Phase 06 measured 80.4576% with changed source/dependencies. Neither number measures build time or proves security. Phase 07 tested one updated pinned slim candidate, **not** a new standard/slim comparison.

The Phase 07 candidate used Python 3.12.16 Bookworm, base digest `sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64`, and measured 311,269,126 Docker-reported bytes. Its imports, migration, report and photo smokes passed, but Docker Scout reported **19 high findings** across seven Debian packages; one reports a fixed version and the rest report no fixed version in that scan. The candidate is not production-ready. The current Python environment and candidate runtime had zero known advisories in the actual pip-audit queries, which does not establish overall security. M4 must patch/re-scan and obtain a responsible-team/instructor risk decision for any unresolved critical/high findings. Full inventory, residual risks and owners: [remediation matrix](security-remediation-status.md).

## Actual tests and evidence

Phase 07 baseline: 137 passed, one Linux-only skip, one warning. Final Windows PostgreSQL suite: **137 passed, one skipped, zero warnings**, exit 0 after a reviewed/pinned `httpx2` dev dependency. The FIFO test passed separately in Linux; four candidate Linux filesystem/image tests passed with one read-only pytest-cache warning. Ruff, format, compile, pip check and Alembic current/check passed. The direct Docker Playwright MCP gateway ran public form/photo/search/filter/pagination/invalid/desktop/mobile scenarios; admin was checked separately over loopback. Favicon returned 200. A real local database stop/start and container recreation on its owned volume preserved synthetic data. The [validation checklist](../evidence/member-1/phase-07/validation.md), [browser log/screenshots](../evidence/member-1/phase-07/browser/README.md) and [recovery events](../evidence/member-1/phase-07/recovery.json) record actual results and limitations. These are local results, not cloud T1–T8 evidence.

The candidate was built from a clean allowlisted `git archive` of app revision `0f9bc6318785b3723850fc0115f7a95212e7e54c` and replayed using the [Python script](../benchmarks/phase07/README.md); documented migration and app startup were exercised against disposable PostgreSQL. The earlier PowerShell `-File` replay remains unverified because the host execution policy blocked it; no policy was changed. The Mermaid CLI was unavailable, but the matching proposed SVG was rendered and visually inspected. Four links in preserved Phase 01–04 historical reports refer to the user's deleted `AI_ASSISTANCE.md`; the file was not recreated and current documentation avoids those links.

## Requirements and outstanding acceptance

Every cloud/system item is **pending**, with no AWS evidence yet. The [traceability matrix](requirements-traceability.md) records leads, support, expected evidence and dependencies; acceptance means the named evidence is collected and independently checked, not simply designed.

| ID | Lead | Local input / remaining acceptance |
|---|---|---|
| R1 | M2 | Local app exists; provision approved Linux EC2 and demonstrate reachable endpoint/bootstrap. |
| R2 | M2 | Network proposed only; verify VPC/subnets/routes/SG, one allowed and two blocked paths. |
| R3 | M3 | No actual role evidence; inspect LabRole matrix and allowed/denied tests. |
| R4 | M3 | Local Docker persistence only; verify same-AZ EBS mount, recreation and consistent restore. |
| R5 | M3 | Local photo adapter only; verify private S3, versioning and controlled access. |
| R6 | M4 | Research images only; production Docker/Compose, two quality improvements and deployment evidence pending. |
| R7 | M5 | AWS CLI/scripts not run; demonstrate required operations and reusable script. |
| R8 | M5 | Local outage test only; verify cloud monitoring, failure drill, cost and cleanup. |
| T1 | M6 | Deployed user workflow remains pending. |
| T2 | M6 | Deployed app/DB cooperation remains pending. |
| T3 | M6 | EBS-backed recreation/persistence remains pending. |
| T4 | M6 | S3 versions and controlled access remain pending. |
| T5 | M6 | Snapshot restore remains pending. |
| T6 | M6 | Actual allowed/blocked network and IAM paths remain pending. |
| T7 | M6 | Actual CLI/script evidence remains pending. |
| T8 | M6 | Deployed failure diagnosis and recovery remain pending. |

## Proposal, costs and handoffs

The 1–2-page [proposal PDF](proposal.pdf) and [Markdown source](proposal.md) include proposed scope, diagram, six roles with unconfirmed name/ID placeholders, risks and preliminary cost. Verified EC2+IPv4 **partial** subtotals are $0.777 for 30 compute hours and $18.648 for 720; EBS, snapshots, S3, transfer and tax remain unpriced, so totals are incomplete. EBS/S3 retention continues when compute stops. [Cost assumptions](research-cost-assumptions.md) list official sources and M5's validation responsibility; no free-tier or lab credit is assumed.

| Member | Handoff and dependencies |
|---|---|
| M2 | [Compute/network](handoffs/member-2.md): approved region, VPC, EC2, SG and path tests. |
| M3 | [IAM/EBS/S3](handoffs/member-3.md): role, object adapter contract, same-AZ mount and recovery. |
| M4 | [Docker/deployment](handoffs/member-4.md): production image/Compose, safe admin, advisories and R6 improvements. |
| M5 | [Automation/cost](handoffs/member-5.md): CLI, monitoring, cost and scoped cleanup. |
| M6 | [Independent verification](handoffs/member-6.md): T1–T8, as-built evidence and team report. |

Suggested integration order: review M1 foundation first, then synchronize M2/M3 interfaces and M4 deployment, followed by M5 operations and M6 independent integration. Coordinate shared contracts, architecture, README and traceability before overlapping edits. No PR, merge to main or other member's branch work was performed. App/contract baseline is `0f9bc6318785b3723850fc0115f7a95212e7e54c`; use the final verified Phase 07 branch head communicated at delivery for the reviewed documentation set.

## Attribution and review

The user requested Member 1 work; OpenAI Codex assisted with inspection, implementation, research, tests, evidence, proposal and handoffs. Actual other-member participation is not claimed. The student/team must independently review the work, confirm names and sources, accept responsibility for submitted material and obtain instructor approval. The separate remote deletion of `AI_ASSISTANCE.md` is preserved; this declaration and [contributions](../CONTRIBUTIONS.md) are the inputs for M6's final team disclosure.
