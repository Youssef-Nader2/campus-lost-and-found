# Local MCP bonus service

Connect a Streamable HTTP client to `http://127.0.0.1:18800/mcp`. The tools are `search_reports`, `get_report`, and `create_report`. Each bearer token belongs to one user. Search and lookup are limited to that user's reports, and creation uses the existing six-field JSON API. The service runs separately from FastAPI and calls its private HTTP listener on loopback.

Use Python 3.12, Docker Desktop with Linux containers, and synthetic data. Run the PowerShell examples from the repository root. Keep the same terminal open for the session. The commands set the process environment variables listed in [`.env.example`](.env.example).

## Install and start the disposable database

```powershell
py -3.12 -m venv .venv/mcp-bonus-app
py -3.12 -m venv .venv/mcp-bonus-server
$appPython = (Resolve-Path .venv/mcp-bonus-app/Scripts/python.exe).Path
$mcpPython = (Resolve-Path .venv/mcp-bonus-server/Scripts/python.exe).Path
& $appPython -m pip install --require-hashes -r requirements.lock
& $mcpPython -m pip install -r mcp_bonus/requirements.txt

$demoId = [guid]::NewGuid().ToString('N')
$db = "campus-mcp-test-$demoId"
$env:POSTGRES_PASSWORD = & $appPython -c "import secrets; print(secrets.token_hex(32))"
docker run --detach --rm --name $db --label "campus.mcp.demo=$demoId" `
  --publish 127.0.0.1::5432 --tmpfs /var/lib/postgresql:rw,size=256m `
  --env POSTGRES_PASSWORD --env POSTGRES_DB=campus_mcp_test postgres:18.6
if ($LASTEXITCODE -ne 0) { throw 'Disposable database start failed' }

for ($attempt = 0; $attempt -lt 30; $attempt++) {
    docker exec $db pg_isready -q -h 127.0.0.1 -U postgres -d campus_mcp_test
    if ($LASTEXITCODE -eq 0) { break }
    Start-Sleep -Seconds 1
}
if ($LASTEXITCODE -ne 0) { throw 'Disposable database is unavailable' }
$published = [string](docker port $db 5432/tcp)
if ($LASTEXITCODE -ne 0 -or $published -notmatch '^127\.0\.0\.1:(\d+)$') {
    throw 'Disposable database port is not bound to loopback'
}
$port = $Matches[1]
$env:MCP_DATABASE_URL = "postgresql+psycopg://postgres:$($env:POSTGRES_PASSWORD)@127.0.0.1:$port/campus_mcp_test"
$env:MCP_DATABASE_CLUSTER_ID = (docker exec -u postgres $db psql -Atd campus_mcp_test `
  -c 'SELECT system_identifier FROM pg_control_system()').Trim()
Remove-Item Env:POSTGRES_PASSWORD
& $appPython -m app.mcp_access
if ($LASTEXITCODE -ne 0) { throw 'Disposable database migration failed' }
```

The private API and its migration command require `campus_mcp_test`, a literal loopback address with an explicit port, and a verified PostgreSQL cluster ID. Keep the ordinary website on its own database.

## Launch both services and verify

```powershell
$env:MCP_API_TOKEN = & $mcpPython -c "import secrets; print(secrets.token_urlsafe(32))"
$env:MCP_USER_TOKENS = & $mcpPython -c "import json,secrets; print(json.dumps({u:secrets.token_urlsafe(32) for u in ('alice','bob')}))"
$env:MCP_API_ORIGIN = 'http://127.0.0.1:18081'
$env:MCP_PORT = '18800'
$repo = (Get-Location).Path

$apiJob = Start-Job -ScriptBlock {
    Set-Location -LiteralPath $using:repo
    Remove-Item Env:MCP_USER_TOKENS -ErrorAction SilentlyContinue
    & $using:appPython -m uvicorn app.main:create_mcp_app --factory `
      --host 127.0.0.1 --port 18081 --no-proxy-headers --no-access-log
}
$mcpJob = Start-Job -ScriptBlock {
    Set-Location -LiteralPath $using:repo
    Remove-Item Env:MCP_DATABASE_URL,Env:MCP_DATABASE_CLUSTER_ID -ErrorAction SilentlyContinue
    & $using:mcpPython -m mcp_bonus.server
}
```

Check startup with `Receive-Job -Job $apiJob,$mcpJob -Keep`. Then run the smoke test in the same terminal.

```powershell
& $mcpPython -m mcp_bonus.smoke_test
```

The smoke test discovers all three tools, creates synthetic reports under both identities, and checks search, pagination, lookup, invalid inputs, authentication, and cross-user access. To use another MCP client, set the Streamable HTTP URL above and send `Authorization: Bearer <user-token>` on each request. Use the token assigned to the user in `MCP_USER_TOKENS`. Keep generated credentials out of Git and shared logs. Token changes take effect when the MCP process restarts. The existing app suite uses a [separate disposable test database](../README.md#disposable-docker-test-database).

The MCP process writes audit entries such as `mcp_tool_call tool=search_reports outcome=ok` to standard error. Entries contain a fixed tool name or `unknown` and an outcome. Authentication failures log a fixed rejection reason. The audit omits credentials, tool inputs, report contents, and request URLs. Check these records with `Receive-Job -Job $mcpJob -Keep`. The logging regression tests run with `& $mcpPython -m unittest mcp_bonus.test_audit_logging`. [OWASP logging guidance](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude)

## Stop the demo

```powershell
Stop-Job -Job $mcpJob,$apiJob
Remove-Job -Job $mcpJob,$apiJob
$inspection = docker inspect $db | ConvertFrom-Json
if ($LASTEXITCODE -eq 0 -and $inspection[0].Config.Labels.'campus.mcp.demo' -eq $demoId) {
    docker stop $db
}
Remove-Item Env:MCP_API_TOKEN,Env:MCP_USER_TOKENS,Env:MCP_DATABASE_URL,Env:MCP_DATABASE_CLUSTER_ID
```

Stopping the container discards the synthetic dataset. The static bearer configuration is for a loopback-only demo. The course network requirements (pp. 3–4) and Learner Lab restrictions (p. 8) apply to separately authorized deployment work. [Course requirements](../docs/requirements.md)

## Isolated HTTPS deployment architecture

The [separate Docker HTTPS demo](deploy/README.md) packages Nginx, the MCP adapter, a private FastAPI instance (`app.main:create_mcp_demo_app`), a one-shot Alembic migrator, and a dedicated PostgreSQL 18.6 database (`campus_mcp_demo`) in an isolated Compose project (`campus-mcp-ec2-demo`). Its local rehearsal runs on loopback port `18443` with a short-lived test CA; the existing website, admin app, and main database remain untouched. Source diagram: [`architecture.mmd`](architecture.mmd).

```mermaid
flowchart LR
    C["Approved MCP client<br/>(Inspector / HTTPS client)<br/>trusts demo ca.crt + user bearer token"]

    subgraph HOST["Docker host (local rehearsal :18443 / authorized EC2 :443 pending)"]
      subgraph ING["ingress network"]
        NGX["Nginx reverse proxy<br/>published :18443 or :443 -> :8443<br/>TLS 1.2/1.3, /mcp only, buffering off"]
      end

      subgraph EDGE["edge network (internal, 172.29.240.0/24)"]
        MCP["MCP adapter (mcp_bonus.server)<br/>:18800, Streamable HTTP<br/>verifies proxy IP, Host, Origin, user bearer"]
      end

      subgraph API["api network (internal, 172.29.241.0/24)"]
        FAST["Private FastAPI (create_mcp_demo_app)<br/>:18081, metadata routes + /health<br/>verifies adapter IP, API token, owner header"]
      end

      subgraph DATA["data network (internal)"]
        MIG["mcp-migrate (one-shot)<br/>Alembic upgrade + GRANTs<br/>role: mcp_migrator"]
        DB["PostgreSQL 18.6 (campus_mcp_demo)<br/>:5432, not published<br/>reports + mcp_report_owners"]
        VOL[("Named volume<br/>demo-db")]
      end

      SEC["Private host runtime dir (.local-data, ignored)<br/>mounted read-only at /run/secrets/*"]
    end

    C -->|"HTTPS POST /mcp<br/>Authorization: Bearer &lt;user-token&gt;"| NGX
    NGX -->|"HTTP :18800 (proxy IP 172.29.240.10)"| MCP
    MCP -->|"HTTP :18081 (adapter IP 172.29.241.10)<br/>Bearer API token + X-Campus-MCP-User"| FAST
    FAST -->|"TCP :5432 (role: mcp_runtime)"| DB
    MIG -. "one-shot schema init" .-> DB
    DB --- VOL
    SEC -. "tls.crt, tls.key" .-> NGX
    SEC -. "mcp_user_tokens, mcp_api_token" .-> MCP
    SEC -. "mcp_api_token, mcp_runtime_password" .-> FAST
    SEC -. "mcp_migrator_password" .-> MIG
    SEC -. "bootstrap/migrator/runtime passwords" .-> DB
```

## Team handover status

### Completed tasks

- **MCP Streamable HTTP adapter (`mcp_bonus/server.py`)**: Implemented `search_reports`, `get_report`, and `create_report` with per-user bearer authentication, DNS-rebinding Host/Origin validation, and sanitized stderr audit logging (`mcp_tool_call` / `mcp_request_rejected`).
- **Private FastAPI & ownership isolation (`app/main.py`, `app/mcp_access.py`, migration `20261217_01_mcp_report_owners.py`)**: Added opt-in `create_mcp_app` (loopback) and `create_mcp_demo_app` (Compose demo) entry points, `mcp_report_owners` per-user scoping, reserved header rejection on the standard API, and least-privilege PostgreSQL role separation (`mcp_migrator` vs. `mcp_runtime`).
- **Isolated Docker Compose HTTPS deployment (`mcp_bonus/deploy/`)**: Added digest-pinned `compose.yaml`, hardened `Dockerfile`, Nginx TLS reverse proxy (`nginx.conf`, `https.conf`) exposing only `/mcp`, database role bootstrap (`init-db.sql`), certificate/secret generator (`prepare.py`), and TLS end-to-end verifier (`verify.py`).
- **Local verification & secret review**:
  - Passed existing application test suite (215 tests) and MCP audit logging tests (3 tests).
  - Passed loopback MCP smoke test (`mcp_bonus/smoke_test.py`) and manual MCP Inspector checks for all three tools.
  - Passed local Docker Desktop HTTPS rehearsal on `https://127.0.0.1:18443/mcp` covering TLS verification, bearer auth, Host/Origin checks, `/reports` boundary (404), cross-user isolation, and persistence across container recreation.
  - Audited all tracked and staged files on `feature/mcp-bonus`; confirmed no credentials, private keys, real `.env` files, or raw AWS identifiers are committed.

### Remaining tasks

- **Instructor & team authorization**: Obtain explicit approval before any AWS EC2 deployment or temporary `443/tcp` security-group rule change (course requirements pp. 3–4, 8).
- **AWS Learner Lab EC2 deployment & verification**: Run the [EC2 deployment runbook](deploy/README.md#prepare-an-authorized-learner-lab-session) on the approved instance with its public/private IPv4 addresses on port `443`, transfer `ca.crt` and per-user tokens over a trusted channel, verify IMDS blocking for the demo containers, confirm the existing application/DB remain healthy, and run the remote HTTPS smoke and persistence checks.
- **Post-demo AWS cleanup**: Revoke the temporary `443/tcp` ingress rule and stop/remove the isolated demo Compose project and private runtime files after evaluation.
- **Human review & branch integration**: Record individual student names, confirmed contributions, and independent peer review in [`CONTRIBUTIONS.md`](../CONTRIBUTIONS.md), then push `feature/mcp-bonus` and open a PR into `main` once approved by the team.

## Architecture

The MCP bonus keeps the MCP protocol adapter, private FastAPI report backend, and synthetic PostgreSQL dataset isolated from the main web application and database.

- **Local loopback mode (above):** Runs `mcp_bonus.server` on `127.0.0.1:18800` and `app.main:create_mcp_app` on `127.0.0.1:18081` against a disposable loopback `campus_mcp_test` PostgreSQL container.
- **Separate Docker HTTPS Compose mode ([`deploy/README.md`](deploy/README.md)):** Adds a hardened TLS reverse proxy (`nginx:alpine`), isolated internal Docker networks (`edge`, `api`, `data`), least-privilege PostgreSQL roles (`mcp_migrator` and `mcp_runtime`), and per-service Compose secret mounts from a private runtime directory.

Diagram source: [`architecture.mmd`](architecture.mmd).

```mermaid
flowchart LR
    C["MCP Client / Inspector<br/>Trusts demo ca.crt<br/>Authorization: Bearer &lt;user-token&gt;"]

    subgraph HOST["Single Host: Local Docker Desktop or Approved Learner Lab EC2"]
        subgraph ING["Published Ingress (only listener)"]
            NGX["proxy (nginx:alpine)<br/>:8443 TLS 1.2/1.3<br/>Host 127.0.0.1:18443 or PRIVATE_IPV4:443<br/>Only location = /mcp; strips X-Campus-MCP-User"]
        end

        subgraph EDGE["Internal network: edge (172.29.240.0/24)"]
            MCP["mcp (mcp_bonus.server --compose-demo)<br/>:18800 Streamable HTTP<br/>Verifies proxy IP, Host/Origin, user token<br/>Tools: search_reports, get_report, create_report<br/>Sanitized audit logs to stderr"]
        end

        subgraph APINET["Internal network: api (172.29.241.0/24)"]
            API["mcp-api (app.main:create_mcp_demo_app)<br/>:18081 private FastAPI<br/>Verifies adapter IP, internal API token, X-Campus-MCP-User<br/>Routes: /health, /reports, /reports/{id}"]
        end

        subgraph DATA["Internal network: data"]
            MIG["mcp-migrate (one-shot)<br/>Role: mcp_migrator<br/>Alembic upgrade + grants"]
            DB["mcp-db (postgres:18.6)<br/>:5432 campus_mcp_demo<br/>Tables: reports, mcp_report_owners<br/>Named volume: demo-db"]
        end

        SEC["Private runtime dir (.local-data/mcp-ec2-demo)<br/>Compose secrets: tls.crt/key, user/API tokens,<br/>bootstrap/migrator/runtime DB passwords"]
    end

    C -->|"HTTPS POST /mcp<br/>Bearer user token"| NGX
    NGX -->|"HTTP :18800<br/>proxy IP 172.29.240.10"| MCP
    MCP -->|"HTTP :18081<br/>adapter IP 172.29.241.10<br/>Bearer API token + X-Campus-MCP-User"| API
    API -->|"TCP :5432<br/>mcp_runtime (SELECT, INSERT)"| DB
    MIG -.->|"startup migration"| DB
    SEC -.->|"scoped /run/secrets mounts"| NGX
    SEC -.->|"scoped /run/secrets mounts"| MCP
    SEC -.->|"scoped /run/secrets mounts"| API
    SEC -.->|"scoped /run/secrets mounts"| MIG
    SEC -.->|"scoped /run/secrets mounts"| DB
```

## Handover status (`feature/mcp-bonus`)

### Completed tasks

- [x] **MCP Streamable HTTP adapter** (`mcp_bonus/server.py`): Exposes `search_reports`, `get_report`, and `create_report` with per-user bearer authentication, strict peer/Host/Origin and DNS-rebinding checks, and sanitized audit logging (`mcp_tool_call` / `mcp_request_rejected`).
- [x] **Private FastAPI entry points & ownership isolation** (`app/main.py`, `app/mcp_access.py`, `migrations/versions/20261217_01_mcp_report_owners.py`): Added opt-in `create_mcp_app` (local loopback) and `create_mcp_demo_app` (Compose demo) modes with `mcp_report_owners` per-user enforcement and DB guardrails, leaving the standard public/admin application unchanged.
- [x] **Local loopback validation**: Passed existing app suite (215 tests), MCP audit-logging regression tests (`mcp_bonus/test_audit_logging.py`, 3 tests), automated smoke test (`mcp_bonus/smoke_test.py`), and manual MCP Inspector checks for all three tools using synthetic data.
- [x] **Isolated HTTPS Docker Compose deployment stack** (`mcp_bonus/deploy/`): Implemented digest-pinned Compose services (`nginx:alpine`, `python:3.12.16-slim-trixie`, `postgres:18.6`), internal `edge`/`api`/`data` networks, read-only non-root containers with `cap_drop: [ALL]`, least-privilege DB roles (`mcp_migrator`, `mcp_runtime`), private TLS/secret bootstrap (`prepare.py`), and end-to-end TLS verifier (`verify.py`).
- [x] **Local Docker Desktop HTTPS rehearsal**: Validated all three tools over TLS on `https://127.0.0.1:18443/mcp`, bearer auth, per-user isolation, rejected Host/Origin/public-route boundaries, and persistence across container recreation, then removed disposable containers and test data.
- [x] **Secret & hygiene review**: Verified no credentials, private keys, real `.env` files, or real AWS identifiers are staged or committed on `feature/mcp-bonus`; runtime artifacts remain under gitignored `.local-data/`.
- [x] **Handover documentation**: Finalized [`mcp_bonus/README.md`](README.md), [`mcp_bonus/architecture.mmd`](architecture.mmd), [`mcp_bonus/deploy/README.md`](deploy/README.md), [`docs/integration-contracts.md`](../docs/integration-contracts.md), [`AI_ASSISTANCE.md`](../AI_ASSISTANCE.md), and [`CONTRIBUTIONS.md`](../CONTRIBUTIONS.md).

### Remaining tasks

- [ ] **Independent team review**: Teammates independently review code, Compose hardening, and docs on `feature/mcp-bonus` before pushing or merging into `main`.
- [ ] **Contribution & review sign-off**: Fill in verified student names, actual contributions, and independent reviewer sign-offs in [`CONTRIBUTIONS.md`](../CONTRIBUTIONS.md).
- [ ] **Remote push & PR**: Push `feature/mcp-bonus` and open a pull request into `main` once team review is approved (do not force-push).
- [ ] **Instructor authorization for AWS demo**: Obtain instructor approval before any Learner Lab EC2 deployment or temporary `443/tcp` security-group rule (course requirements pp. 3–4, 8).
- [ ] **Authorized EC2 port 443 rehearsal & evidence**: On an approved EC2 instance, run `mcp_bonus.deploy.prepare` with the instance's `PUBLIC_IPV4`, `PRIVATE_IPV4`, and `--port 443`, start Compose, verify security-group restriction and blocked instance metadata access, distribute `ca.crt` and individual user tokens securely, run `mcp_bonus.deploy.verify` (including restart persistence), capture sanitized evidence, and tear down the temporary `443/tcp` rule and demo stack afterward. (If the EC2 instance stops/starts and receives a new public IPv4, regenerate the runtime directory and certificate.)
