# Member 1 Phase 05: research, ADRs and image benchmark

**Date:** 2026-11-29. **Branch:** `member-1/architecture-research`. **Status:** Completed with documented limitations. **Scope:** local research, benchmark and handoff; no AWS provisioning, production Dockerfile, production Compose or Phase 06. The supplied brief authorizes progression from Phase 04; it does not grant instructor approval. Student/team review remains necessary.

## Baseline and delivery

Before work, the local and remote branch were at `2d4ae7f5c0de62ce15d6f5250c0a4d8d29626aa7`, which contains the committed Phase 04 report, `docs/reports/member-1/PHASE_04_REPORT.md`. After fetching and checking remote HEAD, Phase 04 implementation `46b076275bbd36f79d621414dfcf0c05bd6a2873` was verified as an ancestor. Existing untracked `MCP_VERIFICATION_REPORT.md` and `evidence/mcp-test/` were preserved and excluded.

Implementation commits: `e1cf802ba8fd0946632845faf3fb59e56958dcc4` (benchmark and evidence), `6820be2e8e5083c50c69300a5809ad805a55f135` (research and handoff). Push to the assigned branch succeeded; `git ls-remote --heads origin member-1/architecture-research` returned `6820be2e8e5083c50c69300a5809ad805a55f135` before this report commit. This report cannot contain its own future commit hash or final remote SHA; those are verified after committing and reported separately.

## Decisions and verified sources

All decisions are selected for local/proposed design, not instructor-approved. Sources were opened on 2026-11-29. See each ADR for additional official citations, handoffs and detail.

| Question and ADR | Alternatives; selection | Criteria, source verification and trade-off |
|---|---|---|
| [Compute](../../adr/001-compute-selection.md) | One EC2 + Compose vs ECS on Fargate; choose EC2 + Compose. | Course fit, control, scaling, recovery, operations and price. [AWS Fargate architecture](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/AWS_Fargate.html) and [ECS EBS](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/ebs-volumes.html) checked. Single EC2 has a single point of failure; account permissions are unknown. |
| [Data placement](../../adr/002-storage-selection.md) | EBS block filesystem vs S3 object storage; select EBS for PostgreSQL and private S3 for photos. | Persistence, access, recovery, IAM and cost. [AWS EBS volumes](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-volumes.html), [S3 Versioning](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html), and [presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html) checked. A volume is not a backup; versioning incurs storage and requires a recovery plan. Nothing deployed. |
| [Python base](../../adr/003-python-base-image.md) | Matching official standard vs slim; recommend slim for M4 evaluation. | Measured size, functional behavior, maintenance and reproducibility; [Docker Official Python image](https://hub.docker.com/_/python) checked. Slim may need extra OS libraries; no vulnerability scan or fair timing measurement. |
| [Database](../../adr/004-database-selection.md) | Self-hosted PostgreSQL vs DynamoDB; retain PostgreSQL. | Existing UUID, literal substring, filtering, pagination and updates; operations, scaling and course fit. [AWS DynamoDB Query](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Query.KeyConditionExpressions.html), [filter behavior](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Query.FilterExpression.html), [transactions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transactions.html), and [PostgreSQL pattern matching](https://www.postgresql.org/docs/18/functions-matching.html) checked. DynamoDB is feasible with access-pattern redesign and a different justified EBS/cooperating-services design; no migration or cloud comparison was done. |

## Measured benchmark

On Windows with Intel i7-12650H, 16 logical processors and 16,388,852 KiB visible host RAM, Docker Desktop 4.99.0, Docker/engine 29.9.3, Buildx 0.38.1 and `desktop-linux` built both images for Linux amd64. Engine capacity was 16 vCPU and 8,130,523,136 bytes RAM. Both used Python 3.12.10 Bookworm, app revision `2d4ae7f5c0de62ce15d6f5250c0a4d8d29626aa7`, identical allowlisted source, Dockerfile, pinned direct requirements and pip flags. Transitive dependencies were not locked, although the two measured freezes matched. Base references:

- `python:3.12.10-bookworm`, `sha256:91487c05f87617b9d1165274c07a9b0040dfef21a855b5b418a0ebc6aa26c5de`.
- `python:3.12.10-slim-bookworm`, `sha256:fd95fa221297a88e1cf49c55ec1828edd7c5a428187e67b5d1805692d11588db`.

Both BuildKit logs show completed image exports and both image IDs were inspected. Their piped shell sessions' numeric exit statuses were not retained; they are not claimed. The Dockerfile emitted `InvalidDefaultArgInFrom` for the empty default, although both builds supplied `BASE_IMAGE`. Standard image: **1,590,349,451 bytes (1,516.675 MiB)**; slim: **306,461,774 bytes (292.265 MiB)**. Difference: **1,283,887,677 bytes (1,224.411 MiB), 80.7299%** of standard, computed `(standard - slim) / standard * 100`. Docker-reported image size is not transfer size, shared-layer disk use, or memory. Builds were concurrent; comparative timing was not measured. The benchmark is not a production Dockerfile, a security scan, or complete R6 evidence. Full [raw results and conditions](../../../evidence/member-1/phase-05/validation.md), [build excerpts](../../../evidence/member-1/phase-05/build-extracts.md), [CSV](../../../evidence/member-1/phase-05/benchmark-results.csv) and [replay](../../../benchmarks/phase05/README.md).

Both variants passed Python/runtime imports, `pip check`, Alembic upgrade, health 200 and synthetic report create 201/read 200 against an isolated PostgreSQL 18.6 container. Dependencies matched. No photo smoke or admin exposure was attempted. The existing regression suite initially hit a transient PostgreSQL readiness/empty cluster-ID race: the unchanged guard rejected unsafe tests, yielding 44 passed, 90 errors and one warning. Once final-server readiness and actual cluster ID were verified, the complete suite passed **134, zero skipped, one existing Starlette/AnyIO deprecation warning** in 3.47 seconds, exit 0. Alembic check, Ruff lint/format, compile and host pip check passed. No tests were added, and no guard was relaxed.

## Cost, cleanup, security and handoff

[Cost assumptions](../../research-cost-assumptions.md) describe `us-east-1`, `t3.small` assumption, 8 GiB root and 10 GiB gp3 data, snapshot, S3 requests/storage and transfer, for 30 versus 720 instance hours. The verified illustrative public IPv4 rate is $0.005 per in-use hour, yielding $0.15 and $3.60 for those assumed hours; other rates and the total remain unknown. This is not an invoice, no free-tier entitlement is assumed, and permitted instance types, actual rates and lab credit require instructor/M5 verification.

The phase-owned app containers, disposable DB and network were removed after ownership checks; DB had no Docker mounts and used tmpfs. Generated secret files were removed. The two phase-owned images `campus-phase05-61e1e057fe99:standard` and `:slim` and the ignored archive/context remain for inspection. Prior policy-blocked native-cluster and browser-upload directories remain for manual cleanup, as does the unrelated stopped container, which was not touched. No global prune, real credentials, or cloud resources were used. The local filesystem photo adapter is not S3; EBS persistence, restore, Linux symlink behavior and secure cloud admin transport are not verified. Limited credential-pattern and local Markdown-link checks passed; they are not comprehensive security audits. [Handoff](../../handoffs/member-1-phase-05.md) assigns independent image, storage, cost and evidence verification to M4/M3/M5/M6 respectively.

## Requirements impact

R1–R3 and R7–R8 remain pending cloud implementation and evidence. R4–R5 have proposed storage decisions only; EBS persistence, S3/IAM and restore remain pending. R6 has one local measured comparison as partial research input, while the production image/Compose and both required production quality improvements remain for M4. T1–T8 all remain pending cloud/system testing. Local smoke and tmpfs are not cloud or persistence evidence. The [traceability matrix](../../requirements-traceability.md) records these boundaries.

## Changed and created files

- `benchmarks/phase05/Dockerfile`, `.dockerignore`, `reproduce.ps1`, `README.md`: isolated benchmark template, context allowlist and replay instructions.
- `evidence/member-1/phase-05/benchmark-results.csv`, `build-extracts.md`, `validation.md`, `freeze-standard.txt`, `freeze-slim.txt`, `smoke-results.json`: measured raw data, actual excerpts, test environment/results and resolved dependencies.
- `docs/adr/001-compute-selection.md`, `002-storage-selection.md`, `003-python-base-image.md`, `004-database-selection.md`: four sourced decisions.
- `docs/research-cost-assumptions.md`, `docs/research-summary.md`, `docs/handoffs/member-1-phase-05.md`: preliminary costs, synthesis and team handoff.
- `AGENTS.md`, `README.md`, `docs/architecture.md`, `docs/requirements-traceability.md`: current phase guidance, entry points, actual original CSS, and accurate pending statuses.
- `CONTRIBUTIONS.md`, `AI_ASSISTANCE.md`: actual attribution and review requirements.
- `docs/reports/member-1/PHASE_05_REPORT.md`: this standalone review report.

**Recommendation:** ready for student/team review and a separately authorized Phase 06, with the warning, image build exit-code capture limitation and all cloud, security and integration work carried forward. Do not begin Phase 06 without explicit authorization.
