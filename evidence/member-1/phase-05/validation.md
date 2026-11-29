# Phase 05 validation and measured benchmark

Date 2026-11-29. Windows host Intel Core i7-12650H, 16 logical processors, 16,388,852 KiB visible RAM; Docker Desktop 4.99.0, client/server 29.9.3, Buildx 0.38.1, `desktop-linux`, Linux amd64 engine, 16 vCPU and 8,130,523,136 bytes available memory. Docker CLI was used, not MCP. PostgreSQL was 18.6 (Debian 18.6-1.pgdg13+2). Base tags are Python 3.12.10 Bookworm standard and slim for linux/amd64; digests are in the [replay instructions](../../../benchmarks/phase05/README.md).

## Inputs and method

App revision `2d4ae7f5c0de62ce15d6f5250c0a4d8d29626aa7`; `git archive --format=tar` selected only `app`, `migrations`, `alembic.ini`, `requirements.txt`. The 40-file context was inspected and contained no unexpected files or secrets; `.dockerignore` is allowlisted. SHA-256: archive `cf578a1984901c7309cbed48a4aa3be4e6e9bb1f6602d0bb1d7151bb4f4c10e8`, requirements `9b48148192a0fdce4a2b898f7e7178455a0ac48ab5521e13339b87bddd6a2000`, Dockerfile `1564fd1e535caee47ba2788df42b437b51094bdf54147e39b6d49fe269b95720`. The same template, pip flags, direct requirements, context and platform were used. Run `benchmarks/phase05/reproduce.ps1`; the actual builds used:

```text
docker build --platform linux/amd64 --progress plain --build-arg BASE_IMAGE=python@sha256:91487c05f87617b9d1165274c07a9b0040dfef21a855b5b418a0ebc6aa26c5de --tag campus-phase05-61e1e057fe99:standard <allowlisted-context>
docker build --platform linux/amd64 --progress plain --build-arg BASE_IMAGE=python@sha256:fd95fa221297a88e1cf49c55ec1828edd7c5a428187e67b5d1805692d11588db --tag campus-phase05-61e1e057fe99:slim <allowlisted-context>
docker image inspect --format '{{.RepoTags}} {{.Id}} {{.Size}}' <tags>
```

Builds ran concurrently after separate pulls; comparable build time is omitted. [Build extracts](build-extracts.md) record the warning and limitation about captured exit codes. Measured `docker image inspect` size is not compressed transfer size, cumulative disk usage with shared layers, or runtime memory. [CSV](benchmark-results.csv) columns are variant, base tag, base size in bytes, application size in bytes, application size in MiB, and application image ID. One MiB = 1,048,576 bytes. Standard: 1,590,349,451 bytes = 1,516.675 MiB; slim: 306,461,774 bytes = 292.265 MiB. Difference `(standard - slim)` = 1,283,887,677 bytes = 1,224.411 MiB; `(standard - slim) / standard * 100` = 80.7299% smaller. These are one local measurement per image, not AWS performance or a security scan.

## Checks

| Command/check | Expected | Actual |
|---|---|---|
| `docker run ... python --version`, runtime imports, `python -m pip check` | Matching Python, dependencies load and are consistent | Both Python 3.12.10; imports FastAPI, SQLAlchemy, psycopg, Jinja2, PIL, multipart, Alembic and `app.main`; both checks succeeded, exit 0. [Standard freeze](freeze-standard.txt) and [slim freeze](freeze-slim.txt) identical. |
| `docker run ... python -m alembic upgrade head` | Apply schema on isolated PostgreSQL | Both succeeded, exit 0. |
| Live API on private network and loopback host ports | Health 200, synthetic create 201 and same report read 200 | Both variants passed, matching title. [Machine-readable results](smoke-results.json). No admin listener or photo upload smoke. |
| `python -m pytest -q --tb=line` | Existing guarded test suite on disposable DB | Final run exit 0, 134 passed, 0 skipped, 1 Starlette/AnyIO `BlockingPortal` deprecation warning, 3.47 s. Initial run exit 1: 44 passed, 90 errors, 1 warning because readiness briefly saw PostgreSQL's entrypoint temporary server and cluster identifier was empty. Existing destructive-test guard correctly refused; after the final server was ready the identifier was verified and the unchanged suite reran successfully. |
| `python -m alembic check` | Models match migrations | Exit 0; no new upgrade operations. |
| `python -m ruff check .` / `python -m ruff format --check .` | Clean | Passed; 36 files already formatted. |
| `python -m compileall -q app migrations tests` / `python -m pip check` | Compile and consistent host dependencies | Passed; no broken requirements. |

The test fixture's explicit opt-in, loopback endpoint, exact disposable DB name, pinned host address and actual cluster identifier were preserved. PostgreSQL used tmpfs with no persistent Docker mounts and a loopback-only host port. This is not persistence or cloud evidence.

## Cleanup and limitations

The uniquely named/labelled benchmark app containers were removed after their smokes; the DB and private network were removed after verifying exact IDs, labels and no DB mounts. Generated credential files were removed. Two phase-owned benchmark images remain locally under `campus-phase05-61e1e057fe99:standard` and `:slim`; image IDs are in the CSV. The ignored source archive and isolated context remain for inspection. Existing unrelated containers, previously policy-blocked native-cluster and browser-upload directories, and preexisting user work were left untouched; prior blocked directories need manual cleanup. No Docker global prune, production Docker change, AWS resource, real credential, or comprehensive security audit was performed. The pre-existing deprecation warning remains for Phase 06.
