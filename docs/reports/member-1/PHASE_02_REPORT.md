# Member 1 — Phase 02: PostgreSQL and database implementation

- **Date:** 2026-11-29 (Africa/Cairo)
- **Repository:** https://github.com/Youssef-Nader2/campus-lost-and-found
- **Branch:** `member-1/architecture-research`
- **Status: Partial** — local database implementation, migration and PostgreSQL verification completed; automatic review blocked removal of two stopped temporary test-cluster directories. Human review and instructor approval remain pending.
- **Scope:** SQLAlchemy/psycopg database layer, reports schema, Alembic migration, repository, local tests, documentation and handoffs. No web routes, production Compose, S3, EBS or AWS provisioning.
- **Initial Git state:** clean branch at `1d0d5bb04101991217638860a9487fa43e034318`, tracking origin. `git fetch origin` and `git ls-remote --heads origin member-1/architecture-research` exited 0; remote SHA matched local. Phase 01 report was already committed and pushed; no duplicate commit was made.

## Phase 01 follow-up

The student confirmed that `CSE363_Campus_Lost_and_Found_Project_Blueprint_EN.pdf` was renamed to `CSE363_Campus_Lost_and_Found.pdf`. This resolves the filename discrepancy by user confirmation, not byte comparison. Relevant blueprint pp. 2–4 cover report fields and interfaces; pp. 5, 7–8 cover member handoffs. The assignment `CSE363_Cloud_Computing_Project_Updated.pdf` remains authoritative. Phase 01 historical evidence was not rewritten. The inspected SVG remains; Mermaid rendering was unavailable in Phase 01 and was not attempted or claimed in this database phase.

Do not send real administrative credentials over unencrypted public HTTP. Later phases must provide secure administrative access, such as HTTPS or an SSH tunnel with restricted routes, and prevent unsafe public admin access. No web authentication is implemented. Instructor approval is still pending.

## Executive summary

Implemented PostgreSQL report metadata using SQLAlchemy 2 and psycopg 3, a reviewed initial Alembic revision, explicit transaction ownership, validated repository operations, bounded listing and isolated tests. Local migration upgrade, inspection, downgrade and re-upgrade succeeded on PostgreSQL 18.6. The final full suite passed 48 tests; 11 unit and 37 PostgreSQL integration tests were measured separately before the final connection-isolation hardening, and the complete suite was rerun afterward. Persistence across sessions is local evidence only. AWS deployment, Docker, S3, EBS, container recreation, EC2 persistence and cloud/system T1–T8 remain untested.

## Created and modified files

| File | Purpose |
|---|---|
| [app/__init__.py](../../../app/__init__.py), [app/models/__init__.py](../../../app/models/__init__.py), [app/repositories/__init__.py](../../../app/repositories/__init__.py) | Package initialization and model exports. |
| [app/config.py](../../../app/config.py), [app/database.py](../../../app/database.py) | Safe URL configuration, explicit engine/session lifecycle, commit/rollback/close. |
| [app/models/report.py](../../../app/models/report.py), [app/repositories/reports.py](../../../app/repositories/reports.py) | Report metadata model, validation, query and status operations. |
| [alembic.ini](../../../alembic.ini), [migrations/env.py](../../../migrations/env.py), [migrations/script.py.mako](../../../migrations/script.py.mako), [initial revision](../../../migrations/versions/20261129_01_reports.py) | Alembic configuration, runtime, revision template and reversible schema migration. |
| [requirements.txt](../../../requirements.txt), [requirements-dev.txt](../../../requirements-dev.txt), [pyproject.toml](../../../pyproject.toml), [.env.example](../../../.env.example) | Direct dependency pins, test tooling, Pytest configuration and nonsecret configuration placeholders. |
| [tests/__init__.py](../../../tests/__init__.py), [tests/conftest.py](../../../tests/conftest.py), [unit tests](../../../tests/unit/test_config.py), [integration tests](../../../tests/integration/test_reports.py) | Test package, explicit destructive-test isolation guard, configuration and real PostgreSQL cases. |
| [README.md](../../../README.md), [AGENTS.md](../../../AGENTS.md) | Current status, local setup and phase boundaries. |
| [database-design.md](../../database-design.md), [integration-contracts.md](../../integration-contracts.md), [requirements-traceability.md](../../requirements-traceability.md), [security-design.md](../../security-design.md) | Implemented schema, bounded pagination contract change, accurate partial coverage and secure administrative access decision. |
| [member-1-phase-02.md](../../handoffs/member-1-phase-02.md) | Phase 03 and M3/M4/M6 integration handoffs. |
| [CONTRIBUTIONS.md](../../../CONTRIBUTIONS.md), [AI_ASSISTANCE.md](../../../AI_ASSISTANCE.md) | Actual request and assistance disclosures; human work not fabricated. |
| [validation.md](../../../evidence/member-1/phase-02/validation.md) | Sanitized local environment, migration, tests, failures and cleanup evidence. |
| [PHASE_02_REPORT.md](PHASE_02_REPORT.md) | This standalone review artifact. |

## Implemented schema

Alembic revision **`20261129_01`** creates `reports` (downgrade drops it). PostgreSQL schema inspection confirmed the columns and constraints below; ORM and revision use timezone-aware timestamp. No binary photo is stored in the DB.

| Column | PostgreSQL type | Null | Default / constraint |
|---|---|---|---|
| `id` | UUID | no | Primary key; ORM generates UUIDv4, no server default. |
| `title` | varchar(120) | no | Nonblank CHECK. |
| `description` | text | no | Nonblank CHECK and ≤ 5000 characters. |
| `kind` | varchar(5) | no | CHECK `lost` / `found`. |
| `category` | varchar(80) | no | Nonblank CHECK. |
| `location` | varchar(160) | no | Nonblank CHECK. |
| `event_date` | date | no | Any valid date; no extra time boundary. |
| `status` | varchar(8) | no | Server default `open`; CHECK `open` / `resolved`. |
| `photo_key` | text | yes | Unique when non-null; nonblank; rejects HTTP(S) URLs including leading whitespace. |
| `created_at` | timestamp with time zone | no | Server default `now()`. |

Seven CHECKs enforce controlled values, nonblank content, description length and key shape. The primary key and unique photo key create indexes; `ix_reports_filters(kind, category, status)` supports appropriate filter prefixes; `ix_reports_created_id(created_at, id)` supports ordering. B-tree does not accelerate arbitrary substring search. Repository strings are trimmed; DB checks nonblank but does not enforce trimming. A repository-only photo-key maximum of 1024 characters is a documented defensive addition. Listing adds `limit` 1–100 (default 50) and nonnegative `offset`; this proposed contract change requires M1/M4/M6 confirmation. No full-text index or unsupported date rule was added. PostgreSQL remains the chosen DB; DynamoDB is only a research alternative.

## Architecture, lifecycle and operations

`DATABASE_URL` is read explicitly, validated as `postgresql+psycopg` with a host and database, and omitted from validation error text. Imports do not connect. Construct an engine and session factory explicitly; dispose the engine during shutdown. `transaction(factory)` commits on success, rolls back on exceptions and closes; repository calls flush where necessary but never commit, roll back or close the caller's Session. The caller owns any session created without this context manager. Errors are not swallowed. Example with synthetic input:

```python
from datetime import date
from app.database import create_database_engine, create_session_factory, transaction
from app.repositories.reports import create_report, get_report

engine = create_database_engine()  # DATABASE_URL supplied privately in environment
factory = create_session_factory(engine)
with transaction(factory) as session:
    report = create_report(session, title="Notebook", description="Synthetic example",
                           kind="lost", category="Stationery", location="Library",
                           event_date=date(2026, 11, 1))
    report_id = report.id
with transaction(factory) as session:
    saved = get_report(session, report_id)
engine.dispose()
```

Repository creation validates and stores optional object key, retrieval returns `None` for absent UUID, listing combines kind/category/status and case-insensitive literal keyword search across title/description using SQLAlchemy parameters with wildcard escaping, and updates permit `open` ↔ `resolved` and idempotent changes. Results order by `created_at DESC, id DESC`; page and count are separate statements and can differ under concurrent writes. Protected HTTP status updates, error mapping, and photo handling remain future work.

The placeholder [.env.example](../../../.env.example) lists `DATABASE_URL`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `S3_BUCKET`, `AWS_REGION`, `STORAGE_MODE`, `DB_DATA_DIR`, `ADMIN_PASSWORD`; it is not automatically loaded. `DB_DATA_DIR` is a future host mount setting, not a Python database path. No secrets are committed.

## Environment and validation

Windows, Python **3.12.10**, SQLAlchemy **2.0.44**, psycopg **3.2.13**, Alembic **1.17.2**, pytest **8.4.2**, Ruff **0.14.8**, PostgreSQL **18.6**. Direct dependencies are pinned; transitive dependencies are not locked. Docker client 29.9.3 was installed but the engine pipe was unavailable. Two fresh dedicated temporary PostgreSQL clusters were created in succession using installed PostgreSQL binaries, loopback binding, random port, SCRAM and generated credentials; a named disposable database was used, and the existing system PostgreSQL service was untouched. Tests require explicit destructive-test opt-in, a literal loopback host, explicit port, exact test DB name and no URL query; they also pin libpq hostaddr. Those guards do not establish actual ownership of a pre-existing database. README gives safe local steps; Alembic itself is not guarded and downgrade destroys data.

| Command or check | Expected | Actual / exit | Evidence |
|---|---|---|---|
| `git fetch origin`; `git ls-remote --heads origin member-1/architecture-research` | Phase 01 report present remotely | Exit 0, remote and local `1d0d5bb04101991217638860a9487fa43e034318` | [validation](../../../evidence/member-1/phase-02/validation.md) |
| `python -m alembic upgrade head`; `current`; `check` | Apply revision, show head, no metadata changes | All exit 0; `20261129_01 (head)` and `No new upgrade operations detected.` Autogenerate does not check every CHECK constraint. | [validation](../../../evidence/member-1/phase-02/validation.md) |
| `python -m alembic downgrade base`; `upgrade head` | Remove and recreate schema in dedicated DB | Both exit 0; revision downgrade and re-upgrade logged | [validation](../../../evidence/member-1/phase-02/validation.md) |
| SQLAlchemy schema inspection | Correct columns, defaults, indexes and checks | Exit 0; server 18.6, 10 columns, seven CHECKs, unique photo key, PK and two explicit indexes | [validation](../../../evidence/member-1/phase-02/validation.md) |
| `python -m pytest -q tests/unit` | Config and safety logic passes | Exit 0, 11 passed (before final fixture connection hardening) | [validation](../../../evidence/member-1/phase-02/validation.md) |
| `python -m pytest -q tests/integration` | Real local PostgreSQL cases pass | Exit 0, 37 passed (before final fixture connection hardening), including rollback, session reopening and migration round trip | [validation](../../../evidence/member-1/phase-02/validation.md) |
| `python -m pytest -q` | Full suite passes after hardening | Exit 0, 48 passed in 0.41s; also 48 passed with conflicting `PGHOSTADDR` | [validation](../../../evidence/member-1/phase-02/validation.md) |
| `python -m compileall -q app migrations tests`; `python -m pip check` | Compile, dependency compatibility | Both exit 0; `No broken requirements found.` | [validation](../../../evidence/member-1/phase-02/validation.md) |
| `python -m ruff check app migrations tests`; `python -m ruff format --check app migrations tests` | Lint and format clean | Both exit 0; `All checks passed!`; `13 files already formatted` | [validation](../../../evidence/member-1/phase-02/validation.md) |
| `git check-ignore .env private.key .venv/check local.db`; `.env.example` | Ignore secrets/artifacts, allow template | First exit 0 with four paths; second exit 1 as expected | [validation](../../../evidence/member-1/phase-02/validation.md) |
| Local key-pattern/link scan; `git diff --cached --check` | No common key patterns, broken links or whitespace defects | Final scan: 39 Git-visible paths, zero pattern hits and zero broken local links including this report; staged diff exit 0. Scan is limited, not a secret audit. | [validation](../../../evidence/member-1/phase-02/validation.md) |
| AWS/system T1–T8, S3/EBS and production Docker | Actual deployed integration | Not run; pending other phases and instructor approval | [traceability](../../requirements-traceability.md) |

## Defects, fixes and limits

An initial `initdb` command passed a PowerShell argument incorrectly; separating the password-file argument fixed it. A generated backslash literal stopped initial pytest collection; it was corrected and rerun. A NOT NULL test initially sent Python `None`, which SQLAlchemy omitted in favor of the server default; explicit SQL `NULL` correctly exercised the DB constraint. An unused import and formatting differences were fixed; ad-hoc schema inspection required the repository on `PYTHONPATH`. A review tightened the photo key URL check and ensured invalid non-string filters produce a validation error. The test connection was then pinned to validated loopback to prevent libpq environment redirection, and migration/tests were rerun on a fresh cluster. Detailed actual outcomes are in [validation](../../../evidence/member-1/phase-02/validation.md).

Both temporary clusters were stopped and their generated password files removed; the pre-existing PostgreSQL service remained running. Automatic approval review rejected recursive deletion of the first temporary cluster directory with `blocked by policy`. The two stopped, synthetic-data directories remain for manual removal:

- `C:/Users/youyo/AppData/Local/Temp/campus-phase02-171037e4ee664ce3b72e1101024196d9`
- `C:/Users/youyo/AppData/Local/Temp/campus-phase02-c255eecff7a94b6dbcdca3d78c0aff83`

## Requirements, security and handoffs

Local DB work is partial groundwork for R4/R6 and future T1/T2/T3; it does not satisfy EBS, Docker or system test requirements. All T1–T8 cloud/system results remain pending in the [matrix](../../requirements-traceability.md). No EBS/S3 or IAM claims are made. No AWS credentials or real data were used. Secret scanning covers a narrow set of common patterns only. The future web layer must enforce authorization, CSRF/session protections and secure administrative transport; no real admin credentials should traverse public HTTP.

Phase 03 should integrate session dependency, commit/rollback ownership, readiness query, route validation/error mapping, authentication and agreed pagination. M3 must agree photo-key/adapter cleanup and future EBS mount; M4 must integrate pinned dependencies, `alembic upgrade head`, internal DB hostname and image data path, checking the mount before startup. M6 should independently review isolation and verify system evidence. See [handoff](../../handoffs/member-1-phase-02.md). Instructor approval, research measurements, deployment, production Docker, S3/EBS integration and as-built validation remain pending.

## Commit, push and next-phase recommendation

Implementation commit: `99c46a853ab44acdb6d2aad6f3e18de644861bb7` (`Implement PostgreSQL report database foundation`). Push to `origin/member-1/architecture-research` exited 0 and advanced the branch from `1d0d5bb` to `99c46a8`. This report is a separate subsequent commit; its future hash and push cannot truthfully appear in its own contents. Verify remote head after report commit/push. No merge to main or other branch push was performed.

The local database foundation is ready for team review before Phase 03, subject to resolving the temporary-directory cleanup and confirming the interface and secure administration decisions. This report is not instructor approval or authorization to begin another phase.
