# Member 6 — Six-speaker demonstration plan

**Target duration:** 14 minutes (within the required 12–15 minutes). **Audience:** CSE363 instructor and reviewers. **Data:** synthetic reports and photos only. **Environment:** the existing EC2 deployment when the Learner Lab session is active; a local Compose fallback is available but does not replace the EC2 demonstration requirement.

## Timed run sheet

| Time | Speaker | Segment and actions | Evidence / transition |
|---|---|---|---|
| 0:00–2:00 | M1 — problem and architecture | Explain how a student submits a lost/found report, searches and views a report/photo; state the scope and synthetic-data boundary. Show the architecture overview and distinction between the AWS deployment and local fallback. | Requirements matrix R1/R6; as-built diagram. Introduce the browser workflow. |
| 2:00–4:00 | M2 — VPC, EC2 and network controls | Show the custom VPC, public and empty private subnet, routes and IGW. Explain operator-only SSH, temporary operator-only HTTP:8080 during the demonstration, and why there is no public 5432 or 8001 rule and no NAT gateway. | T6 live result and guest binding evidence. If presenting current state after cleanup, state that EC2 is stopped; do not imply the old public address still works. |
| 4:00–6:00 | M3 — identity, photos and storage | Describe `LabInstanceProfile`/`LabRole`, IMDSv2, the app role's private S3 path, versioning and public-access controls. Acknowledge that the course-provided LabRole is broad and not least privilege. | M3/M4 reports and sanitized S3 evidence. Do not display credentials, bucket identifiers, raw object keys or actual photos. |
| 6:00–8:00 | M4 — Docker deployment and application | Open the website during the authorized run. Create one synthetic lost or found item, search it, open its detail and retrieve its generated photo. Explain migration, app and database health checks and the loopback-only app mapping. | M4 live report; M6 T1/T2 local synthetic results. No real reports or photos. |
| 8:00–10:00 | M5 — administration and safe operations | Open the admin page over the strict SSH local tunnel; demonstrate an authorized synthetic status transition only if the approved admin password is available privately. Show the guarded check/start/stop workflow and the source-scoped port rules. Never show the password or terminal contents containing it. | M4 auth/CSRF evidence, M5 scripts, M6 tunnel result. If credentials are unavailable, show the prior sanitized test record and explain the 401 authentication challenge observed in M6. |
| 10:00–12:00 | M6 — persistence, backup and recovery | Explain UUID-based encrypted EBS mount protection for PostgreSQL, S3 photo persistence, the synthetic-only `pg_dump`/`pg_restore` verification in an isolated database and the separate sample-file snapshot restore. Explain the difference between these tests and a full live-data backup. | M3 EBS/snapshot reports and M4 PostgreSQL restore evidence. |
| 12:00–14:00 | M6 — evidence, cost, limits and close | Show the test matrix and current sanitized cleanup evidence. Summarize the measured image-size comparison, remaining scan findings, account-wide (not project-attributed) Cost Explorer observation, HTTP/TLS limit and operator-driven recovery. Close the tunnel and run guarded cleanup. | T1–T8 matrix; M5 cost report; stop-state and ingress verification. Invite questions. |

## Pre-demo checklist

- [ ] Instructor/team approval and the six presenters' actual names are recorded by the team; do not present the student's approval statement as an independently audited sign-off.
- [ ] Learner Lab status is **Active** and the dashboard shows enough remaining time and credit for the complete demo plus cleanup reserve. Stop before session expiration.
- [ ] Refresh the existing `campus-lab` credentials using the official lab method. Run `scripts/check-aws.ps1`; confirm only the expected role and sanitized project inventory. Never display credential or identity payloads.
- [ ] Verify the private manifest and existing strict-SSH key/known-hosts files are present outside Git and have restrictive ACLs. Do not regenerate host-key trust from the network.
- [ ] Confirm the exact existing instance, profile, volume, snapshot, bucket and network using the guarded workflow. Do not create or replace resources.
- [ ] Confirm the current operator public source `/32` through an approved method. Let `start-aws.ps1` add only run-owned source-restricted rules; never widen or spoof a source.
- [ ] Start the existing application with `scripts/start-aws.ps1 -StartAdmin`; confirm system/instance health and external HTTP `/health` before opening the workflow.
- [ ] Establish the strict-SSH tunnel to `127.0.0.1:18001`; confirm admin stays on EC2 loopback and public 8001/5432 remain closed. Keep the admin password private.
- [ ] Prepare synthetic-only report/photo fixtures. Verify the chosen test items are synthetic; do not expose retained student submissions or S3 photos.
- [ ] Keep the [M6 Phase 02 report](PHASE_02_REPORT.md), [test matrix](REQUIREMENTS_AND_TEST_MATRIX.md), and [rendered diagram](aws-as-built.png) available locally.

## Local contingency

If Learner Lab credentials, session time, host health or restricted network access fail, stop the live attempt and record the exact sanitized blocker. Demonstrate the isolated local app at `http://127.0.0.1:18080/` using `scripts/start-local.ps1`; its admin panel is at `http://127.0.0.1:8001/admin`. Local data is synthetic and stored in project-owned volumes. Explain that the local fallback does not replace the requested EC2 demonstration. Preserve local volumes when stopping.

## Post-demo shutdown

1. Stop any presentation workflow and close the SSH tunnel with Ctrl+C.
2. Run `scripts/stop-aws.ps1 -Confirm:$false`. If the instance was already running before this guarded run, only stop it when the owner has authorized that specific stop, using `-StopPreexistingInstance`.
3. Independently confirm EC2 is stopped, the exact saved single SSH `/32` ingress remains, temporary ingress is absent, tunnel port 18001 is closed, and the existing encrypted EBS, snapshot, IAM profile and private versioned S3 controls remain.
4. Do not terminate the instance, delete EBS/snapshots, purge S3 object versions, or erase local project volumes as part of this demo.

## Oral-defense prompts

- Why use one EC2 host with Compose instead of Fargate, and what availability/operations trade-offs follow?
- What makes the subnet public, and why is the private subnet isolated even though both are in the same VPC and Availability Zone?
- Which boundary prevents PostgreSQL and admin access from the internet? What does a TCP timeout prove, and what does it not prove?
- Why attach an instance profile instead of storing long-lived AWS keys in `.env`? What limitation remains with the broad course LabRole?
- Why keep PostgreSQL on a separate encrypted EBS filesystem and photos in versioned private S3? What does the sample snapshot restore actually test?
- How do the UUID mount guard, health check, migration service and guarded systemd workflow prevent unsafe startup or reveal failure?
- Why is the app's AWS endpoint a restricted HTTP course demo rather than production-ready HTTPS?
- What do the 80.73% M1 slim-image result and the later M4 +11.84% comparison measure? Why is the later growth not reported as an improvement, and which scan findings remain?
- Which costs remain while EC2 is stopped, and why is the observed Cost Explorer amount not a project invoice?
- Which tasks still need human completion before final course submission?
