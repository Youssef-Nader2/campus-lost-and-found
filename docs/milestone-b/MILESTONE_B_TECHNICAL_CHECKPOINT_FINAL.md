# CSE363 — Cloud Computing Project
## Campus Lost & Found
### Milestone B Technical Checkpoint · Week 13
#### Final self-contained submission copy · 16 December 2026

**Verified AWS application revision:** 72a371c3220e7bacfdc9aca03954f7ebbc84bc1b

### Team roster

| Team member | Student ID |
|---|---:|
| Mohamed Mostafa Awad | 23101594 |
| Marawan Khaled Ahmed | 23101599 |
| Ahmed Yasser Ibrahim | 23101551 |
| Youssef Adel Boshra | 23101513 |
| Mahmoud Mohamed Fathy | 23101475 |
| Youssef Nader Atia | 23101519 |

Roster transcribed from the supplied course/team roster. Individual contribution attribution remains a separate team responsibility.

This report is a self-contained evaluation copy. Architecture, screenshots, sanitized outputs, configurations, and compliance mapping are embedded. No repository hyperlink or separate evidence folder is needed to inspect the PDF.

<!-- page -->
# Contents

| Section | PDF page |
|---|---:|
| 1. Project overview and objectives | 3 |
| 2. AWS architecture and data flows | 4 |
| 3. VPC, routes, and security groups | 5 |
| 4. EC2 configuration and latest deployment | 6 |
| 5. IAM and access restrictions | 7 |
| 6. EBS, PostgreSQL persistence, and recovery | 8 |
| 7. Private S3 and SigV4 photo retrieval | 9 |
| 8. Local multi-container architecture | 10 |
| 9. Dockerfile, Compose, health, and migrations | 11 |
| 10. Local build, migration, and health evidence | 12 |
| 11. Vertical slice — report creation | 13 |
| 12. Vertical slice — search and filtering | 14 |
| 13. Vertical slice — photo retrieval | 15 |
| 14. Admin status update and safeguards | 16 |
| 15. Test commands, outputs, and dates | 17 |
| 16. Latest AWS redeployment — rollback and closeout | 18 |
| 17. Risks, restrictions, and planned extensions | 19 |
| 18. Milestone B compliance matrix | 20 |
| Appendices: configurations, outputs, provenance | 21–29 |

The official Week 13 criteria are mapped on p. 20. The evidence register on p. 29 distinguishes historical local captures, the prior AWS topology, and the latest AWS release.

<!-- page -->
# 1. Project overview and objectives

Campus Lost & Found gives students a single place to report a lost or found item, search existing reports, and view a report with an optional photo. The checkpoint focuses on the cloud-computing workflow: a browser request reaches the application, report metadata is persisted, photos are stored separately, and saved data is returned to a user.

| Objective | Evidence in this report |
|---|---|
| Provide a working local multi-container application | Compose app and PostgreSQL health, Alembic migration exit 0, synthetic report created and read back (pp. 10–13). |
| Demonstrate the first Dockerfile and Compose configuration | Runtime Dockerfile, base Compose, local/AWS overlays and health/network/volume behavior (pp. 10–12, 21–25). |
| Show actual AWS infrastructure and access boundaries | Existing VPC, subnets, route tables, EC2, security group, instance profile, EBS and private S3 (pp. 4–9). |
| Demonstrate a meaningful user workflow | Synthetic create, search/filter, detail/photo retrieval, and admin status verification (pp. 13–16). |
| Identify limits and risks | HTTP-only source-restricted demo, single-AZ design, broad LabRole, operator recovery and stopped final state (p. 19). |

## Scope and data handling

The report uses synthetic UI, report, and photo examples. The latest AWS acceptance retained its generated test fixture for release traceability. Existing project records and photos were preserved; no credentials, private keys, raw AWS identifiers, personal report contents, or usable presigned URLs are included.

Evidence dates are labeled by run. The local checkpoint was recorded 14 December 2026. The latest AWS release and closeout were recorded 16 December 2026. Earlier M1–M6 artifacts are historical evidence and are not presented as if captured during the latest AWS release.

<!-- page -->
# 2. AWS architecture and data flows

The figure is the reconciled Member 6 as-built topology from 1 December 2026. The 16 December release reused the existing resources and verified the same application/data path; it did not create replacement infrastructure.

![Historical as-built AWS topology, with final stopped state](../member-6/aws-as-built.png)

*Figure 1. Historical as-built AWS topology. Final closeout state is EC2 stopped and baseline ingress restored.*

| Flow | Path and boundary |
|---|---|
| Web read/write | Browser → temporary operator-scoped TCP/8080 ingress → Nginx → Compose FastAPI on 127.0.0.1:8000 → PostgreSQL over internal Compose backend network. |
| Photo write/read | App uses EC2 instance profile role for private S3 operations; browser receives only a short-lived SigV4 URL for the requested object. |
| Persistent database | PostgreSQL data directory uses the existing encrypted EBS data volume, mounted by UUID and guarded before Compose starts. |
| Admin action | Operator → strict SSH → loopback-only forward → EC2 127.0.0.1:8001 admin service. Admin remains off public ingress; authentication, Origin and CSRF checks apply. |

<!-- page -->
# 3. VPC, routes, and security groups

This network evidence is from prior live M2/M4–M6 runs and was reused for the December redeployment. No diagram element is represented as newly created during that release.

| Component | Recorded configuration / observed result |
|---|---|
| VPC | Existing custom VPC 10.0.0.0/16; DNS support and hostnames enabled. |
| Public subnet | 10.0.1.0/24 in us-east-1a; existing t3.small EC2 placement. Auto-assign public IPv4 is disabled; guarded startup uses the instance public address. |
| Public route table | VPC local route plus 0.0.0.0/0 through the attached Internet Gateway. |
| Private subnet | 10.0.2.0/24 in the same AZ; private route table has only the VPC-local route. No workload was placed in it in the verified design. |
| Internet Gateway / NAT | Existing IGW attached to the VPC. No NAT gateway, Elastic IP or load balancer was created. |
| Final inbound rules | One saved approved SSH /32 baseline rule. Temporary source-restricted TCP/8080 and SSH rules used for validation were removed at closeout. |
| Blocked public paths | No public ingress on TCP/5432 (PostgreSQL) or TCP/8001 (admin). Guest listeners/bindings and SG reads corroborate isolation; a TCP timeout alone is not proof of filtering. |

**Current closeout evidence (16 Dec):** EC2 stopped; exact SSH-only baseline restored; temporary rules absent; public admin and database ingress count 0. The public website is unavailable until a separately authorized start.

A single public-subnet instance in one AZ is simple and compatible with the Learner Lab. The private subnet is reserved in the network plan but unused; this is not a multi-AZ or high-availability deployment.

<!-- page -->
# 4. EC2 configuration and latest deployment

| Item | Verified value |
|---|---|
| Existing compute | One Amazon Linux 2023 t3.small in us-east-1; existing project instance reused. |
| Runtime | Docker Compose systemd service and Nginx; app container publishes only to EC2 loopback 127.0.0.1:8000; admin only to 127.0.0.1:8001. |
| Release revision | 72a371c3220e7bacfdc9aca03954f7ebbc84bc1b |
| Built image | linux/amd64; runtime image sha256:803640a8c9caad573dc8f7db09f1d4561dcc7d20f5ee1d4598ba1b4bb58701bd |
| Database | PostgreSQL 18.6; Alembic head 20261129_01; migration exit 0. |
| Memory / logs | App memory limit 768 MiB; Docker json-file logs capped at 10 MiB × 3 files per service. |
| Final state | EC2 stopped after live acceptance and cleanup; instance and attached data retained. |

Latest deployment was a release to the existing host, not a new infrastructure build. Source and image archives were transferred using strict SSH host verification and checksums. Existing instance profile, EBS volumes, database, S3 bucket, and protected configuration were retained.

The first activation was rolled back after an assertion incorrectly expected the PostgreSQL container ID to remain constant across Compose recreation for log settings. The previous image/config was restored and health recovered. The retry checked stable PostgreSQL cluster identity, EBS bind source, and unchanged preexisting row count; target revision then passed acceptance. Full rollback and closeout details are on p. 18.

No public address or resource ID is printed. The temporary public IPv4 is session-dependent; the final app is stopped.

<!-- page -->
# 5. IAM and access restrictions

The official course brief (p. 8) pre-approves the Learner Lab alternative: attach the supplied LabInstanceProfile and document its LabRole policy instead of creating an IAM user, role, or policy. The project used that existing course-managed identity; no IAM policies or principals were created or edited.

| Control | Evidence and limitation |
|---|---|
| Instance identity | LabInstanceProfile associated; runtime role observed as LabRole. Application S3 client used the instance-role credential provider. |
| Credential handling | No permanent access key used. Temporary credentials were not copied into the image, repository, report, or browser. |
| Allowed operation | Existing role completed S3 put/get for synthetic test objects and the deployed app obtained short-lived signed reads. |
| Denied / least privilege | A prior read-only iam:GetPolicy request from LabRole returned AccessDenied. LabRole remains broad relative to a production least-privilege policy; course alternative is followed, not represented as least privilege. |
| Admin | Admin service is loopback-bound and reached over strict SSH tunnel only; public /admin returned 404 in latest release. Authentication, Origin validation and signed CSRF token checks remained enabled. |
| Database | PostgreSQL is on the Compose backend network; no host listener or public security-group ingress on 5432. |

No account IDs, ARNs, keys, tokens, passwords, or raw presigned URLs appear in this PDF. Page 16 separates historical local admin screenshot evidence from the latest AWS HTTP/SQL result.

<!-- page -->
# 6. EBS, PostgreSQL persistence, and recovery

| Storage path | Configuration and actual verification |
|---|---|
| Database data | Existing separate encrypted gp3 EBS data volume, 8 GiB, mounted by filesystem UUID under /srv/campus-lf/postgres. Compose bind-mount source is guarded with create_host_path=false; PostgreSQL stores data beneath it. |
| Root volume | Existing separate encrypted gp3 root volume, 8 GiB; not replaced during latest deployment. |
| Persistence | 16 Dec Compose restart retained six preexisting database rows and the resolved synthetic release fixture; direct SQL/website verification and same photo SHA-256 passed. EBS guard and bind mount remained valid. |
| Snapshot recovery | M3 made and retained an encrypted snapshot of the data volume. A temporary same-AZ encrypted gp3 restore was identified by EBS serial, mounted XFS read-only with nouuid/norecovery, and the synthetic fixture checksum matched. Temporary restore volume was detached/deleted after verification. |
| PostgreSQL logical restore | M4 dumped live schema only (zero application rows exported), restored it into isolated temporary databases, inserted one synthetic report, pg_dump/pg_restore cycled that synthetic-only data, then matched 2 tables, 20 constraints, 5 indexes, schema fingerprint and row digest. Temporary databases and tmpfs archives were removed. |

The EBS snapshot check was a sample-file recovery, not a database-consistent snapshot restore. The PostgreSQL test proved schema plus synthetic-row restore only; it did not export or restore real application rows. No live database was reset or overwritten. Saved evidence notes a trailing-CR SSH exit 127 after remote PASS and cleanup had completed.

<!-- page -->
# 7. Private S3 and SigV4 photo retrieval

| Bucket control | Observed result |
|---|---|
| Public access | All four Block Public Access flags enabled; BucketOwnerEnforced ownership; no public bucket policy or ACL added. |
| Versioning / encryption | Versioning enabled; default SSE-S3 encryption. Synthetic current and prior object versions were read back and differed. |
| IAM path | App used instance role (provider iam-role); no static credentials. Prefix-specific IAM isolation is not claimed. |
| Latest app request | 16 Dec AWS browser uploaded synthetic 320 × 220 photo, fetched through a real SigV4 presigned GET. URL expiry 900 seconds; URL itself omitted. |
| Access check | Signed image GET returned 200; anonymous unsigned GET returned 403. After service restart, same image SHA-256 47a6c523e1301905f32ba3c04ac811dc3c16b5860d85947e24367560dfc4168f. |
| Earlier object checks | M3 synthetic versions and host-role S3 put/get succeeded; SSE-S3, versioning and all four public-access blocks verified. |

A presigned URL is a bearer capability. The evidence records status, expiration, dimensions and checksum only; no active URL, query signature, session token, object identifier or personal photo is present.

The S3 bucket and all object versions were retained at closeout. Private S3 remains reachable only through authorized role access or a deliberately short-lived signed object URL.

<!-- page -->
# 8. Local multi-container architecture

| Service | Role / connection |
|---|---|
| db | PostgreSQL 18.6. Health uses pg_isready. Database data is stored in named pgdata volume. In the local admin overlay, DB gets a loopback-only host port for the host-native admin process. |
| migrate | One-shot Alembic upgrade service. Waits for healthy db, connects over backend, exits 0 at revision 20261129_01. |
| app | FastAPI/Jinja2 API and pages; waits for db health and successful migration. Health check requests /health. Runs non-root, read-only filesystem, dropped capabilities, no-new-privileges, bounded tmpfs and process/memory limits. |
| Photos (local) | Named photos volume at /data/photos; local mode is default. App is published to a Windows host loopback port (18080 standard script; 18413 recorded isolated checkpoint). |
| Networks | backend is internal for app/db/migrate. Egress network is attached to app only for outbound dependencies such as AWS S3. PostgreSQL has no normal public host mapping. |

Container lifecycle: PostgreSQL health gates migration; successful migration gates app startup. Local restart policy is unless-stopped for db/app. AWS overlay uses an EBS bind mount and restart policy no, managed by guarded systemd Compose service.

Persistent data is separated from image lifecycle. Stop/restart keeps volumes. The isolated Milestone B checkpoint removed only its unique disposable project resources after copying out test evidence; existing team volumes and credentials were preserved.

<!-- page -->
# 9. Dockerfile, Compose, health, and migration design

The runtime image uses a digest-pinned Python 3.12 slim base and multi-stage dependency install with hash-locked requirements. It creates UID/GID 10001, copies app/migrations/Alembic configuration, and runs Uvicorn as non-root. A test target adds locked development dependencies.

| Compose feature | Implementation evidence |
|---|---|
| Dependency order | db healthy → migrate completes successfully → app starts. |
| Health | pg_isready for DB; app calls local /health. Recorded app health returned HTTP 200 and JSON status ready. |
| Networking | Internal backend network for persistence traffic; app alone joins egress. Local app is loopback-published; DB is not normally published. |
| Volumes | Named pgdata for PostgreSQL; named photos for local uploads. AWS substitutes guarded EBS bind mount for DB path and private S3 for photos. |
| Hardening | Non-root runtime, read-only app/migration filesystems, tmpfs for /tmp, cap_drop ALL, no-new-privileges, process/memory limits, bounded Docker logs. |
| Migration result | Alembic upgrade completed with exit code 0 at 20261129_01 before application health check. |

Full sanitized Dockerfile and relevant Compose YAML are embedded in appendices (pp. 21–25). Credentials are injected through a private environment file or AWS instance role and are not included.

<!-- page -->
# 10. Local build, migration, and health evidence

Actual Windows local checkpoint output captured 14 Dec 2026 from the verified application revision. The evidence run used a disposable project/port and synthetic test data; that stack was removed after evidence collection.

    docker compose @compose up -d --build --wait --wait-timeout 120

    SERVICE   STATUS                         PORTS
    app       Up (healthy)                   127.0.0.1:18413 -> 8000/tcp
    db        Up (healthy)                   no published host port
    migrate   Exited (0)                     Alembic 20261129_01

    GET /health: HTTP 200  {"status":"ready"}
    PostgreSQL query: Synthetic blue keyring ... | lost | Keys | open
    Focused tests: 25 passed in 2.76s
    Cleanup: disposable containers, networks, volumes and image tag removed.

Dependency layers reused the local build cache. The output reports observed exit/health statuses; ordinary Docker progress on stderr was not treated as failure. The query was scoped to a generated synthetic row. Full suites were not repeated for this PDF task.

The exact sanitized transcript is reproduced on p. 26. This local run was independent of AWS and used local storage mode.

<!-- page -->
# 11. Vertical slice — report creation

A student can submit a lost/found report with title, description, category, location, date and optional photo. This is a real application form from an earlier local browser validation; it is a UI capture, not proof that the visible blank form itself was submitted. Adjacent recorded browser/database outputs prove successful synthetic creation.

![Local report creation form](../../evidence/member-1/phase-04/create.png)

*Figure 2. Local synthetic report creation form, captured in Member 1 Phase 04; historical UI evidence.*

    Recorded local workflow, 14 Dec 2026:
    POST synthetic lost report -> 201 Created
    POST synthetic found report -> 201 Created
    POST report with synthetic photo -> 201 Created
    SQL read-back: kind=lost, category=Keys, status=open
    Photo retrieval: HTTP 200 image/png; content hash matched.

The latest AWS workflow also created a synthetic report: browser POST returned 303, detail GET returned 200 after reload, and direct SQL confirmed the saved fixture. Six preexisting rows remained. Screenshot date is distinguished from the later live release record.

<!-- page -->
# 12. Vertical slice — search and filtering

Latest AWS browser acceptance on 16 Dec 2026 searched for a generated synthetic lost-item fixture. A mixed-case category with surrounding spaces matched after normalization; an unrelated category excluded the report. Desktop (1200 px) and mobile (375 px) viewports passed with zero page errors.

![Actual AWS browser result showing synthetic report search and filters](../../evidence/milestone-b/aws-search.png)

*Figure 3. AWS browser capture showing a synthetic report after title search and Lost/category filters. No public address or credential is shown.*

| Search check | Observed result |
|---|---|
| Title match | PASS; one generated synthetic result. |
| Kind filter | Lost selected; matching synthetic row remained. |
| Category normalization | Mixed-case value and surrounding whitespace matched. |
| Unrelated category | Excluded the synthetic report. |
| Responsive browser | 1200 px and 375 px passed; zero page errors. |

<!-- page -->
# 13. Vertical slice — photo retrieval

The AWS detail page rendered the uploaded synthetic photograph through a short-lived signed object request. The saved browser capture is from the 16 Dec release and contains generated test content only.

![Actual AWS detail page and retrieved synthetic photo](../../evidence/milestone-b/aws-detail.png)

*Figure 4. Actual AWS detail page with retrieved synthetic photo; the signed URL is redacted.*

| Verification | Actual result |
|---|---|
| App credential provider | iam-role (instance role) |
| Presign expiry | 900 seconds |
| Signed GET | 200 |
| Unsigned GET | 403 |
| Image decode | 320 × 220 pixels |
| After restart | Same SHA-256: 47a6c523e1301905f32ba3c04ac811dc3c16b5860d85947e24367560dfc4168f |

The full URL and query signature are withheld because anyone holding a presigned URL can use it until it expires.

<!-- page -->
# 14. Admin status update and safeguards

The screenshot below is historical local admin UI evidence from 1 Dec, showing a synthetic report already in Resolved state and the available status control. It is not from the 16 Dec AWS release. Latest AWS admin validation is reported separately from actual HTTP and SQL outcomes.

![Historical local admin page with synthetic Resolved report](../../evidence/member-1/phase-04/admin.png)

*Figure 5. Historical local admin page with synthetic record and Resolved state; tunnel-only access design preserved.*

| Latest AWS admin check, 16 Dec | Result |
|---|---|
| No credentials / wrong password | 401 / 401 |
| Valid credentials | 200 |
| Invalid CSRF token / invalid Origin | 403 / 403 |
| Authorized status change | 303 |
| DB read-back | Synthetic row: lost / Keys / resolved / photo present |
| Public admin route | 404; public TCP/8001 not open |
| Database public path | External TCP/5432 not connectable |

The admin password is not exposed. Authentication, Origin checks and CSRF protections remained enabled.

<!-- page -->
# 15. Test commands, outputs, and dates

| Date / scope | Command or source | Actual result |
|---|---|---|
| 14 Dec 2026 · local checkpoint | docker compose @compose up -d --build --wait --wait-timeout 120; compose ps; GET /health | App/DB healthy; migration exit 0; HTTP 200 ready. |
| 14 Dec 2026 · focused local tests | python -m pytest -q -p no:cacheprovider tests/unit/test_redesign.py tests/unit/test_security_headers.py tests/unit/test_photo_urls.py | 25 passed in 2.76 s. |
| 1 Dec 2026 · integrated M6 local | python -m pytest -q -p no:cacheprovider tests/unit tests/integration | 143 passed, 1 skipped (Windows FIFO unavailable); Ruff and Alembic checks passed. Historical run. |
| 16 Dec 2026 · preflight regression | python -m pytest -q -p no:cacheprovider infra/member-4/test_deploy_consistency.py infra/member-4/test_start_aws_compose.py infra/member-4/test_start_aws_admin.py tests/unit/test_photo_urls.py tests/unit/test_image_boundaries_phase06.py | 30 passed in 3.47 s. Build reused cache. |
| 16 Dec 2026 · live browser | Saved sanitized AWS browser evidence and acceptance report | health 200; create 303; detail 200; search/filter PASS; signed image GET 200 / unsigned 403; admin 404; zero page errors. |
| 16 Dec 2026 · persistence/cleanup | Saved AWS closeout verification | Six preexisting rows retained; resolved fixture and image hash persisted across restart; EC2 stopped; SSH baseline restored; temporary rules/tunnel removed. |

This report reuses saved tests and AWS outputs. No AWS action, app restart, full test suite, or live resource mutation was performed to prepare the PDF. Exact local command transcript is on p. 26 and sanitized AWS browser/acceptance and CLI preflight records are on pp. 27–28.

<!-- page -->
# 16. Latest AWS redeployment — rollback, preservation, cleanup

| Stage | Verified result |
|---|---|
| Preflight | Latest main revision and ancestry verified. One existing EC2, two EBS volumes, one private bucket; saved SSH baseline and retained encrypted snapshot matched. Candidate preflight and dry run were reviewed. |
| Rollback preparation | Previous image, protected config copy and rollback script retained before switching. Existing database, S3 and admin credentials were preserved. |
| First activation | Health came up, then a flawed check required PostgreSQL container ID to be unchanged. Compose recreated it for log settings; release correctly rolled back. Previous image and health restored. |
| Successful retry | Check corrected to compare PostgreSQL cluster identity, EBS bind mount and preexisting row count. Release image/source matched target SHA; migration exit 0; health passed. |
| Acceptance and data | Synthetic report searchable; photo retrieved through real SigV4. Six preexisting PostgreSQL rows remained. Synthetic resolved fixture and photo hash survived normal service restart. |
| Cleanup | Only run-owned temporary ingress removed. Strict SSH tunnel/transfer artifacts removed. Guarded stop restored exact SSH-only baseline; independent read confirmed EC2 stopped. No resources created or deleted. |

**Deployed revision:** 72a371c3220e7bacfdc9aca03954f7ebbc84bc1b. The final live app is stopped, retained, and unavailable until the project team authorizes another lifecycle window.

The latest sanitized browser/acceptance and preflight/cleanup evidence are embedded on pp. 27–28 and summarized by provenance on p. 29.

<!-- page -->
# 17. Remaining risks, restrictions, and planned extensions

| Risk / restriction | Current position and implication |
|---|---|
| HTTP rather than trusted TLS | Latest public demo used source-restricted HTTP on TCP/8080. No domain/certificate configured. Do not expose broadly or treat as production-ready. |
| Learner Lab IAM | Pre-provisioned LabRole is required by course rules but broad, not least privilege. No IAM changes were made. |
| Single instance / one AZ | No high availability or independent failover. The private subnet is unused. Recovery requires an operator. |
| Stopped closeout | EC2 is intentionally stopped and public IP is ephemeral. Website will not respond until separately authorized start and current ingress update. |
| Data recovery scope | Snapshot restore proved synthetic sample-file recovery; database dump/restore covered schema and synthetic-only records, not live user-row recovery. |
| Session / storage costs | EBS, retained snapshot, and versioned S3 objects persist and may incur cost while EC2 is stopped. Cost Explorer data was account-wide, not a project bill. |
| Observability | Basic EC2/guest metrics were sampled historically; no alarms or automatic repair. CloudWatch permissions may be limited. |
| Image findings | Earlier image scan reported nonzero medium/low/unspecified findings; a scan is time-specific and not a clean bill of health for the latest image. |

Bonus extensions (not implemented here): HTTPS/reverse proxy and domain, CI, CloudWatch alarms, infrastructure as code, load testing, automated backups, multi-AZ resilience, or a managed container service. Work remains within course permissions and approved budget; extensions do not replace core requirements.

Human follow-up: verify roster spelling/IDs against the team roster, record actual individual contributions and independent review, and confirm Week 13 presentation/upload procedure. This report does not invent student contributions or instructor sign-off.

<!-- page -->
# 18. Milestone B compliance matrix

Official Week 13 Milestone B criteria are from the supplied CSE363 Cloud Computing Project (Updated), page 6, section 7. User-required report additions are mapped alongside them. PASS applies only to the scope and provenance stated on the cited pages.

| ID | Requirement | Result and exact PDF evidence page(s) |
|---|---|---|
| MB-1 | Present a working local multi-container system | PASS — pp. 10–12 (architecture, health, migration, actual local output). |
| MB-2 | Present the initial Dockerfile and Compose file | PASS — pp. 11–12; complete sanitized files on pp. 21–25. |
| MB-3 | Provide evidence of EC2/VPC setup | PASS, scoped/reused — pp. 4–8, 18, 27–28; topology p. 4; deployment/network/closeout pp. 5–6, 18, 28. |
| MB-4 | Demonstrate a user request reaches the app and data can be created or retrieved | PASS — pp. 12–16 (creation, search/filter, detail/photo, admin); outputs pp. 26–27. |
| MB-5 | Identify remaining access restrictions and technical risks | PASS — pp. 5–9, 16, 18–19. |
| RPT-1 | Course/project/milestone cover and six-member roster with IDs | p. 1; roster supplied in course/team materials, individual attribution requires team confirmation. |
| RPT-2 | Project overview/objectives | p. 3. |
| RPT-3 | Complete AWS architecture and data flows | p. 4. |
| RPT-4 | Local containers, Dockerfile/Compose, health/network/volumes/migrations | pp. 10–12, 21–25. |
| RPT-5 | EC2 configuration and actual deployment evidence | pp. 6, 18, 27–28. |
| RPT-6 | VPC/subnets/routes/IGW/security group evidence | pp. 4–5, 28. |
| RPT-7 | IAM/access restrictions | p. 7. |
| RPT-8 | EBS/PostgreSQL persistence and backup/restore | p. 8; sanitized evidence p. 27. |
| RPT-9 | Private S3/versioning/public access and real SigV4 verification | pp. 9, 15, 27. |
| RPT-10 | Screenshots for report workflow/search/photo/admin | pp. 13–16. Creation screenshot is historical local form; successful submission has actual HTTP/SQL evidence. |
| RPT-11 | Commands, outputs, results, dates | pp. 12, 17, 26–28. |
| RPT-12 | Latest redeployment, rollback, data retention, cleanup | pp. 6, 18, 27–28. |
| RPT-13 | Risks, access limits, planned extensions | pp. 5–9, 19. |
| RPT-14 | Self-contained, no repository hyperlinks, internal page references | Entire PDF; evidence register p. 29. |

Overall Milestone B result: PASS, with historical AWS topology evidence and latest successful AWS redeployment explicitly distinguished. The deployed release is verified, but the instance is intentionally stopped at closeout.

<!-- page -->
# Appendix A. Full sanitized base Compose configuration

## compose.yaml

Verified base file. The private .env is excluded; placeholders remain.

    # Bounded container logs: at most 3 x 10 MiB per service, so a long-running
    # EC2 root volume cannot fill up with Docker's default unbounded json-file logs.
    x-logging: &default-logging
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

    services:
      db:
        image: postgres:18.6-bookworm@sha256:f1ea2a1a4fb7b68d4836be1fdcb8a6466a89b072158bf9d97663600538c294c5
        environment:
          POSTGRES_DB: ${POSTGRES_DB:-campus}
          POSTGRES_USER: ${POSTGRES_USER:-campus}
          POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?Set POSTGRES_PASSWORD in .env}
        volumes:
          - type: volume
            source: pgdata
            target: /var/lib/postgresql
        networks:
          - backend
        healthcheck:
          test: ["CMD-SHELL", "pg_isready -U \"$${POSTGRES_USER}\" -d \"$${POSTGRES_DB}\""]
          interval: 5s
          timeout: 3s
          retries: 12
          start_period: 10s
        restart: "no"
        security_opt:
          - no-new-privileges:true
        stop_grace_period: 45s
        logging: *default-logging

      migrate:
        image: campus-lost-and-found-api:${APP_IMAGE_TAG:-local}
        command: ["python", "-m", "alembic", "upgrade", "head"]
        environment:
          DATABASE_URL: postgresql+psycopg://${POSTGRES_USER:-campus}:${POSTGRES_PASSWORD:?Set POSTGRES_PASSWORD in .env}@db:5432/${POSTGRES_DB:-campus}
        depends_on:
          db:
            condition: service_healthy
        networks:
          - backend
        read_only: true
        tmpfs:
          - /tmp:rw,noexec,nosuid,size=64m
        cap_drop:
          - ALL
        security_opt:
          - no-new-privileges:true
        restart: "no"
        logging: *default-logging

<!-- page -->
# Appendix A. Full sanitized base Compose configuration (continued)

      app:
        image: campus-lost-and-found-api:${APP_IMAGE_TAG:-local}
        build:
          context: .
          dockerfile: Dockerfile
          target: runtime
        environment:
          DATABASE_URL: postgresql+psycopg://${POSTGRES_USER:-campus}:${POSTGRES_PASSWORD:?Set POSTGRES_PASSWORD in .env}@db:5432/${POSTGRES_DB:-campus}
          STORAGE_MODE: ${STORAGE_MODE:-local}
          S3_BUCKET: ${S3_BUCKET:-REPLACE_WHEN_NEEDED}
          AWS_REGION: ${AWS_REGION:-us-east-1}
          LOCAL_STORAGE_DIR: /data/photos
          ADMIN_ENABLED: "false"
          PUBLIC_ORIGIN: ${PUBLIC_ORIGIN:-http://127.0.0.1:18080}
          ADMIN_ORIGIN: ${ADMIN_ORIGIN:-http://127.0.0.1:8001}
          CSRF_SECRET: ${CSRF_SECRET:-}
        depends_on:
          db:
            condition: service_healthy
          migrate:
            condition: service_completed_successfully
        networks:
          - backend
          - egress
        healthcheck:
          test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).read()"]
          interval: 10s
          timeout: 3s
          retries: 6
          start_period: 15s
        read_only: true
        tmpfs:
          - /tmp:rw,noexec,nosuid,size=64m
        cap_drop:
          - ALL
        security_opt:
          - no-new-privileges:true
        # Measured peak with at most 2 concurrent 16 MP decodes: ~510 MiB.
        # The cap keeps a burst of uploads from starving PostgreSQL on a 2 GB host.
        # db is deliberately not capped: its defaults fit, and a tight limit would
        # need shared_buffers/max_connections tuning.
        mem_limit: 768m
        pids_limit: 256
        init: true
        restart: "no"
        logging: *default-logging

    networks:
      backend:
        internal: true
      egress: {}

    volumes:
      pgdata: {}


<!-- page -->
# Appendix A. Local and AWS Compose overlays

## compose.local.yaml

Local loopback web port and persistent local photo volume.

    services:
      db:
        restart: unless-stopped

      app:
        ports:
          - "127.0.0.1:${APP_PORT:-18080}:8000"
        volumes:
          - type: volume
            source: photos
            target: /data/photos
        restart: unless-stopped

    volumes:
      photos: {}

## compose.aws.yaml

Existing EBS path, loopback app binding, private S3 configuration.

    services:
      db:
        user: "999:999"
        volumes:
          - type: bind
            source: /srv/campus-lf/postgres/postgres
            target: /var/lib/postgresql
            bind:
              create_host_path: false
        restart: "no"

      app:
        environment:
          STORAGE_MODE: s3
          S3_BUCKET: ${S3_BUCKET:?Set S3_BUCKET to the existing private project bucket}
          AWS_REGION: ${AWS_REGION:-us-east-1}
          PUBLIC_ORIGIN: ${PUBLIC_ORIGIN:?Set PUBLIC_ORIGIN to the approved application origin}
        networks:
          backend: {}
          egress:
            ipv4_address: 172.30.240.10
        ports:
          - "127.0.0.1:8000:8000"
        restart: "no"

    networks:
      egress:
        ipam:
          config:
            - subnet: 172.30.240.0/24


<!-- page -->
# Appendix A. Admin and test Compose overlays

## compose.local-admin.yaml

Optional loopback-only database route for the host-native local admin service.

    services:
      db:
        ports:
          - "127.0.0.1:${ADMIN_DB_PORT:-15432}:5432"
        networks:
          - backend
          - local_admin

    networks:
      local_admin:
        driver: bridge
        # Give Windows a loopback-only published DB path without granting container egress.
        driver_opts:
          com.docker.network.bridge.enable_ip_masquerade: "false"

## compose.test.yaml

Isolated test target; no production database configuration.

    services:
      test:
        image: campus-lost-and-found-tests:${APP_IMAGE_TAG:-local}
        build:
          context: .
          dockerfile: Dockerfile
          target: test
        command: ["pytest", "-q", "-p", "no:cacheprovider", "tests/unit", "tests/integration"]
        environment:
          TEST_DATABASE_URL: postgresql+psycopg://${POSTGRES_USER:-campus}:${POSTGRES_PASSWORD:?Set POSTGRES_PASSWORD in .env}@127.0.0.1:5432/campus_phase02_test
          TEST_DATABASE_CLUSTER_ID: ${TEST_DATABASE_CLUSTER_ID:?Set TEST_DATABASE_CLUSTER_ID for the disposable test cluster}
          ALLOW_TEST_DATABASE_DESTRUCTION: "1"
        depends_on:
          db:
            condition: service_healthy
        network_mode: service:db
        read_only: true
        tmpfs:
          - /tmp:rw,noexec,nosuid,size=128m
        cap_drop:
          - ALL
        security_opt:
          - no-new-privileges:true


<!-- page -->
# Appendix B. Complete Dockerfile

## Dockerfile

Full verified Dockerfile; base is digest-pinned and runtime runs as UID/GID 10001.

    FROM python:3.12.16-slim-trixie@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS dependencies

    ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
        PIP_NO_CACHE_DIR=1

    WORKDIR /build
    COPY requirements.lock ./requirements.lock
    RUN python -m pip install --prefix=/install --require-hashes -r requirements.lock

    FROM python:3.12.16-slim-trixie@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS runtime

    # MALLOC_*: return freed image buffers to the OS. With glibc defaults, decoding
    # 16 MP photos across many worker threads kept growing (measured 1644 MiB after
    # 20 decodes); with these settings the peak stayed near 510 MiB.
    ENV PYTHONDONTWRITEBYTECODE=1 \
        PYTHONUNBUFFERED=1 \
        PIP_DISABLE_PIP_VERSION_CHECK=1 \
        PIP_NO_CACHE_DIR=1 \
        PYTHONPATH=/app \
        LOCAL_STORAGE_DIR=/data/photos \
        MALLOC_ARENA_MAX=2 \
        MALLOC_MMAP_THRESHOLD_=1048576

    WORKDIR /app
    COPY --from=dependencies /install/ /usr/local/
    RUN groupadd --gid 10001 campus \
        && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin campus \
        && install -d --owner 10001 --group 10001 --mode 0750 /data/photos
    COPY --chown=10001:10001 app/ /app/app/
    COPY --chown=10001:10001 migrations/ /app/migrations/
    COPY --chown=10001:10001 alembic.ini /app/alembic.ini

    USER 10001:10001
    EXPOSE 8000
    CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers"]

    FROM runtime AS test
    USER root
    COPY requirements-dev.lock /tmp/requirements-dev.lock
    RUN python -m pip install --require-hashes -r /tmp/requirements-dev.lock
    COPY --chown=10001:10001 tests/ /app/tests/
    USER 10001:10001
    CMD ["pytest", "-q", "-p", "no:cacheprovider", "tests/unit", "tests/integration"]


<!-- page -->
# Appendix C. Local checkpoint transcript

## Sanitized actual output, 14 December 2026

Recorded local Compose, migration, health, SQL, focused test and cleanup results.

    Milestone B local checkpoint | 2026-12-14 | 72a371c3220e7bacfdc9aca03954f7ebbc84bc1b

    Build: docker compose @compose up -d --build --wait --wait-timeout 120
    Dependency layers reused build cache. App and migration source copied from the checked revision.

    docker compose @compose ps -a
    SERVICE   STATUS                          PORTS
    app       Up About a minute (healthy)     127.0.0.1:18413->8000/tcp
    db        Up About a minute (healthy)     5432/tcp
    migrate   Exited (0) About a minute ago

    Migration exit code: 0
    docker compose @compose logs --tail=15 migrate
    migrate-1  | INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
    migrate-1  | INFO  [alembic.runtime.migration] Will assume transactional DDL.
    migrate-1  | INFO  [alembic.runtime.migration] Running upgrade  -> 20261129_01, Create report metadata.

    GET /health: HTTP 200 {"status":"ready"}
    Backend network internal: true

    docker compose @compose exec -T db psql -U campus -d campus -Atc "SELECT title, kind, category, status FROM reports WHERE title = 'Synthetic blue keyring MB-64f94a97';"
    Synthetic blue keyring MB-64f94a97|lost|Keys|open

    python evidence/milestone-b/browser_workflow.py
    PASS (see browser-workflow.json and screenshots)

    python -m pytest -q -p no:cacheprovider tests/unit/test_redesign.py tests/unit/test_security_headers.py tests/unit/test_photo_urls.py
    25 passed in 2.76s

    Cleanup: project containers, networks, disposable volumes and temporary image tag removed.


<!-- page -->
# Appendix D. Latest AWS live acceptance evidence

## Sanitized browser result JSON, 16 December 2026

Actual saved results; no active URL, account ID, or credential.

    {
      "health": 200,
      "create": 303,
      "detail": 200,
      "browser_photo": true,
      "sigv4": true,
      "expires_seconds": 900,
      "signed_image": 200,
      "unsigned_image": 403,
      "image_sha256": "47a6c523e1301905f32ba3c04ac811dc3c16b5860d85947e24367560dfc4168f",
      "image_dimensions": [
        320,
        220
      ],
      "desktop_mobile": "PASS",
      "search": "PASS",
      "public_admin": 404,
      "page_errors": 0
    }

## Recorded live acceptance outcomes

| Check | Actual saved result |
|---|---|
| Health and report flow | Health 200 ready; create POST 303; detail GET 200 after reload. |
| Search and filtering | Synthetic title/category match; unrelated category excluded; desktop/mobile PASS; zero page errors. |
| Private S3 SigV4 | iam-role provider; URL expiry 900 seconds; signed GET 200; unsigned GET 403; image 320 × 220. |
| Admin status and protections | Tunnel responses: 401, 401, 200, 403, 403, 303; public admin 404. SQL confirmed synthetic record resolved. |
| Persistence | Six preexisting rows retained; fixture and photo SHA-256 matched after restart. |
| Cleanup | Temporary rules and tunnel removed; SSH baseline restored; EC2 independently confirmed stopped. |

<!-- page -->
# Appendix E. AWS preflight and cleanup record

Sanitized saved preflight evidence from the latest AWS release. These are the exact recorded command lines and result narrative; raw AWS CLI stdout/JSON was not preserved in the release journal, so no terminal output is reconstructed or presented as raw CLI output.

    # AWS release preflight evidence

    ## Commands and results

    git fetch origin --quiet
    git log -1 origin/main --format='%H %s'
    git merge-base --is-ancestor 1ffb4a2b4a13fdf87bf84f1937f1cb4354536b87 origin/main
    git merge-base --is-ancestor 72a371c3220e7bacfdc9aca03954f7ebbc84bc1b origin/main
    .\scripts\check-aws.ps1
    .\scripts\start-aws.ps1 -WhatIf

    Both ancestry checks exited 0. The read-only check passed under role `voclabs`, with one EC2 instance, two EBS volumes and one bucket visible. Exact project EC2, encrypted data volume, encrypted snapshot and S3 controls matched. The S3 bucket had versioning enabled and all four public-access blocks enabled.

    The guarded dry run exited 1 and reported: “A prior private AWS run record exists. Run stop-aws.ps1 and verify cleanup before starting again. No AWS writes were issued.”

    Independent read-only `ec2 describe-instances` and `ec2 describe-security-group-rules` checks used the project selectors from the private manifest. They showed a running instance, one saved SSH baseline rule and exactly two rules recorded by the earlier run (TCP/22 and TCP/8080). Neither temporary rule nor the baseline rule matched the workstation's current source. The trusted host-key alias exists locally. The saved run's address differs from the current instance address. No raw address or private identifiers are retained here.

    python -m pytest -q -p no:cacheprovider infra/member-4/test_deploy_consistency.py infra/member-4/test_start_aws_compose.py infra/member-4/test_start_aws_admin.py tests/unit/test_photo_urls.py tests/unit/test_image_boundaries_phase06.py
    docker build --platform linux/amd64 --target runtime --label org.opencontainers.image.revision=72a371c3220e7bacfdc9aca03954f7ebbc84bc1b -t campus-lost-and-found-api:aws-release-72a371c .

    Pytest reported `30 passed in 3.47s`. The Docker build reused cached layers. Docker inspection verified the revision label and `linux/amd64`. The image stayed local.

**Final closeout:** EC2 stopped; saved SSH-only ingress restored; temporary rules and tunnel removed; encrypted volumes, snapshot, S3 bucket, and existing data retained. The guarded workflow and an independent read both confirmed the stopped state. No AWS resources were created or deleted.

<!-- page -->
# Appendix F. Evidence register, provenance, limitations

| Embedded evidence | Origin/date | Use and qualification |
|---|---|---|
| Figure 1 AWS topology | M6 as-built diagram, 1 Dec 2026 | Historical reconciled VPC/EC2 design. Latest release reused existing infrastructure. |
| Figure 2 creation form | M1 local browser validation, 1 Dec 2026 | Actual local UI form; successful create and resulting AWS record are shown by separate HTTP/SQL and search/detail evidence. |
| Figure 3 search/filter | Latest AWS browser, 16 Dec 2026 | Actual synthetic result and live filter behavior. |
| Figure 4 photo detail | Latest AWS browser, 16 Dec 2026 | Actual synthetic S3 photo; signed URL redacted. |
| Figure 5 admin | M1 local admin validation, 1 Dec 2026 | Historical local UI, not AWS. Latest AWS change has HTTP/SQL evidence. |
| Local transcript | Milestone B checkpoint, 14 Dec 2026 | Compose status, migration, health, synthetic SQL and focused tests. |
| AWS result/report | Latest release, 16 Dec 2026 | Live health, S3, admin, rollback, persistence and cleanup. |
| Schema/backup | M4 closeout, 1 Dec 2026 | Schema-only live dump and synthetic-only restore; no live row restore. |
| Official rubric | CSE363 assignment pp. 6 and 8 | Milestone B criteria and LabRole alternative cited in report. |

Unavailable/not claimed: latest AWS console screenshot of the admin transition. The AWS result is evidenced by actual HTTP outcomes and database status read-back. No secret-bearing output, live presigned URL, production user data, or external repository hyperlink is embedded. The architecture figure is a prior dated capture paired with the later release evidence.

Report ends. The PDF includes cover, contents, 18 report sections and appendices; 29 pages total.
