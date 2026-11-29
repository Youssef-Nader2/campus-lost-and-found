# Member 1 integration review

**Date:** 2026-11-29. **Recommendation: READY FOR LOCAL INTEGRATION REVIEW.** This recommendation is for a draft PR and team review only. It is not merge authorization, instructor approval, AWS acceptance or permission to deploy. No AWS resource, production Docker/Compose, main-branch push, merge or other member's branch change was made.

## Git and scope

At preflight, the local and fetched remote source `member-1/architecture-research` were `ef93ec8226f588ee3a420cf987b5ff96247c4470`; `origin/main` was `707203abfbb6172ee72472a20b3bf502678bf19d`. The target was an ancestor: **0 commits only on main, 19 only on the source branch**. A `git merge-tree --write-tree` check returned successfully with no conflicts, without performing a merge. The requested Phase 07 implementation commits `0f9bc6318785b3723850fc0115f7a95212e7e54c` and `d5879c724053225f214c873932912176c925471d` were ancestors of the fetched source. Phase 07 and consolidated reports, proposal Markdown/PDF, evidence and all five handoffs were verified in that committed tree.

The full baseline diff covered 159 paths: local app/migration/tests, proposed architecture/ADRs, reports, benchmark-only tooling, documentation and synthetic evidence, plus the README change. It was reviewed for scope, generated assets, secrets and contracts. The separate user-requested remote deletion of `AI_ASSISTANCE.md` remains preserved; current contribution documentation and the consolidated report contain an AI declaration. Untracked `MCP_VERIFICATION_REPORT.md` and `evidence/mcp-test/` were left untouched and excluded. `git diff --check` against the baseline target passed. GitHub CLI found **no existing PR**, open or closed, with this head and base at preflight. The GitHub connector could not access the repository (404; search 422), so the authenticated CLI is the available fallback.

## Acceptance checks

| Check | Actual result |
|---|---|
| Fresh PostgreSQL suite | PostgreSQL 18.6 in a uniquely named/labelled disposable container and volume, random loopback port, generated credentials and exact dedicated DB. Final TCP SQL readiness and cluster ID verified; opt-in, loopback, no-query, pinned hostaddr and ID guards unchanged. `alembic upgrade head` exit 0; `pytest -q` exit 0: **137 passed, 1 skipped, 0 warnings** in 5.35 s. |
| Linux check | FIFO regression in an isolated Linux container with current source mounted read-only: **1 passed**, exit 0. |
| Migration and code quality | Alembic current/check exit 0, revision `20261129_01 (head)`, no new operations; Ruff lint/format, compileall and pip check exit 0. |
| Dependency and secret review | Fresh `pip-audit 2.10.1` returned zero known advisories, exit 0; no comprehensive security guarantee. `detect-secrets 1.5.0` flagged 15 candidates; inspected actual lines are example/test values, documentation references and benchmark SHA values. A separate scan of new review files found zero candidates. |
| Contracts and requirements | Reviewed current schema/migration, public/admin isolation, loopback/CSRF/auth, local photo adapter, ADRs, diagram and five handoffs. No material local integration blocker was identified. R1–R8 and cloud T1–T8 remain pending, not passed. |
| Evidence and links | Existing Phase 07 direct Docker MCP log and pagination call were checked, all five referenced screenshots verified as PNG, and five local recovery events were present; these earlier tests were not rerun here. Current Markdown links resolve. Four preserved Phase 01–04 historical report links still point to the intentionally deleted AI file. |

[Detailed commands and sanitized evidence](../../../evidence/member-1/integration-review/validation.md), [test log](../../../evidence/member-1/integration-review/regression-checks.txt), and [fresh dependency audit](../../../evidence/member-1/integration-review/pip-audit.json).

## Separate outstanding conditions

- **Production release:** Phase 07's research candidate reported **0 critical / 19 high** findings across seven Debian packages. M4 must assess, patch or replace the base, rebuild and rescan; unresolved critical/high findings require an explicit responsible-team/instructor risk decision. The local foundation and draft PR do not authorize deployment. Secure admin transport, public-write abuse controls, identity and real network/storage controls remain unverified.
- **Proposal/submission:** names and student IDs are unconfirmed, and topic/deployment/instructor approval is not evidenced. The proposal's original EC2 + IPv4 amounts remain partial. A new [cost cross-check](../../integration-cost-review.md) uses the public S3 regional price list and AWS's illustrative gp3/snapshot examples, yielding **illustrative subtotals** of $2.347 for 30 instance hours and $20.218 for 720 hours. Internet egress and tax remain unpriced; regional gp3/snapshot assumptions and all actual usage need M5 verification. These are not complete totals or invoices, and no lab credit/free-tier entitlement is assumed. [S3 source data](../../../evidence/member-1/integration-review/s3-price-evidence.json).
- **Cloud integration:** M2 owns EC2/VPC/network, M3 IAM/EBS/S3 and restore, M4 production packaging/deployment, M5 automation/cost/cleanup, and M6 independent T1–T8 and final team documentation. See [M2](../../handoffs/member-2.md), [M3](../../handoffs/member-3.md), [M4](../../handoffs/member-4.md), [M5](../../handoffs/member-5.md) and [M6](../../handoffs/member-6.md) handoffs. Actual AWS resources, an as-built diagram and all cloud acceptance evidence remain pending.

## Changes, cleanup and attribution

This review added `docs/integration-cost-review.md`, linked it from `docs/research-cost-assumptions.md`, and added `evidence/member-1/integration-review/` with the validation record, regression log, dependency audit and S3 price-list evidence. This report is the only other new file. No application code was changed. The exact disposable test container, volume and generated credentials were removed after identity/label/mount checks; unrelated containers, prior policy-blocked directories and user files were not touched.

OpenAI Codex assisted the user with this local review, tests, price-source check and documentation; the student/team must independently review and accept responsibility. No other-member participation or instructor approval is inferred.

The review/evidence commit `5be6b8a1e07ad845c508b942091fe36160bd2505` was pushed to `origin/member-1/architecture-research`; the independently verified remote head before this report was the same SHA. This report cannot include its own future commit hash; the final report commit and verified remote head are supplied with the PR status at delivery. The PR remains subject to actual team/student review and explicit merge authorization.
