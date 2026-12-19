> Superseded historical checkpoint draft. Use MILESTONE_B_TECHNICAL_CHECKPOINT_FINAL.md and MILESTONE_B_TECHNICAL_CHECKPOINT_FINAL.pdf for the final report, updated with the 16 December AWS redeployment.

# Campus Lost & Found
CSE363 Cloud Computing | Milestone B | Week 13 | 14 December 2026

## 1. Local multi-container system
Students need one place to post and find lost or found campus items. The checkpoint follows a browser request through the FastAPI application to PostgreSQL, then retrieves the saved report and photo.

Repository: https://github.com/Youssef-Nader2/campus-lost-and-found
Verified application revision: 72a371c3220e7bacfdc9aca03954f7ebbc84bc1b

- App: FastAPI serves Jinja2 pages and a report API. The Dockerfile builds a pinned Python runtime and runs as a non-root user. Local Compose exposes the app at 127.0.0.1:18413 for this run.
- PostgreSQL: the app and migration service connect over the internal backend network. The database has a named persistent volume and no host port. A second named volume holds local photos.
- Migration: a one-shot container runs Alembic after PostgreSQL becomes healthy. Compose starts the app after migration succeeds.

```
docker compose @compose up -d --build --wait --wait-timeout 120
app      healthy     127.0.0.1:18413 -> 8000/tcp
db       healthy     no published port
migrate  exited 0    Alembic revision 20261129_01
GET /health          HTTP 200 {"status":"ready"}
```

The build reused cached dependency layers and copied source from the verified revision. Commands and raw service output are in [local-checkpoint.txt](../../evidence/milestone-b/local-checkpoint.txt). Build definitions: [Dockerfile](../../Dockerfile), [compose.yaml](../../compose.yaml), [compose.local.yaml](../../compose.local.yaml).

## Team roster
Mohamed Mostafa Awad (23101594), Marawan Khaled Ahmed (23101599), Ahmed Yasser Ibrahim (23101551), Youssef Adel Boshra (23101513), Mahmoud Mohamed Fathy (23101475), Youssef Nader Atia (23101519). Roster supplied by the student.

<!-- page -->
## 2. Vertical slice | PASS
Expected: a browser user can create a report and find it by title and category. Actual: Edge submitted synthetic report MB-64f94a97 (HTTP 303), loaded the detail and image after reload (HTTP 200), and found the report with a mixed-case, space-padded category. An unrelated category excluded it. A direct PostgreSQL query returned the same lost, Keys, open row. Public /admin returned 404. Admin login was outside this run.

![Home page with a matching report after search and category filtering](../../evidence/milestone-b/home-search.png)

![Report detail after reload, showing the generated synthetic photo](../../evidence/milestone-b/report-detail.png)

Edge recorded zero page errors. Current focused tests: 25 passed for redesign, security headers and photo URLs. Historical PR #7 verification at the same application tree: 209 passed, one Windows FIFO skip, no PostgreSQL test skips. See [browser workflow output](../../evidence/milestone-b/browser-workflow.json), [workflow runner](../../evidence/milestone-b/browser_workflow.py), and [merged PR #7](https://github.com/Youssef-Nader2/campus-lost-and-found/pull/7).

<!-- page -->
## 3. EC2 and VPC | Recorded setup evidence
29–30 November 2026 (Member 2): the lab described a custom VPC in us-east-1, public and private subnets in one AZ, an attached internet gateway and distinct route tables. The public subnet had a default route through the internet gateway. The private subnet had only the VPC-local route. The Amazon Linux 2023 t3.small used the public subnet. Baseline ingress was operator-scoped SSH.

1 December 2026 (Members 4–6): Member 4 deployed source revision 4da2c20. Compose, PostgreSQL, Nginx and the encrypted EBS data mount passed deployment checks. Member 5 verified the guarded start/stop path. Member 6 subsequently recorded EC2 system/instance checks passing and operator-scoped HTTP 8080 returning 200 with status ready. The closeout read confirmed the instance stopped and SSH-only ingress restored.

![Member 6 as-built architecture diagram, paired with dated validation records below](../member-6/aws-as-built.png)

- [M2 network as built](../member-2/network-as-built.md) and [EC2 as built](../member-2/ec2-as-built.md)
- [M4 deployment and source revision](../member-4/PHASE_02_REPORT.md)
- [M5 sanitized operations validation](../../evidence/member-5/phase-02/live-validation.json)
- [M6 sanitized cloud validation](../../evidence/member-6/phase-02/live-validation.json)

The diagram describes the recorded deployment. This checkpoint used existing AWS evidence. The current local revision and the previously deployed cloud revision differ.

<!-- page -->
## 4. Requirements, access and remaining risks
Official assignment: CSE363 Cloud Computing Project (Updated), page 6, section 7, Week 13 technical checkpoint.

| Required element | Status | Evidence and date |
| --- | --- | --- |
| Working local multi-container system | PASS | Healthy app and PostgreSQL, migration exit 0, 14 Dec. |
| Initial Dockerfile and Compose file | PASS | Dockerfile, compose.yaml, compose.local.yaml at the verified revision, 14 Dec. |
| EC2 and VPC setup | PASS, historical | M2 as-built records, 29–30 Nov. M4–M6 live records, 1 Dec. |
| Working vertical slice | PASS | Browser create/retrieve/photo and SQL row, 14 Dec. |
| Access restrictions and technical risks | PASS | Recorded controls and remaining risks below, reviewed 14 Dec. |

- AWS access: temporary HTTP 8080 was operator-scoped. Admin listened on EC2 loopback via strict SSH forwarding. PostgreSQL had no public port. Public HTTP lacks trusted TLS. Use synthetic data for that demo.
- Lab constraints: short sessions and ephemeral public IPv4 require the operator to refresh the lab session and reconnect. The course-provided LabRole is broader than a production least-privilege role.
- Reliability: one instance and one AZ. Recovery requires an operator. An existing snapshot and prior backup/restore evidence support recovery; they do not provide automatic failover.
- Known UI limitation: the JavaScript filter hint is hidden while referenced by aria-describedby. Prior image scan findings apply to the previously scanned image only.
- Latest release: source revision 72a371c3220e7bacfdc9aca03954f7ebbc84bc1b passed AWS acceptance, including real S3 SigV4 verification, on 16 December 2026. See the final self-contained report. Optional work includes domain/HTTPS, CI, load testing, automated backups, and CloudWatch alarms.

All five checkpoint elements are evidenced. See [demo steps](DEMO_STEPS.md) and the [checkpoint report](MILESTONE_B_REPORT.md). Confirm Week 13 presentation or upload instructions in the actual course announcement.
