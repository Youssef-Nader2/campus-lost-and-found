# CSE363 Cloud Computing
## Campus Lost & Found
### Milestone B · Week 13 technical checkpoint
#### Evidence through 16 December 2026

## Project overview

Campus Lost & Found lets students publish a lost or found item, search the campus board, and retrieve a report and its optional photo. A browser request reaches FastAPI, which persists report details in PostgreSQL. Photos use a Docker volume locally and private Amazon S3 on AWS.

## Team roster

| Team member | Student ID |
|---|---|
| Mohamed Mostafa Awad | 23101594 |
| Marawan Khaled Ahmed | 23101599 |
| Ahmed Yasser Ibrahim | 23101551 |
| Youssef Adel Boshra | 23101513 |
| Mahmoud Mohamed Fathy | 23101475 |
| Youssef Nader Atia | 23101519 |

## Checkpoint scope

The Week 13 checkpoint covers a working local stack, its container definitions, EC2 and VPC setup, a small create-and-retrieve workflow, and the restrictions and risks that remain. The assessment checklist on page 6 follows the official CSE363 assignment, page 6, section 7.

| Evidence window | What was verified |
|---|---|
| 29 November and 1 December | AWS network setup and live EC2 topology |
| 14 December | Local Compose startup and synthetic SQL read-back |
| 16 December | AWS redeployment and live browser acceptance |

<!-- page -->
# 2. Working local multi-container system

**14 December 2026 · Windows PowerShell and Docker Compose**

FastAPI and PostgreSQL run as separate containers. Compose waits for PostgreSQL to become healthy before running the one-shot Alembic migration. FastAPI starts after migration succeeds. The browser reaches the app through a Windows loopback port. The database has no published host port in this run.

## Recorded Docker status and migration

Selected lines from the saved local transcript. The command used base Compose and the local overlay with a disposable project name and loopback port 18413.

    docker compose @compose up -d --build --wait --wait-timeout 120
    docker compose @compose ps -a
    SERVICE   STATUS                          PORTS
    app       Up About a minute (healthy)     127.0.0.1:18413->8000/tcp
    db        Up About a minute (healthy)     5432/tcp
    migrate   Exited (0) About a minute ago

    Migration exit code: 0
    docker compose @compose logs --tail=15 migrate
    migrate-1  | INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
    migrate-1  | INFO  [alembic.runtime.migration] Running upgrade  -> 20261129_01, Create report metadata.

## Recorded health and network checks

    GET /health: HTTP 200 {"status":"ready"}
    Backend network internal: true

| Component | Local configuration |
|---|---|
| App | FastAPI listens on container TCP/8000. The host publishes that port to loopback. |
| Database and migrations | App and migration connect to PostgreSQL by the Compose service name db on the internal backend network. |
| Data | Named pgdata volume holds PostgreSQL data. Named photos volume holds local uploads. Both are separate from the application image. |

Docker reused cached dependency layers and copied the verified app and migration source into the image. The saved focused run reported **25 passed in 2.76s**. The disposable checkpoint resources were removed after evidence collection.

<!-- page -->
# 3. Initial Dockerfile and essential Compose

Selected lines from the verified files. Ellipses mark omitted setup, hardening, and image digests. Passwords and runtime environment values stayed private.

## Dockerfile · build and runtime

    FROM python:3.12.16-slim-trixie AS dependencies
    WORKDIR /build
    COPY requirements.lock ./requirements.lock
    RUN python -m pip install --prefix=/install --require-hashes -r requirements.lock

    FROM python:3.12.16-slim-trixie AS runtime
    WORKDIR /app
    COPY --from=dependencies /install/ /usr/local/
    # ... create runtime user and photo directory
    COPY --chown=10001:10001 app/ /app/app/
    COPY --chown=10001:10001 migrations/ /app/migrations/
    COPY --chown=10001:10001 alembic.ini /app/alembic.ini
    USER 10001:10001
    EXPOSE 8000
    CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers"]

## compose.yaml · service ordering and network

    services:
      db:
        image: postgres:18.6-bookworm
        # ... environment variables and pg_isready health check
        volumes:
          - type: volume
            source: pgdata
            target: /var/lib/postgresql
        networks: [backend]

      migrate:
        image: campus-lost-and-found-api:${APP_IMAGE_TAG:-local}
        command: ["python", "-m", "alembic", "upgrade", "head"]
        depends_on:
          db:
            condition: service_healthy
        networks: [backend]

      app:
        image: campus-lost-and-found-api:${APP_IMAGE_TAG:-local}
        build:
          context: .
          dockerfile: Dockerfile
          target: runtime
        depends_on:
          db:
            condition: service_healthy
          migrate:
            condition: service_completed_successfully
        networks: [backend, egress]
        # ... GET /health check, environment and runtime limits

    networks:
      backend:
        internal: true
      egress: {}
    volumes:
      pgdata: {}

The local overlay publishes the app as `127.0.0.1:${APP_PORT:-18080}:8000` and mounts the named photos volume at `/data/photos`. The AWS overlay publishes to EC2 loopback and uses the existing EBS mount for PostgreSQL.

<!-- page -->
# 4. AWS EC2 and VPC setup

**Historical configuration · 29 November and 1 December 2026**

![AWS as-built architecture](../member-6/aws-as-built.png)

*Figure 1. Verified 1 December topology. During validation, operator traffic reached Nginx on TCP/8080, then FastAPI on loopback. PostgreSQL stayed inside Compose and used encrypted EBS. The role-backed app stored photos in private S3.*

## AWS CLI validation · saved sanitized records

29 November post-setup script ran AWS EC2 describe calls for the VPC, subnets, internet gateway, and route tables. Each call exited 0. Selected recorded checks:

    exactly_two_subnets: true
    gateway_owned_and_attached: true
    public_route_and_association: true
    private_local_only_and_association: true
    main_route_local_only: true

1 December live inventory and security checks recorded:

    instance_type: "t3.small"
    vpc_cidr: "10.0.0.0/16"
    public_subnet_cidr: "10.0.1.0/24"
    private_subnet_cidr: "10.0.2.0/24"
    public_default_route: "0.0.0.0/0 to attached IGW"
    private_default_route: "none; local route only"
    instance_system_status: "ok"
    instance_status: "ok"

The Amazon Linux 2023 instance was in the public subnet in us-east-1a. The private subnet had no workloads or NAT gateway. Independent security group reads showed no TCP/5432 or TCP/8001 ingress. The saved baseline was one approved SSH /32 rule. The 16 December release reused this infrastructure.

<!-- page -->
# 5. Vertical slice · publish, search, retrieve

**Latest AWS browser evidence · 16 December 2026**

![AWS browser title and category search](../../evidence/milestone-b/aws-search.png)

*Figure 2. The synthetic report appeared after title search and the Lost and category filters. An unrelated category excluded it in the recorded browser check.*

![AWS browser report detail and retrieved photo](../../evidence/milestone-b/aws-detail.png)

*Figure 3. Reloading the saved report displayed its details and the synthetic photo from private S3.*

| Step | Recorded result |
|---|---|
| Submit and reload on AWS | Form POST 303, report detail GET 200. SQL confirmed the saved synthetic row and photo reference. |
| Fetch photo on AWS | Signed SigV4 GET 200, unsigned GET 403. The signed URL was configured for a 900-second lifetime. |
| Read back in the 14 December local run | PostgreSQL returned the exact synthetic row below. |

    Synthetic blue keyring MB-64f94a97|lost|Keys|open

<!-- page -->
# 6. Latest deployment, restrictions, and risks

**16 December 2026 · AWS live acceptance passed**

    Deployed application: 72a371c3220e7bacfdc9aca03954f7ebbc84bc1b
    PostgreSQL: 18.6     Alembic: 20261129_01     Migration exit: 0
    App + database: healthy     External GET /health: 200 ready

The first activation rolled back successfully when a check expected the database container ID to remain stable across recreation. The retry verified the PostgreSQL cluster identity, EBS bind mount, and row count. Six existing rows remained, and the synthetic report and photo checksum survived the service restart. Guarded cleanup removed the temporary ingress and tunnel, restored the SSH-only baseline, and verified EC2 stopped with storage retained.

## Remaining access restrictions and technical risks

| Restriction or risk | Verified state and consequence |
|---|---|
| Demo web access | HTTP on TCP/8080 was limited to the operator’s source during validation. The endpoint is offline after closeout. A future start may assign a different public IPv4 address. |
| Admin and database | Public /admin returned 404. The admin listener was available through strict SSH forwarding only. PostgreSQL stayed on the internal network. Neither port accepted an external connection. |
| Learner Lab permissions | The existing LabInstanceProfile supplies LabRole credentials. The lab role is broader than a production role scoped to this application. |
| Availability and recovery | One EC2 instance in one Availability Zone. Recovery requires an operator. Encrypted EBS and private versioned S3 persist beyond the demo window. |

## Week 13 compliance checklist

| Official Milestone B requirement | Result | Evidence |
|---|---|---|
| Working local multi-container system | PASS | p. 2 · Docker status, migration, health |
| Initial Dockerfile and Compose file | PASS | p. 3 · build and service excerpts |
| Evidence of EC2 and VPC setup | PASS | p. 4 · topology and saved CLI checks |
| Small working create or retrieve vertical slice | PASS | p. 5 · browser, HTTP, SQL |
| Remaining access restrictions and technical risks | PASS | p. 6 · access limits and recovery risks |

AWS checks are reproduced from sanitized validation records. The latest release record retained command and result summaries. Raw CLI stdout was unavailable.
