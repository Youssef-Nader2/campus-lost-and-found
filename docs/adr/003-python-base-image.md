# ADR 003: Standard or slim Python image?

- **Question:** Which matching Python base is the better starting point for the application image?
- **Status/date/scope:** Slim recommended for local design, 2026-11-29; M4 owns the production Dockerfile. R6 and future T2.
- **Criteria:** size, runtime dependencies, portability, reproducibility, maintenance, security and build effort.

| Alternative | Advantages | Trade-offs |
|---|---|---|
| Python 3.12.10 Bookworm standard | Broader Debian packages can simplify native builds and troubleshooting. | The tested application image is much larger; maintaining extra packages creates a larger update surface. |
| Python 3.12.10 slim Bookworm | Smaller measured application image; all tested dependencies installed and ran here. | Fewer tools and native libraries are included; new dependencies may need explicitly installed OS packages. |

**Measured:** using the same committed app, dependencies, build instructions and platform, standard was 1,590,349,451 bytes and slim 306,461,774 bytes: slim was 80.73% smaller. Imports, `pip check`, migrations and a live create/read smoke passed for both; dependency freezes matched. Details and limits are in [benchmark evidence](../../evidence/member-1/phase-05/validation.md). The official [Python Docker Official Image](https://hub.docker.com/_/python), Docker, accessed 2026-11-29, describes the slim variant and its reduced package set.

**Engineering judgment:** recommend slim for M4's starting point if its production build verifies every native dependency and operating-system package. Digests aid replay, but unpinned transitive packages and external repositories can change. Build timing was not fairly measured. No vulnerability scan was run: smaller does not establish security. Reconsider standard when native builds, diagnostics, compatibility, build reproducibility or maintenance justify the additional size. M4 must independently test the production build and a second R6 improvement; M6 verifies T2.

**Phase 07 follow-up:** the historical sizes above remain Phase 05 measurements. Subsequent scans found critical/high issues in the old base; a newer slim candidate still has 19 high findings. The candidate is not a release recommendation. See [remediation status](../security-remediation-status.md) before choosing a production base.
