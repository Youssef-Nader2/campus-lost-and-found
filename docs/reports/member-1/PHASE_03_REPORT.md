# Member 1 — Phase 03: FastAPI backend and business logic

- **Date:** 2026-11-29 (Africa/Cairo)
- **Repository:** https://github.com/Youssef-Nader2/campus-lost-and-found
- **Branch:** `member-1/architecture-research`
- **Status: Partial** — the local backend and requested validation are complete; the stopped disposable PostgreSQL directory remains for manual cleanup under the prior deletion restriction. Instructor approval and cloud/network verification remain pending.
- **Scope:** FastAPI JSON routes, database lifecycle, local-only admin app, tests, evidence and handoffs. Phase 04 UI, photo adapter/compensation, real S3/IAM/EBS, production Docker and AWS provisioning are outside this phase.
- **Starting Git state:** clean at `6e329210f45d9ceb2cf2430b7b3a06b87d17326c`, tracking origin. `git fetch origin` succeeded, Phase 02 implementation `99c46a853ab44acdb6d2aad6f3e18de644861bb7` was an ancestor, and `git ls-remote --heads origin member-1/architecture-research` matched the separate Phase 02 report commit.

## Phase 02 follow-up and source review

Phase 02's unmodified baseline ran against a new isolated PostgreSQL cluster: **48 passed**, exit 0. Its two stopped test-cluster directories remain unresolved; no attempt was made to reuse them or bypass the earlier recursive-deletion restriction. The student-confirmed renamed blueprint `CSE363_Campus_Lost_and_Found.pdf` pp. 2 and 4 describes the workflows and interface; the authoritative `CSE363_Cloud_Computing_Project_Updated.pdf` pp. 2–3 describes the MVP and network isolation. PostgreSQL and Alembic revision `20261129_01` remain in place; DynamoDB remains only a research alternative. Instructor approval is pending.

Administrative credentials must not traverse unencrypted public HTTP. The status route is absent from the public app and exists only on a separately enabled, loopback-restricted local admin app. SSH/TLS, container binding and cloud network controls have not been deployed or verified.

## Executive summary

Implemented synchronous FastAPI handlers for readiness, report creation, list/search/filter, detail and isolated administrative status updates. A lifespan creates an engine and session factory without connecting on module import; each request owns a transaction that commits before a successful response. Inputs and errors are sanitized, results omit storage keys, and photo upload is deferred. The final suite passed **92 tests**: 48 existing DB regression cases, 13 new API/security unit cases, and 31 TestClient API cases against real PostgreSQL, including controlled failures. Local public and admin HTTP smoke checks succeeded, and a real local PostgreSQL shutdown produced a safe readiness 503. No system/cloud T1–T8 result is claimed.

## Files created or modified

| File | Purpose |
|---|---|
| [app/main.py](../../../app/main.py) | Public/admin app factories, lifespan, route selection and sanitized errors. |
| [app/admin_server.py](../../../app/admin_server.py), [app/security.py](../../../app/security.py) | Explicit loopback-only admin launcher, fail-closed configuration and Basic authentication. |
| [app/routes/__init__.py](../../../app/routes/__init__.py), [health.py](../../../app/routes/health.py), [reports.py](../../../app/routes/reports.py), [admin.py](../../../app/routes/admin.py) | Public readiness/report handlers and separate admin status handler. |
| [app/schemas/__init__.py](../../../app/schemas/__init__.py), [reports.py](../../../app/schemas/reports.py) | Explicit request/response schemas, bounds, date and write-field validation. |
| [app/database.py](../../../app/database.py) | Existing engine/session layer retained; finite pool/connect/statement timeouts added. |
| [requirements.txt](../../../requirements.txt), [requirements-dev.txt](../../../requirements-dev.txt), [.env.example](../../../.env.example) | Pinned direct API/test dependencies and `ADMIN_ENABLED` placeholder configuration. |
| [tests/conftest.py](../../../tests/conftest.py) | Existing destructive-test guards strengthened with an expected PostgreSQL cluster identifier. |
| [tests/unit/test_api_security.py](../../../tests/unit/test_api_security.py), [tests/integration/test_api.py](../../../tests/integration/test_api.py) | API configuration/security, real PostgreSQL workflows, validation and failure/rollback cases. |
| [README.md](../../../README.md), [AGENTS.md](../../../AGENTS.md) | Local setup, app/admin commands, testing, phase boundaries and safety guidance. |
| [docs/integration-contracts.md](../../integration-contracts.md), [docs/security-design.md](../../security-design.md), [docs/data-flow.md](../../data-flow.md), [docs/requirements-traceability.md](../../requirements-traceability.md) | Actual API/security behavior, future photo flows and accurate pending system requirements. |
| [docs/handoffs/member-1-phase-03.md](../../handoffs/member-1-phase-03.md) | Handoffs for Phase 04 and Members 3, 4 and 6. |
| [CONTRIBUTIONS.md](../../../CONTRIBUTIONS.md), [AI_ASSISTANCE.md](../../../AI_ASSISTANCE.md) | Actual user request and AI assistance; no unverified human contributions. |
| [evidence/member-1/phase-03/validation.md](../../../evidence/member-1/phase-03/validation.md) | Sanitized environment, baseline, test, smoke, outage and cleanup evidence. |
| [PHASE_03_REPORT.md](PHASE_03_REPORT.md) | This standalone review report. |

## Implemented API

The public app and separate admin app are distinct. All responses use JSON; UUIDs, dates and timestamps serialize as strings. Errors use `{"error":{"code":"...","message":"..."}}` without echoing request data or internal exceptions. Readiness does not check AWS, S3 or EBS.

| Mode / method and route | Request | Success and response | Access and other outcomes |
|---|---|---|---|
| Public `GET /health` | none | 200 `{"status":"ready"}` after `SELECT 1` | 503 `{"error":{"code":"unavailable","message":"Database unavailable"}}` on DB outage. |
| Public `GET /reports` | optional `q`, `kind`, `category`, `status`, `limit`, `offset` | 200 `{"items":[report],"total":N,"limit":50,"offset":0}` | 422 invalid; 503 DB unavailable. |
| Public `GET /reports/{id}` | UUID | 200 report | 404 valid absent UUID; 422 malformed UUID; 503 DB unavailable. |
| Public `POST /reports` | JSON six fields below | 201 report plus relative `Location` | 422 invalid/extra input; 503 DB unavailable. No photo this phase. |
| Local admin `PATCH /reports/{id}/status` | UUID and `{"status":"open"}` or `{"status":"resolved"}` | 200 updated report | HTTP Basic required; 401 missing/bad credential, 403 remote peer/Origin, 404 missing, 422 malformed, 503 DB unavailable. Not registered publicly. |

Example synthetic create request: `{"title":"Notebook","description":"Synthetic item","kind":"lost","category":"stationery","location":"Library","event_date":"2026-11-01"}`. The response includes `id`, these fields, `status:"open"`, a timezone-aware `created_at` and `photo_url:null`. It never returns `photo_key`, even for existing records. Input strings are trimmed and constrained to title 120, description 5000, category 80 and location 160 characters; blank and NUL-containing strings are rejected. `kind` is `lost`/`found`, event date is an ISO date with no invented date-range restriction, and extra fields including id/status/photo_key are forbidden. Status changes allow open/resolved transitions and idempotent repeats. Unexpected errors return safe 500; no 409 is claimed absent a relevant public conflict.

List keyword `q` is a 1–200 character case-insensitive literal substring of title/description; `%`, `_` and escape characters are escaped and expressions parameterized. Limit defaults to 50 and ranges 1–100; offset defaults to 0 and ranges to 9223372036854775807. The upper bound avoids invalid PostgreSQL numeric parameters. Results order by `created_at DESC, id DESC`; count and page are separate statements and can differ with concurrent writes. Pagination remains a proposed team contract. **Contract deviation:** Phase 01 proposed multipart with an optional photo; Phase 03 uses JSON and forbids photo fields until Phase 04 adds the storage flow. `/docs` and `/openapi.json` are available locally, with admin endpoints absent from public OpenAPI.

## Application lifecycle and failure behavior

`app.main:app` constructs the public ASGI app without connecting at import. On lifespan startup it validates `DATABASE_URL`, creates a SQLAlchemy engine and session factory, and disposes the engine on shutdown. No migrations run automatically; operators run Alembic deliberately. Each synchronous request enters the existing `transaction(factory)` context: repository operations flush, response objects are built while the session is open, the context commits before the handler returns, and exceptions roll back and close. A simulated commit-time DB error returned 503 and the synthetic row was absent on subsequent DB read.

Pool acquisition and connection attempts have 3-second limits; PostgreSQL statement timeout is 3 seconds. These are not a universal hard deadline for every network or OS failure. Missing/invalid startup configuration fails explicitly rather than reporting readiness. Operational/interface/pool timeout failures produce safe 503; other unexpected DB and application failures produce safe 500, with only exception class logged. Public health uses a real DB query, not an assumed ready flag.

## Administrative security and remaining transport work

The public app never registers the status mutation, regardless of supplied credentials, `X-Forwarded-Proto`, `X-Forwarded-For`, or `Host`. The separate app starts only when `ADMIN_ENABLED=true` and a non-placeholder `ADMIN_PASSWORD` of at least 16 characters is present; common placeholder words and surrounding whitespace are rejected. HTTP Basic uses username `admin` and the runtime secret, with constant-time comparisons. The app rejects non-loopback peers and does not use forwarding headers for trust. Its supported launcher `python -m app.admin_server` binds `127.0.0.1:8001` and disables Uvicorn proxy header handling. Authenticated PATCH requests with a browser `Origin` are denied; no permissive CORS is configured.

These safeguards do not establish a production network boundary or replace CSRF protection and institutional identity. Member 4 must implement and independently verify an SSH tunnel or HTTPS design, actual network/host/container bindings, docs exposure and trusted proxy behavior. In particular, a Docker host-loopback port mapping may not present a loopback client address inside a container; do not weaken the guard without a verified secure design. The admin app must never be publicly bound or placed behind an untrusted proxy. Browser state changes need explicit CSRF design in Phase 04. No EC2 SSH or TLS deployment was tested; public HTTP is for synthetic data only.

## Environment and test isolation

Windows, Python 3.12.10, FastAPI 0.115.12, Pydantic 2.11.7, Uvicorn 0.34.3, HTTPX 0.28.1, SQLAlchemy 2.0.44, psycopg 3.2.13, Alembic 1.17.2, PostgreSQL 18.6, pytest 8.4.2 and Ruff 0.14.8. Direct dependencies are pinned; transitive dependencies are not locked. A newly created temporary cluster used a generated disposable password, SCRAM, random loopback port and dedicated `campus_phase02_test` database. Alembic upgrade reached `20261129_01`. The pre-existing Windows PostgreSQL service was untouched.

Destructive tests require opt-in, literal loopback address and explicit port, exact test DB name, no URL query, pinned hostaddr, and matching `TEST_DATABASE_CLUSTER_ID` obtained from `pg_controldata` for the freshly initialized cluster and checked via `pg_control_system()` before migration or cleanup. This is an additional guard, not proof an arbitrary existing DB is disposable. A deliberately mismatched identifier refused the test before mutation; one synthetic record remained intact. No SQLite, real credentials or AWS resources were used.

## Validation record — 2026-11-29

| Command/check | Expected | Actual / exit | Evidence |
|---|---|---|---|
| `git fetch origin`; `git merge-base --is-ancestor 99c46a8 HEAD`; `git ls-remote --heads origin member-1/architecture-research` | Phase 02 implementation and report on remote | Exit 0; ancestor confirmed and remote matched `6e329210f45d9ceb2cf2430b7b3a06b87d17326c` | [validation](../../../evidence/member-1/phase-03/validation.md) |
| `python -m alembic upgrade head`; baseline `python -m pytest -q` | Apply existing migration; establish old baseline | Both exit 0; revision `20261129_01`; 48 passed | [validation](../../../evidence/member-1/phase-03/validation.md) |
| `python -m pytest -q` | All final tests pass | Exit 0; **92 passed, 1 warning in 1.43s** | [validation](../../../evidence/member-1/phase-03/validation.md) |
| `python -m pytest -q tests/unit/test_config.py tests/integration/test_reports.py` | Old DB regressions remain intact | Exit 0; 48 passed; test fixture strengthened only | [validation](../../../evidence/member-1/phase-03/validation.md) |
| `python -m pytest -q tests/unit/test_api_security.py` | API security and controlled failure unit cases | Exit 0; 13 passed, 1 warning | [validation](../../../evidence/member-1/phase-03/validation.md) |
| `python -m pytest -q tests/integration/test_api.py` | Real PostgreSQL API cases | Exit 0; 31 passed, 1 warning, including simulated dependency/commit failures with rollback verification | [validation](../../../evidence/member-1/phase-03/validation.md) |
| Wrong `TEST_DATABASE_CLUSTER_ID` + `python -m pytest -q tests/integration/test_reports.py::test_create_retrieve_and_reopen` | Refuse before destructive work | Expected exit 1; cluster identifier mismatch; independent readback found the existing synthetic record | [validation](../../../evidence/member-1/phase-03/validation.md) |
| Loopback `python -m uvicorn app.main:app --host 127.0.0.1 --port <port> --no-access-log --no-proxy-headers` | Live public smoke and OpenAPI | Health 200, create 201, detail 200, forged-header public PATCH 404; OpenAPI had only three public paths | [validation](../../../evidence/member-1/phase-03/validation.md) |
| Stop dedicated DB while live public server runs; `GET /health` | Actual outage produces safe 503 | DB stop exit 0; 503 with generic unavailable body; public server stopped afterward | [validation](../../../evidence/member-1/phase-03/validation.md) |
| `python -m app.admin_server`; loopback PATCH | Admin listener and auth work locally | Admin OpenAPI contained only status route; no auth 401; generated credential 200 and `resolved`. Listener stopped afterward. | [validation](../../../evidence/member-1/phase-03/validation.md) |
| `python -m compileall -q app migrations tests`; `python -m pip check` | Import/compile and compatible packages | Both exit 0; `No broken requirements found.` | [validation](../../../evidence/member-1/phase-03/validation.md) |
| `python -m ruff check app tests migrations`; `python -m ruff format --check app tests migrations` | Clean lint and format | Both exit 0; `All checks passed!`; `24 files already formatted` | [validation](../../../evidence/member-1/phase-03/validation.md) |
| `git check-ignore .env private.key .venv/check local.db`; `.env.example` | Ignore secrets, allow placeholder | First exit 0 with four paths; example exit 1 as intended | [validation](../../../evidence/member-1/phase-03/validation.md) |
| Limited credential-pattern/link scan; `git diff --cached --check` | No common key patterns, broken links or whitespace errors | Final scan: 53 Git-visible paths, zero narrow key-pattern hits and zero broken local links including this report; staged diff exit 0. Scan does not prove absence of secrets. | [validation](../../../evidence/member-1/phase-03/validation.md) |
| AWS/system T1–T8, S3/EBS, Docker and instructor approval | Real integrated evidence | Not run/pending; local TestClient and loopback smoke are not EC2 reachability evidence | [traceability](../../requirements-traceability.md) |

The one warning is a Starlette TestClient/AnyIO `BlockingPortal` deprecation. The HTTP integration group contains a controlled fake dependency failure and a simulated commit exception; the rest exercise the real local PostgreSQL API. The separate simulated health 503 unit case and the real stopped-PostgreSQL 503 are distinguished above. No tests were skipped in the final 92-test run.

## Corrections, cleanup and limitations

A review added explicit NUL rejection and an offset upper bound to prevent malformed inputs reaching PostgreSQL; all tests passed afterward. Existing tests were retained; the shared fixture was strengthened with cluster provenance. An initial attempt to run a combined background-server smoke script was rejected by automatic approval review as `blocked by policy`. Foreground Uvicorn processes and controlled console shutdown completed public/admin smoke and actual outage checks instead. One temporary cluster restart used a free but unintended port; it was stopped and restarted on its recorded port before final checks. No unrelated data was modified.

The Phase 03 cluster was stopped and both generated DB/admin password files were removed. The pre-existing PostgreSQL service remained running. Recursive cleanup of Phase 02 temporary directories had been blocked by policy; this phase did not attempt to bypass that restriction. The stopped Phase 03 synthetic-data directory remains at `C:/Users/youyo/AppData/Local/Temp/campus-phase03-91ff28d9f77a478c8d1a3cc1add3e23c`; the two earlier paths remain in the [Phase 02 report](PHASE_02_REPORT.md). Manual removal is still needed.

## Requirements, handoffs and delivery

Local API/DB tests are partial groundwork for R4/R6 and future T1/T2/T3/T6. All T1–T8 cloud/system tests remain pending; no S3, EBS, IAM, production Docker, deployment, instructor approval or as-built verification is claimed. Phase 04 must add the UI, photo storage adapter and compensation, plus browser authentication/CSRF design. Member 3 must agree the photo-key/S3/EBS boundary; Member 4 must integrate explicit migrations, public/admin listeners, safe tunnel/TLS and data mount; Member 6 must independently verify integration and cloud test evidence. See [handoff](../../handoffs/member-1-phase-03.md).

Implementation commit: `57eea5a41c58a424c22a3a3018dcdd96fbb71314` (`Implement FastAPI reports and isolated admin API`). Push to `origin/member-1/architecture-research` exited 0, and `git ls-remote` verified that SHA. This report is intentionally a separate subsequent commit; it cannot contain its own future hash. Verify the remote head after its commit/push. No branch other than the assigned branch was pushed or merged.

**Recommendation:** the local backend is ready for team review before Phase 04, subject to manual test-directory cleanup, interface review and a verified secure administration/deployment design. This report is not instructor approval or authorization for Phase 04.
