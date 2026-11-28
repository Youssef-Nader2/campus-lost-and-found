# Phase 02 local validation — 2026-11-29

All credentials and connection strings omitted. Initial branch was clean at `1d0d5bb04101991217638860a9487fa43e034318`; `git fetch origin` and `git ls-remote --heads origin member-1/architecture-research` exited 0 and the remote matched that commit. The user confirmed the blueprint was renamed to `CSE363_Campus_Lost_and_Found.pdf`; this resolves the name question by confirmation, not byte comparison. Historical Phase 01 evidence is unchanged.

## Environment and isolation

Windows, Python 3.12.10, SQLAlchemy 2.0.44, psycopg 3.2.13, Alembic 1.17.2, pytest 8.4.2, Ruff 0.14.8 and PostgreSQL 18.6. Docker client 29.9.3 was present; `docker info` failed because the Linux engine pipe was absent. The PATH did not contain `psql`, but a PostgreSQL 18 installation existed. A new temporary cluster was initialized under a unique temporary directory, with generated disposable credentials, SCRAM authentication, loopback-only binding, a dynamically chosen port and an explicitly created `campus_phase02_test` database. The pre-existing PostgreSQL service was not modified. Tests require opt-in, literal loopback, explicit port, exact disposable database name and no URL query parameters, and pins libpq hostaddr to the validated loopback address; these checks cannot prove the database is disposable, so a dedicated cluster is required. No credentials or actual URL are in this evidence.

## Actual checks

| Command/check | Actual result |
|---|---|
| `python -m alembic upgrade head` | Exit 0; `Running upgrade -> 20261129_01` |
| `python -m alembic current` | Exit 0; `20261129_01 (head)` |
| `python -m alembic check` | Exit 0; `No new upgrade operations detected.` Alembic autogeneration does not cover every CHECK constraint, so this is not complete constraint verification. |
| `python -m alembic downgrade base` | Exit 0; `Running downgrade 20261129_01 ->` against the isolated database only. |
| `python -m alembic upgrade head` | Exit 0; restored revision `20261129_01`. |
| `python -m pytest -q` | Exit 0; `48 passed in 0.41s` against a fresh dedicated PostgreSQL cluster after the final isolation change. |
| `python -m pytest -q tests/unit` | Exit 0; `11 passed in 0.03s`. |
| `python -m pytest -q tests/integration` | Exit 0; `37 passed in 0.51s`, including migration downgrade/re-upgrade, constraints, rollback and session reopening. |
| `python -m compileall -q app migrations tests` | Exit 0, no output. |
| `python -m ruff check app migrations tests` | Exit 0; `All checks passed!` |
| `python -m ruff format --check app migrations tests` | Exit 0; `13 files already formatted`. |
| `python -m pip check` | Exit 0; `No broken requirements found.` |

The versioned test helper sets its own environment only for the isolated cluster; commands above are the invoked Python subcommands. The test runner guards destructive test setup, whereas the Alembic CLI does not: confirm the target before using it. The local phase helper and temporary credentials are not committed.

Schema inspection on PostgreSQL 18.6 (SQLAlchemy inspector): revision `20261129_01`; UUID primary key, title `VARCHAR(120)`, description `TEXT`, kind `VARCHAR(5)`, category `VARCHAR(80)`, location `VARCHAR(160)`, event date `DATE`, status `VARCHAR(8)` default `open`, nullable photo key `TEXT`, and timezone-aware created timestamp default `now()`. All except photo_key are non-null. Seven named CHECK constraints cover controlled values, nonblank strings, description length and object key; `uq_reports_photo_key` is unique; `ix_reports_filters` is `(kind, category, status)` and `ix_reports_created_id` is `(created_at, id)`. `created_at` timezone flag is defined in both model and migration; exact inspector type rendering was `TIMESTAMP`.

## Corrections during validation

- The first `initdb` attempt failed (exit 1) because PowerShell split `--pwfile=` from its path; a corrected separate argument succeeded. Its temporary password file and empty directory were removed.
- The first pytest collection failed (exit 2) because a generated backslash test literal was unterminated; replacing it with `chr(92)` fixed collection.
- A later negative test expected the ORM to send `None` as SQL NULL for a column with a server default; SQLAlchemy omitted it and used `open`. Sending `sqlalchemy.null()` tested the actual NOT NULL constraint; the rerun passed.
- Initial Ruff checks identified one unused import and formatting differences; the import was removed, files formatted and checks rerun successfully. The first ad-hoc schema inspection lacked the repository on `PYTHONPATH`; rerunning with it set succeeded.
- After the initial cleanup attempt, a safety review pinned the test connection host address so a conflicting libpq environment default could not redirect it. A fresh isolated cluster ran the complete migration cycle and `pytest -q` (48 passed, exit 0); the same suite passed with a conflicting `PGHOSTADDR=192.0.2.1` (48 passed, exit 0). The unit/integration split above was recorded before this connection-only fixture hardening.
- A review tightened the photo-key CHECK against leading whitespace before an HTTP(S) URL and made invalid unhashable filter values raise a clear validation error; the isolated migration was recreated and all tests rerun.

No AWS, S3, EBS, Docker/Compose, web endpoint, network boundary, cloud recovery, cost or instructor approval was tested. Local session reopening is not evidence of container recreation or EBS/EC2 persistence.

## Cleanup and repository checks

`pg_ctl -D <dedicated temporary data directory> -m fast -w stop` exited 0 (`server stopped`); the pre-existing `postgresql-x64-18` service remained Running. Automatic approval review rejected recursive deletion of the dedicated cluster directory with `blocked by policy`. The generated `pw.txt` was removed successfully and its absence verified; the stopped synthetic-data directory remains at `C:/Users/youyo/AppData/Local/Temp/campus-phase02-171037e4ee664ce3b72e1101024196d9`. A second fresh verification cluster was stopped successfully after the isolation fix, and its password file was removed; its remaining directory is `C:/Users/youyo/AppData/Local/Temp/campus-phase02-c255eecff7a94b6dbcdca3d78c0aff83`. Both can be inspected and removed manually by the user. No unrelated data was removed.

`git check-ignore .env private.key .venv/check local.db` exited 0 and listed all four; `git check-ignore .env.example` exited 1 as expected because the placeholder example is allowed. `python -c` imports of config, database, models and repository exited 0 (`imports OK`). Secret checks are limited and do not prove absence of all secrets.
