# Requirements and test traceability

Assignment R1–R8: pp. 3–5; T1–T8: p. 7. Lead/support assignments are proposed; all cloud/system acceptance entries remain **Pending**, not passed. Phase 04 provides locally tested UI, API, DB and photo workflows, partial groundwork for R4/R5/R6 and future T1/T2/T3/T6; it does not satisfy EBS persistence, S3, Compose or cloud/system tests. Phase 05 adds [local image comparison and research](research-summary.md), partial input to R6 only; production improvements and all cloud/system evidence remain pending. Phase 06 adds [local recovery and security evidence](../evidence/member-1/phase-06/validation.md); no cloud/system test status changes. Phase 07 adds [local validation](../evidence/member-1/phase-07/validation.md), proposal and handoffs only. Member 3 Phase 02 adds a partial IAM policy review and simulator evidence; R3 and T6 remain pending because LabRole is broader than the runtime design, three policy reads were denied, no profile was attached, and no live allowed/denied calls were made. No row below has cloud acceptance evidence; each expected-evidence cell is its acceptance criterion, and the dependency column lists unresolved prerequisites. Expected cloud evidence describes future artifacts, not existing proof. M1 supports architecture and integration throughout; final integration owner M6 must confirm the matrix with every lead.

| ID | Lead | Support | Planned implementation / procedure | Expected evidence | Status | Dependencies |
|---|---|---|---|---|---|---|
| R1 | M2 | M4, M1, M6 | Linux EC2, bootstrap and reachable app | AMI/type/region/AZ, endpoint and bootstrap evidence | Pending | approval, lab access, app |
| R2 | M2 | M3, M4, M6 | VPC/subnets/routes/SG, unpublished DB | resource config and allowed/blocked commands | Pending | approval, lab permissions |
| R3 | M3 | M2, M6 | Lab role and permission matrix | policy analysis, allowed/denied output | Pending; Phase 02 review partial | approved least-privilege role/profile, complete policy reads, live allowed/denied checks |
| R4 | M3 | M4, M6 | same-AZ EBS bind mount, snapshot/restore | mount, persistence, restore record | Pending | EC2, storage access |
| R5 | M3 | M1, M4, M6 | private versioned S3, controlled URLs | upload/retrieval, prior version and access evidence | Pending | storage adapter, lab access |
| R6 | M4 | M1, M3, M6 | Dockerfile and two-service Compose | production build, logs, health, recreation, two improvements | Pending; [one local size comparison](../evidence/member-1/phase-05/validation.md) | app, DB and contracts |
| R7 | M5 | M2, M3, M6 | three CLI operations and safe script | commands across two services and script output | Pending | lab access, resources |
| R8 | M5 | M2, M3, M4, M6 | monitoring, failure drill, cost and cleanup | health/logs, recovery, estimate, tested cleanup | Pending | deployment, pricing, approval |
| T1 | M6 | M2, M4 | deployed user workflow | endpoint and created/retrieved record | Pending | R1, R6 |
| T2 | M6 | M4, M1 | two services cooperate | status/logs/health and DB interaction | Pending | R6, app |
| T3 | M6 | M3, M4 | recreate container; retrieve data | before/after record or file | Pending | R4, R6 |
| T4 | M6 | M3 | S3 version and controlled access | prior version and protected access output | Pending | R5 |
| T5 | M6 | M3 | snapshot and restore or approved substitute | snapshot/restore verification or approved alternative | Pending | R4, permissions |
| T6 | M6 | M2, M3 | one allowed/two blocked paths and IAM tests | commands, expected/actual outcomes and IAM evidence | Pending; Phase 02 simulations only | R2, approved R3 path, deployed resources and live IAM/bucket denial evidence |
| T7 | M6 | M5 | run CLI and reusable script | three operations, script outputs | Pending | R7 |
| T8 | M6 | M5, M4 | diagnose and recover stopped/unhealthy container | failure, logs, recovery and retest | Pending | R8, deployment |
