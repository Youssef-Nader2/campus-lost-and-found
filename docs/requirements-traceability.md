Assignment R1–R8: pp. 3–5; T1–T8: p. 7. The user has confirmed instructor and full-team approval for the project and all assignment-required AWS resources; see the [approval record](member-3/PROJECT_APPROVAL_RECORD.md). Earlier pending-approval statements are historical and superseded. Phase 03 now provides a live UUID-mounted EBS filesystem and synthetic fixture persistence through remount and EC2 stop/start; PostgreSQL/container persistence and snapshot/restore remain incomplete. The page 8 LabInstanceProfile/LabRole alternative is attached, but LabRole is not least privilege and live runtime IAM allow/deny evidence remains pending. Other cloud/system acceptance entries remain pending. M1 supports architecture and integration throughout; final integration owner M6 must confirm the matrix with every lead.


| ID | Lead | Support | Planned implementation / procedure | Expected evidence | Status | Dependencies |
|---|---|---|---|---|---|---|
| R1 | M2 | M4, M1, M6 | Linux EC2, bootstrap and reachable app | AMI/type/region/AZ, endpoint and bootstrap evidence | Pending | lab access, app |
| R2 | M2 | M3, M4, M6 | VPC/subnets/routes/SG, unpublished DB | resource config and allowed/blocked commands | Pending | lab permission checks, app |
| R3 | M3 | M2, M6 | Lab role and permission matrix | policy analysis, allowed/denied output | Pending; LabInstanceProfile attached under course page 8 alternative; live runtime tests incomplete | assigned S3 integration and safe live allowed/denied checks; broad LabRole and unreadable policies documented |
| R4 | M3 | M4, M6 | same-AZ EBS bind mount, snapshot/restore | mount, persistence, restore record | Partial; live UUID mount and synthetic file persisted through remount and EC2 stop/start | PostgreSQL/container persistence and later snapshot/restore evidence |
| R5 | M3 | M1, M4, M6 | private versioned S3, controlled URLs | upload/retrieval, prior version and access evidence | Pending | storage adapter, lab access |
| R6 | M4 | M1, M3, M6 | Dockerfile and two-service Compose | production build, logs, health, recreation, two improvements | Pending; [one local size comparison](../evidence/member-1/phase-05/validation.md) | app, DB and contracts |
| R7 | M5 | M2, M3, M6 | three CLI operations and safe script | commands across two services and script output | M5 evidence recorded; M6 witness pending | live lab session, existing resources |
| R8 | M5 | M2, M3, M4, M6 | monitoring, failure drill, cost and cleanup | health/logs, recovery, estimate, tested cleanup | M5 evidence recorded; reuses M4 recovery evidence; M6 witness pending | deployment, pricing |
| T1 | M6 | M2, M4 | deployed user workflow | endpoint and created/retrieved record | Pending | R1, R6 |
| T2 | M6 | M4, M1 | two services cooperate | status/logs/health and DB interaction | Pending | R6, app |
| T3 | M6 | M3, M4 | recreate container; retrieve data | before/after record or file | Pending; live EBS file survived remount and EC2 stop/start, but no container test | R4, R6 |
| T4 | M6 | M3 | S3 version and controlled access | prior version and protected access output | Pending | R5 |
| T5 | M6 | M3 | snapshot and restore or approved substitute | snapshot/restore verification or approved alternative | Pending; no snapshot/restore performed | R4, permissions and approved recovery plan |
| T6 | M6 | M2, M3 | one allowed/two blocked paths and IAM tests | commands, expected/actual outcomes and IAM evidence | Pending; Phase 02 simulations only | R2, approved R3 path, deployed resources and live IAM/bucket denial evidence |
| T7 | M6 | M5 | run CLI and reusable script | three operations, script outputs | M5 live run recorded; M6 witness pending | R7 |
| T8 | M6 | M5, M4 | diagnose and recover stopped/unhealthy container | failure, logs, recovery and retest | Existing M4 controlled recovery reused; M6 witness pending | R8, deployment |
