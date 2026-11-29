# M5 handoff: operations, automation and cost

- **Ownership:** agreed automation scripts, CLI evidence, operations and final cost/cleanup documentation; coordinate `docs/research-cost-assumptions.md`, contribution log and shared evidence naming with M1/M6.
- **Dependencies/inputs:** instructor-approved lab access, region/account, temporary role/session credentials, actual resources from M2/M3/M4, permitted operations and lab credit. Do not create unapproved resources or print credentials.
- **Tasks/output:** reusable parameterized CLI procedures/scripts across at least two AWS services, safe health/log/metric collection, a failure and recovery drill, a scoped cleanup plan and cost monitoring. Document expected vs actual output and preserve unrelated resources; no global prune or irreversible cleanup without authorization.
- **Cost:** start with [priced partial subtotals and unpriced items](../research-cost-assumptions.md); validate actual regional rates, hours, EBS/snapshot/S3 retention, IPv4 allocation, transfer, taxes and lab credit. A stopped EC2 instance does not erase storage costs. Produce an actual calculator estimate, not an invoice claim.
- **Tests/evidence/acceptance:** M6 observes three CLI operations, reusable script, monitoring/failure/recovery and documented cleanup; record dates, versions, commands, permissions/errors and post-cleanup inventory. All cloud work remains pending.

App/contract baseline `0f9bc6318785b3723850fc0115f7a95212e7e54c`; synchronize against the final reviewed Phase 07 head.
