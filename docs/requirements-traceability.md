# CSE363 requirements traceability

This page is a short index. The current evidence audit, expected/actual results, dates, provenance and limitations are in the [Member 6 integrated requirements and test matrix](member-6/REQUIREMENTS_AND_TEST_MATRIX.md). It supersedes the early planning statuses that marked all tests pending.

| Area | Current status | Audit detail |
|---|---|---|
| R1 — EC2 deployment | PASS, scoped | Existing EC2 app was reached over operator-restricted HTTP. No production TLS claim. |
| R2 — VPC/network isolation | PARTIAL | VPC/subnet/routes/SG and historic allowed/blocked paths are documented. Integrated live T6 requires bounded revalidation. |
| R3 — IAM | PASS under page 8 LabRole/LabInstanceProfile alternative | Workload S3 allowed actions and a read-only IAM denial are recorded. Role is broad, not least privilege. |
| R4 — EBS/recovery | PASS for sample/synthetic recovery | Separate UUID-mounted encrypted volume, stop/start persistence, sample snapshot restore, and synthetic-only isolated PostgreSQL logical restore are evidenced. |
| R5 — S3 | PASS, scoped | Private/versioned/encrypted bucket, prior version, presigned access, anonymous denial and app photo path are evidenced. |
| R6 — Docker | PASS with measured tradeoffs | Multi-service Compose, health, persistence, multi-stage/non-root runtime and a measured size comparison are evidenced. M4 image is 11.84% larger than M1 candidate; scan residuals remain. |
| R7 — CLI | PASS, prior-member evidence | M5 guarded PowerShell 5.1 AWS operations, safe rejection, cleanup and idempotent stop are documented. |
| R8 — operations/cost | PASS with limitations | M4 operator-driven recovery, M5 monitoring and cost scenarios are recorded; observed Cost Explorer figure is account-wide, not project attribution. |
| T1–T5, T7–T8 | PASS for documented scopes | See individual test records and evidence paths in the integrated matrix. M6 independently reproduced local synthetic T1–T3; AWS tests remain prior-member evidence. |
| T6 — network and IAM tests | PARTIAL for current integration | Historical strict SSH, temporary-listener probes, SG configuration, workload S3 allow and IAM denial are recorded. A timeout alone does not establish a specific filtering layer. |
| Milestone A | PARTIAL | Proposal/architecture exist and student approval statement is recorded; historical pending state and independent sign-off/name confirmation require final package reconciliation. |
| Milestone B | COMPLETE | Local multi-container workflow, cloud evidence and create/retrieve vertical slice exist. |
| Milestone C | PARTIAL | Source, scripts, test/cost evidence and reports exist; unified 5–10 page report, demo plan, rendered AWS as-built diagram and confirmed individual contributions remain. |

The detailed [matrix](member-6/REQUIREMENTS_AND_TEST_MATRIX.md) is authoritative for date, goal, steps, expected and actual behavior, result, evidence location, and whether evidence was reproduced or reused. No AWS work was run during Member 6 Phase 01.
