# Member 4 Phase 01 — Docker release preparation

**Date:** 2026-11-30

**Branch:** `member-4/docker-deployment`
**Outcome:** PASS for the local release and verification. No AWS command, EC2 start, deployment, or resource change was performed.

The worktree was created from `origin/main` after confirming that Member 3 PR #2's merge commit `627827c75c4d0bad4d977af0ba7b5f3244339274` is on remote main. Other worktrees were preserved. The student confirmed instructor/team approval for the project scope; this is not independent approval evidence.

## Release implemented

- Added a multi-stage FastAPI image based on digest-pinned `python:3.12.16-slim-trixie`; the image runs as UID/GID `10001`, and its runtime root filesystem is read-only with dropped capabilities, `no-new-privileges`, and a bounded writable `/tmp`. `.dockerignore` excludes credentials, local data, evidence, docs, and development assets from the production image.
- Added fully hash-locked runtime and development dependency files. Fresh `uv pip compile --generate-hashes --no-header` resolutions matched both committed lockfiles. The app and one-shot migration service use one shared image; only the app service builds it, avoiding parallel builds racing to tag the same image.
- Added a real three-service Compose stack: PostgreSQL 18.6, Alembic migration, and FastAPI. PostgreSQL is internal-only; the local overlay publishes only app port 18080 on loopback, while admin stays disabled and port 8001 is absent. App readiness waits for PostgreSQL health and successful migrations. The local overlay uses only project-owned Docker volumes and enables restart-on-failure recovery.
- Added an AWS overlay for the existing private S3 bucket and the M3 EBS mount. The pinned PostgreSQL image was inspected: version 18.6, user UID/GID `999:999`, `PGDATA=/var/lib/postgresql/18/docker`, and data root `/var/lib/postgresql`. The overlay binds `/srv/campus-lf/postgres/postgres` to that data root with `create_host_path: false`, runs PostgreSQL as `999:999`, sets `STORAGE_MODE=s3`, and binds the app to host loopback only. The M3 guard path is `/usr/local/sbin/campus-lf-ebs-guard.py`; source review confirmed that it checks the root-owned UUID record, mount target, filesystem UUID, and XFS type. The host startup helper invokes it before any data-directory preparation or Compose command. It creates and owns only the dedicated empty child directory after a successful guard and fails without recursively changing existing data. The helper and ownership preparation were not run on EC2.
- Added a systemd unit with no Docker restart policy bypass: host boot starts the wrapper, which runs the M3 guard before Compose. Compose config validation and synthetic failure tests passed; this systemd service was not installed or run.

These choices address CSE363 R6 (custom image, cooperating Compose services, network isolation, health, persistence, restarts, and two image/runtime improvements) and T2/T3/T8. They align with R2/R4/R5 but do not constitute AWS evidence. The official CSE363 brief (pp. 4–7) calls for these Docker, testing, startup, deployment, troubleshooting, and teardown deliverables; M4 commands were added to the README. See the [M3 EBS contract](../member-3/PHASE_03_EBS_MOUNT_CONTRACT.md).

## Verification results

| Check | Actual result |
|---|---|
| Runtime image build | PASS. Final local image digest `sha256:a2817c7959b256789469b16c024cad156cb24edb52a54d45789ffecdc80a77d1`, size **348,125,348 bytes**, runtime user `10001:10001`; Python 3.12.16, FastAPI 0.165.0, Starlette 1.10.0, psycopg 3.2.13, boto3 1.43.89. `pip check`: no broken requirements. |
| PostgreSQL image | PASS. Official image `postgres:18.6-bookworm` pinned by digest; verified PostgreSQL 18.6, UID/GID `999:999`, `PGDATA=/var/lib/postgresql/18/docker`. |
| Docker Scout scan | PASS, scan command exit 0: **0 critical, 0 high, 6 medium, 29 low, 1 unspecified**. Full output: [image-scan-full.md](../../evidence/member-4/phase-01/image-scan-full.md). M1's Bookworm candidate recorded 19 high findings; this release uses Trixie. The scanner database is time-dependent and the remaining findings are not cleared by this result. |
| Measured image comparison | M4 image **348,125,348 bytes** vs M1 candidate **311,269,126 bytes**: **+36,856,222 bytes (+11.84%)**. The base OS changed from Bookworm to Trixie and runtime hardening changed, so this is an observed image-size comparison, not a controlled attribution or a claim that size improved. |
| Compose configuration | PASS for local, AWS, and test overlays. Local app binds `127.0.0.1:18080`; AWS app binds `127.0.0.1:8000`; neither configuration publishes PostgreSQL 5432 or admin 8001. AWS EBS bind source and `create_host_path: false`, `999:999` database user, `STORAGE_MODE=s3`, disabled restart policies, and test network namespace were asserted. [Sanitized structure](../../evidence/member-4/phase-01/compose-structure.json). |
| Clean local startup | PASS using unique Compose project `campus-m4-20261130`: database healthy, migration exited 0, app healthy. The host already had a listener on 5432; Compose did not bind it. |
| Synthetic application workflow | PASS: health 200; JSON create 201, search found the record, retrieve 200; multipart photo create 201 and PNG read 200 (91 bytes). [Smoke results](../../evidence/member-4/phase-01/smoke-results.json). |
| Persistence and recovery | PASS locally: report and photo remained available after app-container recreation and PostgreSQL-container recreation. Stopping PostgreSQL made health return 503; bringing it back restored health 200. Service logs showed one expected PostgreSQL termination during the injected stop and no unhandled app failure. [Recovery results](../../evidence/member-4/phase-01/recovery-results.json) and [log summary](../../evidence/member-4/phase-01/runtime-logs-summary.json). |
| Regression and safety tests | PASS: locked test image ran **144 unit/integration tests**; the M4 startup wrapper ran **4 tests** including guard-failure and absent-mount cases; M3 EBS safety tests ran **17 tests and 5 subtests**. Ruff passed for the new Python files. |

Image and Compose details were checked against the [official Python image versions](https://github.com/docker-library/python/blob/master/versions.json), [official PostgreSQL image documentation](https://github.com/docker-library/docs/blob/master/postgres/content.md), [Compose bind-mount options](https://docs.docker.com/reference/compose-file/services/#volumes), and [Compose health-based startup ordering](https://docs.docker.com/compose/how-tos/startup-order/).

The integration test database was created inside the M4-owned PostgreSQL service, protected by the repository's loopback/database-name/cluster-identity checks, and removed with its project volume. The Windows host test environment lacked Alembic, so the full suite ran inside the disposable, hash-locked test image. No existing demo containers, volumes, or data were used.

## Limits and deployment notes

- The AWS overlay was structurally validated only. EC2 remained untouched and stopped; no live mount, S3, container-role credential, IMDSv2, TLS, public endpoint, or AWS database-persistence test was performed. The app uses boto3's standard credential chain with no fake credentials. Container delivery through the existing IMDSv2 hop limit 1 must be tested on EC2 in the next deployment phase.
- The AWS Compose mapping is host-loopback-only. A public HTTPS/ingress design and secure operator/admin transport remain unresolved; admin is disabled. Do not widen ingress or relax peer, host, origin, or CSRF checks to make it work.
- Local record/photo persistence used Compose named volumes. It does not prove EBS persistence. No snapshot, restore, production reset, or ownership change on the existing EBS mount occurred.
- For the local release, copy `.env.example` to `.env`, set a long random URL-safe `POSTGRES_PASSWORD`, then run `docker compose -p <unique-name> -f compose.yaml -f compose.local.yaml up --detach --build --wait`. Remove only that test project with `docker compose ... down --volumes`.
- For a later EC2 run, deploy the repository to `/opt/campus-lf`, configure a protected `.env` with the existing bucket/region and approved origin, install `infra/member-4/campus-lf-compose.service`, then enable it with systemd. Its startup wrapper runs the M3 guard first; the AWS overlay never publishes database/admin ports and disables automatic container restarts. These deployment commands were not run in Phase 01.

## Evidence and records

Sanitized machine-readable results are under [evidence/member-4/phase-01](../../evidence/member-4/phase-01/). The current Compose networking/origin contract was updated in [docs/integration-contracts.md](../integration-contracts.md). AI assistance and contribution records were updated in [AI_ASSISTANCE.md](../../AI_ASSISTANCE.md) and [CONTRIBUTIONS.md](../../CONTRIBUTIONS.md). The final image remains local for the next authorized deployment phase. Test-only containers, volumes, networks, and image tags were removed. The generated, ignored local `.env` remains because the execution runtime blocked its deletion; it contains only the synthetic local test configuration and was not staged or committed.
