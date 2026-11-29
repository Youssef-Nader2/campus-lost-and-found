# Security remediation status: Phase 07

Severity labels are scanner findings or local engineering assessments, not verified exploitability. Owner assignments are proposed; no approval is implied.

| Finding / severity | Evidence and measured result | Owner / action | Residual risk / release condition |
|---|---|---|---|
| Historical image critical/high | Phase 06 slim: 9 critical, 65 high. Updated pinned Python 3.12.16 Bookworm candidate: **0 critical, 19 high in 7 Debian packages**, Scout 1.28.0 on 2026-11-29; [scan](../evidence/member-1/phase-07/candidate-image-scan.txt). This is not a controlled comparison and different image contents can affect results. | M4 assesses all IDs, updates base/system packages, retests and rescans. PAM `CVE-2025-6020` reports an available fix `1.5.2-6+deb12u3`; other findings report no fixed version in the scanner data. | Do not release with unresolved critical/high without a reviewed responsible-team/instructor risk decision. Scanner metadata may be incomplete; none of the 19 was verified as a false positive. |
| Python dependency advisories | Baseline Phase 06 audit had 104 entries; targeted package upgrades followed. Phase 07 candidate and current tested environment each reported zero known pip-audit advisories. | M1/M4 maintain dependency review, hash-lock transitive packages and repeat audits. | A clean advisory query is not proof of security; supply-chain and runtime threats remain. |
| FIFO photo read, medium local availability | Phase 06 Linux reproduction and fix; Phase 07 Linux candidate test passed. | M1/M3 keep storage root private and retain regression test. | `O_NONBLOCK` and no-follow checks do not close every parent-path race. Validate target platform/filesystem and S3 adapter separately. |
| TestClient deprecation, low | Isolated httpx2 2.16.2 trial and full suite passed without the warning; `pip-audit` reported no known advisories for the tested environment. | M1 added the pinned development dependency; M6 monitors compatibility and audit data. | New dependency has its own supply-chain risk; transitive dependencies are not locked. TestClient change is not a production security control. |
| Missing favicon, low | Original local SVG and route verified by browser request 200; no favicon 404 in Phase 07 console. | M1 fixed and added an integration assertion. | Other deliberate 422/404 negative requests remain expected. |
| Anonymous write abuse, high for public deployment | Public reports are intentionally anonymous; no rate limiting or institutional identity is implemented. | M4/M2 plan ingress throttling and network controls; team decides identity. | No public deployment until controls are designed, tested and approved. |
| Admin transport and identity, high for public deployment | Separate Basic-auth admin service is loopback-only; local CSRF/host/origin/peer checks passed. | M4/M2 design and verify restricted SSH tunnel or HTTPS, identity and network boundaries; M6 tests actual deployment. | Never expose credentials over public HTTP or relax loopback checks merely to pass tests. |
| Upload and filesystem boundary, medium | Bounded input, PNG/JPEG validation/re-encoding and storage compensation tested locally. | M3/M4 verify S3 adapter, ingress limits, ownership, reconciliation and platform behavior. | Cross-store commits remain non-atomic; ambiguous commits require inventory reconciliation. |
| Reproducibility and log redaction, medium | Direct requirements pinned; transitive packages not fully hash locked. Sensitive errors sanitized in local tests. | M4/M6 lock/review dependencies and validate production logs and secrets. | Do not infer full supply-chain or logging security from these limited checks. |
| Script execution policy / cleanup, low | Phase 06 PowerShell `-File` replay blocked by system policy. Cross-platform Python replay was actually used to build Phase 07 candidate. | M4 validates PowerShell in a permitted environment if needed; user may manually inspect/remove documented owned scratch paths. | Do not bypass policy or traverse OneDrive reparse points for deletion. |

## Candidate advisory inventory

Scout reports Debian package origin for the 19 high findings; Python audit is separate. Versions/fixes are as reported by the scanner at scan time, not independent exploitability or package-repository validation:

| Installed package | High advisory IDs | Scanner fixed version |
|---|---|---|
| krb5 `1.20.1-2+deb12u5` | CVE-2026-119079, CVE-2026-112323, CVE-2026-112322, CVE-2026-112321, CVE-2026-112320, CVE-2026-112314 | Not fixed |
| sqlite3 `3.40.1-2+deb12u2` | CVE-2026-119379, CVE-2026-119374, CVE-2026-119373 | Not fixed |
| openssl `3.0.22-1~deb12u2` | CVE-2026-107493, CVE-2026-84786, CVE-2026-107496 | Not fixed |
| util-linux `2.38.1-5+deb12u3` | CVE-2026-53615, CVE-2026-78410, CVE-2026-53613 | Not fixed |
| zlib `1:1.2.13.dfsg-1` | CVE-2026-85091, CVE-2026-76844 | Not fixed |
| pam `1.5.2-6+deb12u2` | CVE-2025-6020 | `1.5.2-6+deb12u3` |
| glibc `2.36-9+deb12u14` | CVE-2026-84243 | Not fixed |
