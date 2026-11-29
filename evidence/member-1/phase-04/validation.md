# Phase 04 validation evidence — 2026-11-29

Sanitized local development evidence; all reports and images shown are synthetic. No AWS credentials or resources were used. The initial branch was clean at `ea653f783d928ca5c22744e6c5ce7749e1089fbf`; fetch succeeded, Phase 03 implementation `57eea5a41c58a424c22a3a3018dcdd96fbb71314` was an ancestor, and `git ls-remote --heads origin member-1/architecture-research` matched the Phase 03 report SHA.

## Docker and database

`docker version`, `docker info`, `docker ps -a` and `docker context show` succeeded: client/server 29.9.3, Docker Desktop 4.99.0, Linux engine, context `desktop-linux`. Before work, unrelated `docker-lab-web-container` was stopped. `docker pull postgres:18.6` exited 0, digest `sha256:e3d24f6906d0760bf4da0dae872415391ededefad23fd471c47dc53b0ddf3c42`. A unique container `campus-phase04-a026bbd47fc14115a6df1cc7ed9c104b`, ID `57e39cdbc2fd74e98c98ec62ff22884b975f3afa63f077483ea49c280b34760f`, was labelled `org.campus.phase=04-test`, bound `127.0.0.1:63742` to container 5432, and used tmpfs rather than persistent mounts (`Mounts=[]`). PostgreSQL reported `18.6 (Debian 18.6-1.pgdg13+2)`. Readiness succeeded; cluster ID was obtained from that new DB and used with the pre-existing explicit opt-in, exact DB name, loopback/port and hostaddr checks. `python -m alembic upgrade head` exited 0 and applied `20261129_01`.

The unchanged Phase 03 baseline `python -m pytest -q` exited 0: `92 passed, 1 warning in 1.66s`. Original tests were preserved; no SQLite substitute was used.

## Final tests and checks

| Command / check | Actual result |
|---|---|
| `python -m pytest -q` | Exit 0; `134 passed, 1 warning in 3.20s`, zero skipped. Includes the original 92 cases and 42 Phase 04 cases. |
| `python -m pytest -q tests/unit/test_storage_phase04.py` | Exit 0; `19 passed in 0.51s`. Image validation, metadata/EXIF stripping, paths, storage and compensation helper. |
| `python -m pytest -q tests/integration/test_frontend_phase04.py` | Exit 0; `23 passed, 1 warning in 2.15s`. Real PostgreSQL + TestClient UI, multipart, CSRF, bounds and injected failure cases. |
| `python -m alembic current`; `python -m alembic check` | Both exit 0; `20261129_01 (head)` and `No new upgrade operations detected.` Alembic does not verify every CHECK constraint. |
| `python -m compileall -q app migrations tests` | Exit 0. |
| `python -m ruff check app tests migrations` | Exit 0; `All checks passed!` |
| `python -m ruff format --check app tests migrations` | Exit 0; `36 files already formatted`. |
| `python -m pip check` | Exit 0; `No broken requirements found.` |

Environment: Python 3.12.10, FastAPI 0.115.12, Pydantic 2.11.7, Uvicorn 0.34.3, HTTPX 0.28.1, SQLAlchemy 2.0.44, psycopg 3.2.13, Alembic 1.17.2, Jinja2 3.1.6, Pillow 11.3.0, python-multipart 0.0.20, Starlette 0.46.2, AnyIO 4.16.0, pytest 8.4.2 and Ruff 0.14.8. The single warning comes from Starlette TestClient referencing deprecated `anyio.abc.BlockingPortal`; it does not fail tests. No warning was suppressed, and no broad dependency upgrade was made. Direct dependencies are pinned; transitives are not locked.

Tests cover metadata validation, MIME/extension spoofing, invalid/empty/oversize/dimension-limited images, metadata stripping, actual bytes with misleading/missing Content-Length, path rejection, form escaping, CSRF, Host/origin/peer rejection, public/admin separation, existing PATCH, and restart with same local directory. On this Windows account an actual directory-symlink creation probe raised OSError; the automated symlink rejection branch used a controlled substitute. Protection against a malicious local writer racing path checks is not proven, especially on Windows without `O_NOFOLLOW`.

Storage-write, unreadable-after-write, insert/rollback, cleanup failure and ambiguous commit cases were deliberately injected. Tests verified local DB/filesystem state: known failure removed the newly written file; cleanup failure retained an orphan and logged a sanitized warning; uncertain outcomes retained files whether the DB row was visible or absent. These simulated failures are not S3 evidence.

## Browser, screenshots, restart and outage

A real local Uvicorn public app and the separate loopback admin listener were exercised using the in-app browser and installed Chrome/Playwright. A synthetic notebook report with generated PNG was created through the browser form, retrieved in detail, browsed at 390px without horizontal overflow, and updated to resolved through the authenticated CSRF-protected admin form. The following screenshots were visually inspected and contain only synthetic content, no credentials or tokens:

- [Home](home.png), [create form](create.png), [detail with photo](detail-photo.png), [mobile](mobile.png), [admin after update](admin.png).

A real Uvicorn restart using the same running database and local storage directory preserved the resolved report and returned the photo with HTTP 200 and `image/png`. This is application/local-file persistence, not EBS/EC2 proof. A separately verified phase-owned PostgreSQL container was stopped: live health changed from 200 to safe 503; restarting the tmpfs container recreated its disposable DB, Alembic upgrade succeeded, and health returned 200. The container restart intentionally erased its tmpfs data and is not a database persistence test. Both local app servers were stopped.

## Fixes and cleanup

The first expanded test run exposed empty browser file inputs being parsed as an empty text value, Alembic logging configuration disabling the orphan warning in tests, and oversize bytes creating huge pytest parameter IDs. The parser now accepts a genuinely empty file control, Alembic preserves existing loggers, and explicit test IDs avoid the oversized output. Focused and full tests were rerun. Review added post-write availability verification and conservative handling of ambiguous commits.

After verifying exact container ID, label and empty mounts, only the phase-owned container was stopped and removed; `docker ps -a` still showed the unrelated `docker-lab-web-container`, and the Windows `postgresql-x64-18` service remained Running. Generated DB/admin secret files and the synthetic upload source were removed. Automatic approval review rejected cleanup of the generated browser-upload directory as `blocked by policy`; the ignored directory remains at `C:/Users/youyo/OneDrive/Documents/ChatGPT/Campus Lost & Found/campus-lost-and-found/.venv/phase04-browser-0fa7030fab0a4a489a5b779fdf0e1e42`, containing only synthetic test photos. It requires manual cleanup. The three prior stopped native-cluster directories remain unresolved; no attempt was made to bypass their restriction.

No AWS, S3, EBS, IAM, production Compose, instructor approval or cloud/system T1–T8 was tested.

## Repository hygiene

A narrow scan of 79 Git-visible paths found zero common AWS access-key/private-key patterns and zero broken local Markdown links excluding the pending phase report; exit 0. This is not a comprehensive secret audit. `git check-ignore .env private.key .venv/check .local-data/photos/sample.png local.db` exited 0 and listed all five; `.env.example` was correctly not ignored (exit 1). `git diff --check` exited 0; the final staged check is reported in the phase report. Screenshot PNG metadata was empty; images were visually reviewed for synthetic content and absence of visible secrets.

## Source and final local checks

The authoritative assignment `CSE363_Cloud_Computing_Project_Updated.pdf` p. 2 and student-confirmed renamed blueprint `CSE363_Campus_Lost_and_Found.pdf` pp. 2 and 4 were available and reviewed for MVP workflows, photo scope and integration contracts. An initially installed but unused `itsdangerous` package was removed from the local virtual environment; it was never added to project requirements. After removal, `python -m pip check` exited 0 and `python -m pytest -q tests/unit` exited 0 with `43 passed, 1 warning in 1.08s`. Application imports, Ruff check/format and compileall were rerun successfully; no code changed after the 134-test PostgreSQL run.
