# Member 6 Phase 02 — Final Verification and Submission

**Date:** 2026-12-01 (Africa/Cairo)
**Branch:** `member-6/testing-documentation`
**Result:** PASS, scoped; final AWS state verified stopped
**Profile/region:** `campus-lab` / `us-east-1`

## Final R1–R8 and T1–T8 status

The full goal, method, expected/actual outcome, provenance and limitations for every requirement and test are in [REQUIREMENTS_AND_TEST_MATRIX.md](REQUIREMENTS_AND_TEST_MATRIX.md). Statuses are scoped as follows:

| Area | Result | Qualification |
|---|---|---|
| R1/T1 — deployment and workflow | PASS, scoped | M6 live HTTP health returned 200/`ready`; synthetic UI workflow evidence from M4/M6 local tests was reused. No cloud report/photo was created in this run. |
| R2/T6 — network isolation | PASS, scoped | Current app path and guest bindings verified. External TCP/5432 and :8001 probes timed out; live SG reads had no ingress for either. A timeout alone does not prove the filtering layer. No second authorized source was available for a foreign-source SSH probe. |
| R3 — IAM | PASS under course alternative | Existing LabInstanceProfile/LabRole used; S3 Put/Get and a read-only IAM denial reused from prior evidence. LabRole is broad, not least privilege. |
| R4/T3/T5 — EBS and recovery | PASS for documented synthetic/sample scope | UUID-mounted encrypted data EBS, sample snapshot restore and isolated synthetic PostgreSQL logical restore were verified in prior phases. No live DB backup/restore is claimed. |
| R5/T4 — S3 | PASS, scoped | Existing private, encrypted, versioned bucket, all four Block Public Access settings and prior synthetic version/photo tests verified/reused. |
| R6/T2 — Docker/runtime | PASS with trade-offs | Local suite and deployment passed; M4 image scan still has medium/low/unspecified findings. M1 slim size reduction and M4 final-image +11.84% comparison are both reported without an improvement claim for the latter. |
| R7/T7 — AWS operations | PASS | Existing guarded scripts completed preflight/start/cleanup and a final independent read using the fixed profile/region. |
| R8/T8 — recovery/monitoring/cost | PASS with limits | M4 controlled recovery and M5 metrics/cost evidence reused; no second failure injection or project-cost claim. Recovery remains operator-driven. |

## M6 live verification and cleanup

- Preflight found one existing project `t3.small`, two EBS volumes and one S3 bucket; the instance was stopped. VPC/subnets/routes, source-scoped SSH baseline, LabInstanceProfile, IMDSv2, encrypted EBS/snapshot and private encrypted/versioned S3 controls matched saved project evidence.
- The existing instance passed EC2 system and instance checks. Compose, Nginx and admin service were active. One app and one database container were present; app host binding was `127.0.0.1:8000`, PostgreSQL had no host listener/publication, and admin listened only on `127.0.0.1:8001`.
- External `:8080/health` returned HTTP 200 with status `ready`. Direct external TCP probes to 5432 and 8001 timed out; live security-group reads independently showed no ingress for those ports. The temporary HTTP and SSH rules were source-restricted to the operator and removed at cleanup.
- A strict-SSH local forward bound to `127.0.0.1:18001`; `GET /admin` returned 401 without credentials. No password was read or logged. M4's authenticated login/CSRF transition evidence was reused.
- `scripts/stop-aws.ps1 -Confirm:$false` passed. A separate `scripts/check-aws.ps1` read confirmed the instance stopped, one saved SSH-only ingress rule, retained encrypted attached data volume (8 GiB), completed encrypted snapshot, S3 versioning and four public-access-block settings. The private run record was removed, the tunnel process exited and local port 18001 was closed. No new infrastructure resource was created and no retained resource was deleted; the two temporary security-group rules were removed.

Sanitized outputs are in [live-validation.json](../../evidence/member-6/phase-02/live-validation.json); the exact read-only guest listener check is [guest-listener-check.sh](../../evidence/member-6/phase-02/guest-listener-check.sh). The external TCP probe shell syntax was not retained, so it is not represented as an exact command in the evidence. The observed result and its interpretation are recorded without guessing the filtering layer.

## Submission artifacts

- [Requirements/test matrix](REQUIREMENTS_AND_TEST_MATRIX.md)
- [Technical report DOCX](FINAL_TECHNICAL_REPORT.docx) and [10-page PDF](FINAL_TECHNICAL_REPORT.pdf); eight technical body pages, excluding the cover and references
- [Editable SVG architecture](aws-as-built.svg) and [rendered PNG](aws-as-built.png)
- [Six-speaker demonstration plan](DEMO_PLAN.md) and [submission checklist](FINAL_SUBMISSION_CHECKLIST.md)
- Updated [README](../../README.md), [contribution log](../../CONTRIBUTIONS.md) and [AI assistance declaration](../../AI_ASSISTANCE.md)
- Sanitized live evidence under [evidence/member-6/phase-02](../../evidence/member-6/phase-02/)

## Errors and limits

An initial PowerShell `-File` invocation passed `-Confirm:$false` as the string `False` and failed parameter binding before any AWS write. Re-running the script as a parsed PowerShell command fixed the invocation; the guarded run then passed. A first read-only guest-check script draft had a local PowerShell parsing/expansion error; it was corrected before the guest inspection, and the final check passed. The bundled DOCX renderer could not find LibreOffice; Microsoft Word exported the PDF instead. All 10 PDF pages and the diagram were visually inspected.

The application demo was HTTP-only and source-restricted. The TCP timeouts do not identify the network filtering layer. The current phase did not repeat the full synthetic UI suite, S3 writes, IAM denial, EBS restore, PostgreSQL restore or monitoring reads. No unauthorized-source SSH test was run because no second authorized source was available. No new infrastructure resource was created and no retained resource was deleted; two temporary source-restricted security-group rules were added and removed. Human review, student names/contributions, any required separate approval record, and course-platform submission remain outstanding; approval is reported only as the student's statement.

## Git and PR delivery

The existing `origin/main` and M6 branch relationship were checked before changes; `origin/main` remained an ancestor and already included the latest M5 integration. No other worktree or branch was changed.

- **Package commit:** `f06500bf83289b64c3f986809a58ee05a6e8730e` (`docs(member6): finalize integrated verification and submission`).
- **Push:** verified the remote `member-6/testing-documentation` tip matched the package commit; the final delivery-record commit is pushed on the same branch.
- **Pull request:** [#5](https://github.com/Youssef-Nader2/campus-lost-and-found/pull/5) targets `main`, is open and unmerged. No checks were reported on the branch when verified.
