# Phase 03 validation evidence — 2026-11-29

Sanitized local results; no credentials, real personal data or AWS resources. Starting branch was clean at `6e329210f45d9ceb2cf2430b7b3a06b87d17326c`. `git fetch origin` exited 0, `git merge-base --is-ancestor 99c46a853ab44acdb6d2aad6f3e18de644861bb7 HEAD` exited 0, and `git ls-remote --heads origin member-1/architecture-research` returned the same Phase 02 report SHA.

## Environment and baseline

Python 3.12.10, PostgreSQL 18.6, SQLAlchemy 2.0.44, psycopg 3.2.13, Alembic 1.17.2, FastAPI 0.115.12, Pydantic 2.11.7, Uvicorn 0.34.3, HTTPX 0.28.1, pytest 8.4.2 and Ruff 0.14.8 on Windows. A fresh unique temporary cluster was created with `initdb`, SCRAM, generated temporary password, loopback address and randomly allocated port; `createdb` created `campus_phase02_test` and `python -m alembic upgrade head` exited 0, revision `20261129_01`. The existing PostgreSQL service was not altered. The untouched Phase 02 baseline `python -m pytest -q` exited 0: `48 passed in 0.46s`.

The destructive-test fixture now also compares `TEST_DATABASE_CLUSTER_ID` (captured from `pg_controldata` of the freshly created cluster) with `pg_control_system()` on the connected server before migration or test cleanup. Explicit opt-in, exact DB name, literal loopback/port, rejected URL query and pinned libpq hostaddr remain. These checks do not make an existing database disposable: the operator must create and own a fresh cluster. With a deliberately wrong cluster ID, `python -m pytest -q tests/integration/test_reports.py::test_create_retrieve_and_reopen` exited 1 before destructive operations with `Test cluster identifier mismatch; destructive operations refused`; a separate readback returned `records_after_refused_test=1`. This was an intentional negative test, not a suite failure.

## Test commands and results

| Command | Actual result |
|---|---|
| `python -m pytest -q` after final code changes | Exit 0; `92 passed, 1 warning in 1.43s`. |
| `python -m pytest -q tests/unit/test_config.py tests/integration/test_reports.py` | Exit 0; original DB regression tests `48 passed in 0.42s`. Existing tests retained; shared fixture was strengthened for cluster provenance. |
| `python -m pytest -q tests/unit/test_api_security.py` | Exit 0; `13 passed, 1 warning in 0.60s`. Includes simulated health failure, startup/auth/route registration and forged-header cases. |
| `python -m pytest -q tests/integration/test_api.py` | Exit 0; `31 passed, 1 warning in 1.23s` against PostgreSQL through TestClient. Includes a controlled fake repository outage and a simulated commit exception against a real DB; the latter verifies no inserted row remains. |
| `python -m compileall -q app migrations tests` | Exit 0; no output. |
| `python -m ruff check app tests migrations` | Exit 0; `All checks passed!` |
| `python -m ruff format --check app tests migrations` | Exit 0; `24 files already formatted`. |
| `python -m pip check` | Exit 0; `No broken requirements found.` |

The warning is a Starlette TestClient/AnyIO `BlockingPortal` deprecation, not a test failure. Direct dependencies are pinned; transitive packages are not locked.

## Loopback HTTP, OpenAPI and real outage

A foreground Uvicorn public server was run at a random loopback port with `python -m uvicorn app.main:app --host 127.0.0.1 --port <port> --no-access-log --no-proxy-headers`. `GET /health` returned 200 `{"status":"ready"}`; OpenAPI paths were `/health`, `/reports`, `/reports/{report_id}` only. Synthetic JSON creation returned 201 and detail returned 200; public PATCH with forged forwarding headers returned 404. After `pg_ctl ... -m fast -w stop` stopped only the dedicated cluster, `GET /health` returned 503 `{"error":{"code":"unavailable","message":"Database unavailable"}}`. The server logged only `Database unavailable (OperationalError)` and was stopped via its foreground console. This is a real local PostgreSQL outage, not an AWS test.

The owned cluster was restarted on its original loopback port for final validation and a separate foreground `python -m app.admin_server` bound `127.0.0.1:8001`. Admin OpenAPI contained only `/reports/{report_id}/status`. A missing Basic credential returned 401 and a generated disposable credential updated a synthetic report with 200 and `resolved`. The local listener was stopped cleanly via its console. TestClient also verified a non-loopback peer with forged forwarded/host headers gets 403, and the public app does not register the mutation even with valid credentials. Neither test proves EC2, SSH or TLS network enforcement.

An initial combined script for background ASGI processes was rejected by automatic approval review as `blocked by policy`; the safe foreground-server method above completed the smoke/outage work. A code review added rejection for NUL in inputs and an upper bound on offset to prevent PostgreSQL parameter errors, then the entire suite was rerun. One temporary cluster restart used a free but unintended port; it was stopped and restarted on the originally recorded port before testing. No data outside the owned cluster was modified.

## Cleanup and limits

The Phase 03 cluster was stopped with `pg_ctl`, exit 0. Its generated DB password and admin password files were removed, and their absence verified. The existing `postgresql-x64-18` service remained Running. The prior automatic review rejected recursive deletion of Phase 02 test directories, so no attempt was made to bypass that policy or reuse them. The stopped Phase 03 temporary cluster directory `C:/Users/youyo/AppData/Local/Temp/campus-phase03-91ff28d9f77a478c8d1a3cc1add3e23c` also remains for manual cleanup; Phase 02's two paths remain listed in its report. No production Docker, AWS, S3, EBS, IAM, instructor approval or system/cloud T1–T8 was tested.

## Repository checks

The local Git-visible file scan examined 52 paths: zero AWS access-key/private-key pattern matches and zero broken local Markdown links (pending Phase 03 report excluded), exit 0. This narrow pattern scan cannot establish absence of all secrets. `git check-ignore .env private.key .venv/check local.db` returned all four paths, exit 0; `git check-ignore .env.example` exited 1 as expected. A direct import of the app, admin server, routes and security modules exited 0 without opening a DB connection. `git diff --check` exited 0; staged checks are recorded in the report.
