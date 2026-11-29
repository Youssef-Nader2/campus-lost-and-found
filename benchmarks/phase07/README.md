# Phase 07 isolated image candidate

This research image is not the production Dockerfile. The [Docker Official Python image](https://hub.docker.com/_/python), accessed 2026-11-29, supplied the `python:3.12-slim-bookworm` tag resolved during the experiment to Python 3.12.16 and `sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64` for the pinned image reference. Do not silently float this digest for reproduction; M4 should check the current supported image, update the digest deliberately and repeat tests/scans.

From a repository checkout with Python 3.12, Git and Docker, run:

```text
python benchmarks/phase07/replay.py --revision 0f9bc6318785b3723850fc0115f7a95212e7e54c --tag campus-phase07-replay:research --output evidence/member-1/phase-07/replay-local.json
```

The script archives only committed app, migrations, Alembic and runtime requirements, obtains the committed research Dockerfile and allowlist, builds on linux/amd64, saves Docker's actual return code without a shell pipeline, and records hashes, ID and Docker-reported size. The context, archive and build log remain in ignored `.venv`; remove only your own resources. `--tag` and `--output` identify owned test artifacts; avoid reusing another image tag or overwriting evidence. Runtime transitive dependencies are not hash locked, so future resolutions may differ. The prior PowerShell `-File` replay remains unverified under the host execution policy; no policy was changed.

The tested candidate was a **single hardening candidate**, not a controlled standard/slim comparison. It passed the documented [smokes and Linux checks](../../evidence/member-1/phase-07/validation.md), but still had 19 high Scout findings. It is not approved for production. Historical [Phase 05](../../evidence/member-1/phase-05/validation.md) and [Phase 06](../../evidence/member-1/phase-06/validation.md) comparisons remain separate.
