# Phase 06 local validation

Date: 2026-11-29. Windows / Python 3.12.10, Docker Desktop context `desktop-linux`, client and server 29.9.3. Source baseline `8849444557537fc397a68d8ff3e10bfe5d59db0f`; both Phase 05 implementation commits were ancestors and the Phase 05 report was committed at the fetched remote head. The authoritative nine-page assignment and confirmed 15-page blueprint were read; assignment takes precedence.

## PostgreSQL and regression

PostgreSQL `18.6` ran on randomly chosen `127.0.0.1` ports, in uniquely labelled containers with newly generated disposable passwords, database `campus_phase02_test`, and newly created phase-labelled Docker volumes mounted at PostgreSQL 18's `/var/lib/postgresql`. Final TCP server readiness, actual SQL connection and nonempty `pg_control_system()` cluster ID were checked before migrations and tests. Fixture opt-in, exact name, loopback/port, no URL query, pinned hostaddr and cluster-ID checks were unchanged. A second fresh owned DB was used for the final suite.

| Command/check | Actual |
|---|---|
| Baseline `python -m alembic upgrade head`, `python -m pytest -q` | Upgrade exit 0; 134 passed, 0 skipped, 1 existing AnyIO alias warning, 3.37 s, exit 0. [Sanitized log](baseline-checks.txt). |
| Final `python -m pytest -q` | 137 passed, 1 skipped, 0 failed, 1 new Starlette httpx TestClient deprecation warning, 3.93 s, exit 0. [Log](final-complete-checks.txt). The FIFO test is skipped on Windows because `mkfifo` is unavailable; it separately passed on Linux. |
| `python -m alembic current`, `python -m alembic check` | Both exit 0; `20261129_01 (head)`, no new operations. |
| `python -m ruff check app tests migrations`, `python -m ruff format --check app tests migrations`, `python -m compileall -q app tests migrations`, `python -m pip check` | Exit 0 after formatting the changed Python file. An initial format check reported one file and was fixed. |
| Focused image boundaries | 3 passed: truncated PNG, animated PNG and pixel-area limit. Existing tests cover MIME/extension mismatch, 5 MiB file/body boundaries (including misleading/missing Content-Length), metadata stripping, valid PNG/JPEG, injection-shaped strings, wildcard escaping, filters, pagination, admin/CSRF and injected rollback/ambiguous commit. |
| Real Linux storage | The FIFO child initially blocked and was terminated after 3 s (probe exit 2); after the fix probe exit 0 and the actual `test_storage_linux.py` passed (1 passed, exit 0). Separate temporary Linux test checked regular files, generated key, mode 0600, traversal, symlink leaf/parent, outside sentinel, `O_EXCL` and `O_NOFOLLOW` (exit 0). The first container invocation failed to import `app` until `PYTHONPATH=/srv/campus` was set. Read-only bind mounted current app source; tmpfs was test-only. Parent-swap races and Windows no-follow behavior remain limited. |
| Recovery | [Timestamped events](recovery.json): app restart retained report/photo; real DB stop returned safe 503 and start returned 200; recreating the labelled container on its same labelled volume retained cluster ID, report and photo. This is local Docker, not EBS or EC2 evidence. |
| Loopback admin | Actual HTTP: unauthenticated 401; valid credentials 200 and HttpOnly/SameSite=Strict cookie; bad token and wrong origin 403 with unchanged DB; valid token update 303 and resolved DB state. Existing suite checks wrong/missing Host/Origin/Referer, remote peer, forwarding headers and public route isolation. |

## Browser and audits

[Browser log, exact MCP provenance and screenshots](browser/README.md). Public listener used loopback only; separate admin remained loopback-only. Synthetic reports/photos only. `pip-audit 2.10.1` queried PyPI advisory data on this date against actual `pip freeze`, with `--disable-pip --no-deps`; baseline 104 advisory entries in four packages (duplicate IDs included), final zero, exit 0. [Compact baseline](pip-audit.json), [final](pip-audit-final.json); complete raw audit JSON is retained under ignored `.venv` for local inspection. Transitive packages are not fully hash locked. `docker scout cves local://campus-phase06-df9e63b72ea4:slim --only-severity critical,high` returned exit 0 and **9 critical / 65 high** on 13 packages; exit 0 does not mean clean. [Scan](image-scan-current.txt). Database freshness beyond scan time was not independently verified. `detect-secrets 1.5.0` scanned tracked files and phase evidence; candidate classifications are in [security findings](security-findings.md). No comprehensive audit is claimed.

## Benchmark follow-up

The research Dockerfile now has a valid digest-pinned standard default. The replay script captures Docker's native `$LASTEXITCODE` immediately after its output pipeline. A Windows PowerShell `-File` invocation was blocked by the host execution policy (`UnauthorizedAccess`: running scripts disabled); policy was not changed and the replay script itself was not validated by that invocation. As an independent authorized experiment, the two `docker build` commands were run directly through a Python subprocess that captured actual exit codes and logs. No timing comparison was made. Source revision `a0e0a766a9b6038298fac39cbd2a1e32daae6e08`, same isolated allowlisted archive, requirements, Dockerfile, platform linux/amd64 and matching pinned bases. Both built with exit 0; no `InvalidDefaultArgInFrom` warning appeared. [Raw data, hashes, IDs and smoke results](benchmark.json).

| Image | Docker-reported size | MiB |
|---|---:|---:|
| `campus-phase06-df9e63b72ea4:standard` | 1,595,731,222 bytes | 1,521.808 |
| `campus-phase06-df9e63b72ea4:slim` | 311,843,626 bytes | 297.397 |

Difference 1,283,887,596 bytes, or 80.4576% of standard. Both passed Python/runtime imports, `pip check`, Alembic upgrade and real isolated-PostgreSQL health 200 / create 201 / read 200. This is a new measurement with updated dependencies and source, separate from Phase 05; not compressed transfer size, production Docker evidence, or a security endorsement.

## Cleanup

Both phase-created DB containers and volumes, app/image-smoke containers, MCP containers and generated environment credential files were removed. Unique benchmark images and ignored build contexts, tooling environments, logs and source archive remain for inspection. The newly created browser-photo directory is on a OneDrive reparse-point path and remains for manual cleanup; no recursive deletion was attempted. Previously policy-blocked directories and the unrelated stopped Docker lab container remain untouched. No AWS resources or production Docker/Compose files were created.
