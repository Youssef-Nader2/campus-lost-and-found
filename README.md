# Campus Lost & Found

A CSE363 campus lost-property project with instructor and full-team approval reported by the student on 2026-11-30; that statement is not independent approval evidence. The local app, PostgreSQL repository, and local/S3 photo adapters are implemented. M4 Phase 01 added a digest-pinned Docker release and guarded Compose configuration; M4 Phase 02 deployed the existing instance; M4 Phase 03 verified EBS/S3 persistence, tunnel-only admin, and an isolated synthetic PostgreSQL logical backup/restore. M5 Phase 02 performed guarded operations. M6 Phase 02 repeated bounded integration checks on the same resources, restored the SSH-only security-group baseline, stopped the instance, and verified the retained storage and bucket. The AWS demo is operator-restricted HTTP, not production TLS; use synthetic data only. See the [M4 deployment report](docs/member-4/PHASE_02_REPORT.md), [M4 Phase 03 closeout](docs/member-4/PHASE_03_REPORT.md), [M5 Phase 01 report](docs/member-5/PHASE_01_REPORT.md), [M5 Phase 02 report](docs/member-5/PHASE_02_REPORT.md), and [M6 final verification report](docs/member-6/PHASE_02_REPORT.md).

The deployed demonstration uses FastAPI/Jinja2 and PostgreSQL on one EC2 instance, EBS for database files, and private versioned S3 for photos. Website traffic used source-restricted HTTP on TCP/8080. Admin is a separate loopback-only listener reached through strict SSH tunneling; ports 5432 and 8001 are not public. This is a course demo, not a production transport design. See [architecture](docs/architecture.md), [security](docs/security-design.md), [scope](docs/project-scope.md), [requirements](docs/requirements.md), [traceability](docs/requirements-traceability.md), [database design](docs/database-design.md), [contracts](docs/integration-contracts.md), [Phase 04 handoff](docs/handoffs/member-1-phase-04.md), [Phase 04 report](docs/reports/member-1/PHASE_04_REPORT.md), and the [M6 as-built diagram](docs/member-6/aws-as-built.png).

## Fresh clone and local demo

Prerequisites: Windows 10/11, Git, Windows PowerShell 5.1, Docker Desktop with Linux containers and Docker Compose v2, and an active Docker engine. Clone the review branch until its pull request is merged; afterward use `main`.

```powershell
git clone https://github.com/Youssef-Nader2/campus-lost-and-found.git
cd campus-lost-and-found
git switch member-6/testing-documentation
.\scripts\start-local.ps1
```

Open `http://127.0.0.1:18080/`. The local admin service is `http://127.0.0.1:8001/admin`; the startup script prompts for its password without echoing it. Do not copy a password into shell history or Git. Stop the project with `.\scripts\stop-local.ps1`; this stops its services and preserves its named database and photo volumes. Do not run `docker compose down --volumes` or a global prune against retained project data. The full local test command and expected Windows-only skip are in the [M6 Phase 01 report](docs/member-6/PHASE_01_REPORT.md).

## Member 5 local operator workflow

Use the [Phase 01 operations report](docs/member-5/PHASE_01_REPORT.md) and scripts for a repeatable local demo. From the repository root in Windows PowerShell 5.1, run `.\scripts\start-local.ps1`; it creates a protected ignored `.env` only for a new local database, starts the Compose app on `http://127.0.0.1:18080/`, and prompts for a masked admin password when needed. The host-native admin listener is loopback-only at `http://127.0.0.1:8001/admin`. The optional `compose.local-admin.yaml` publishes PostgreSQL only on `127.0.0.1:15432`; it uses a separate no-masquerade bridge because the production backend network is internal. Run `.\scripts\stop-local.ps1` to stop only this project while preserving its database and photo volumes. Neither script calls AWS.

The workflow requires Docker Desktop with its Linux engine and Python 3.12. Admin passwords are held only for the process lifetime; `.env`, runtime state, and logs live under ignored local paths with restrictive Windows ACLs. Do not use `docker compose down --volumes` or a global prune on project data.

## Member 5 AWS operations

The completed live run and sanitized evidence are in the [Phase 02 report](docs/member-5/PHASE_02_REPORT.md). The workflow reuses existing resources and pins operations to the `campus-lab` profile in `us-east-1`; it does not create infrastructure. Start the official Learner Lab and refresh its short-lived credentials locally by the lab's supported method before use. Keep them in the existing AWS credential store, never in the repository, command history, chat, or reports. Do not switch profiles or bypass an access denial.

The resource manifest must be stored outside Git at `%LOCALAPPDATA%\CampusLostFound\aws-resources.json` and populated only from the private M2/M3 journals and verified inventory. The [sanitized manifest schema](docs/member-5/aws-resources.example.json) contains placeholders, not usable resource selectors. If the manifest is absent, copy the schema once, replace every placeholder from the private journals and local trusted SSH material before running any AWS script, then restrict its ACL:

```powershell
$manifestPath = Join-Path $env:LOCALAPPDATA 'CampusLostFound\aws-resources.json'
if (-not (Test-Path -LiteralPath $manifestPath)) {
    New-Item -ItemType Directory -Path (Split-Path -Parent $manifestPath) -Force | Out-Null
    Copy-Item docs\member-5\aws-resources.example.json $manifestPath
}
. .\scripts\ops\common.ps1
Set-PrivateAcl -Path $manifestPath
```

Keep the ED25519 private key, trusted `campus-lf-project` host key, approved SSH `/32`, manifest, and run state outside the worktree with restrictive ACLs. Do not regenerate host-key trust from the live network.

In Windows PowerShell 5.1, from the repository root:

```powershell
.\scripts\check-aws.ps1
.\scripts\start-aws.ps1 -StartAdmin
```

The start script checks the existing resources and saved SSH baseline, adds only temporary operator-scoped SSH and TCP/8080 rules when required, updates `PUBLIC_ORIGIN`, checks the mount guard and app health, and keeps admin port 8001 on EC2 loopback. For manual admin access, set `$manifest` from the private file and retrieve the current address without writing it into a report:

```powershell
$manifestPath = Join-Path $env:LOCALAPPDATA 'CampusLostFound\aws-resources.json'
$manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
$publicIp = (aws ec2 describe-instances --instance-ids $manifest.instanceId --query 'Reservations[0].Instances[0].PublicIpAddress' --profile campus-lab --region us-east-1 --no-cli-pager --output text).Trim()
if ($LASTEXITCODE -ne 0 -or $publicIp -notmatch '^\d{1,3}(\.\d{1,3}){3}$') { throw 'Could not retrieve the current project address.' }
ssh -i $manifest.privateKeyPath -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes -o "UserKnownHostsFile=$($manifest.knownHostsFile)" -o HostKeyAlias=campus-lf-project -N -L 127.0.0.1:18001:127.0.0.1:8001 "$($manifest.sshUser)@$publicIp"
```

Open the website at `http://<current-public-ip>:8080/` and the admin at `http://127.0.0.1:18001/admin`. Keep the strict-SSH tunnel in its own terminal and stop it with Ctrl+C before cleanup. Do not add a public rule for 8001 or 5432. After the authorized demo, run `.\scripts\stop-aws.ps1 -Confirm:$false`; this removes only run-owned ingress, restores the saved SSH-only baseline, closes any recorded tunnel and stops the instance if this run started it. If it was already running before the guarded start and the owner authorizes stopping it, include `-StopPreexistingInstance`. This workflow retains EBS, snapshots, S3 data and the EC2 resource. The no-state repeat is read-only and succeeds only when the exact stopped baseline is already present.

Useful read-only checks include `aws ec2 describe-instance-status --instance-ids $manifest.instanceId --include-all-instances --profile campus-lab --region us-east-1` and CloudWatch `get-metric-statistics` for `AWS/EC2` metrics. The instance has basic monitoring only; use SSH for guest memory/disk and Docker/systemd diagnostics. M4's guarded recovery path is operator-driven: inspect `systemctl status campus-lf-compose`, container health and sanitized logs, then recover through `sudo systemctl restart campus-lf-compose.service` after checking the EBS mount guard. Never publish unredacted logs or resource identifiers.

## Local Compose release — Member 4 Phase 01

Requires Docker Desktop with Linux containers and a local `.env`. Copy `.env.example` to `.env`, then set a long random URL-safe `POSTGRES_PASSWORD`. Compose runs migrations before the FastAPI service. Open the local website at `http://127.0.0.1:18080/`; the app is bound to loopback port 18080. PostgreSQL 5432 and admin 8001 are not published. Admin stays disabled in Docker Compose.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
$projectName = 'campus-lf-local-' + [guid]::NewGuid().ToString('N')
$compose = @('--project-name', $projectName, '--file', 'compose.yaml', '--file', 'compose.local.yaml')
docker compose @compose up --detach --build --wait
Invoke-RestMethod http://127.0.0.1:18080/health
docker compose @compose ps
docker compose @compose logs --tail=100 app db migrate
```

To run the isolated unit/integration suite, create its dedicated disposable database and pass its cluster identifier; the test container shares only PostgreSQL's network namespace and does not publish a host DB port:

```powershell
$clusterId = docker compose @compose exec --no-TTY db psql -U campus -d postgres -Atc 'SELECT system_identifier FROM pg_control_system();'
docker compose @compose exec --no-TTY db createdb -U campus campus_phase02_test
$env:TEST_DATABASE_CLUSTER_ID = $clusterId.Trim()
docker compose --project-name $projectName --file compose.yaml --file compose.local.yaml --file compose.test.yaml run --rm test
Remove-Item Env:TEST_DATABASE_CLUSTER_ID
```

Remove only this project's containers, networks, and disposable DB/photo volumes with `docker compose @compose down --volumes`. Remove `.env` only if you created it for this run. Do not use a global prune.

The AWS deployment uses the existing private bucket, protected `.env`, and guarded service. On an already prepared instance, the service is installed and enabled as follows:

```bash
sudo install -o root -g root -m 0644 infra/member-4/campus-lf-compose.service /etc/systemd/system/campus-lf-compose.service
sudo systemctl daemon-reload
sudo systemctl enable --now campus-lf-compose
```

Its startup script runs the root-owned M3 EBS mount guard before creating the dedicated PostgreSQL child directory or invoking Compose. The AWS overlay disables container restart policies and binds the app only to host loopback. The separate `campus-lf-admin.service` uses the same preloaded image, host networking, the app's shared database network address, and a root-owned password file; the admin process binds only EC2 loopback port 8001 and has IMDS credentials disabled. Do not publish port 8001. For AWS manual testing, use an SSH local forward from local port 18001 to EC2 loopback port 8001; the current tunnel command and private password retrieval method are provided directly to the student after each start because the public IPv4 is ephemeral. The public app remains a synthetic-only HTTP demo without TLS; this is not a production access design.

## Disposable Docker test database

Python 3.12 and Docker Desktop with Linux containers are required. The example below mirrors the tested isolated setup: a unique labelled PostgreSQL 18.6 container, loopback-only random port and generated disposable credentials. Its database lives on tmpfs and is erased when the container stops. Never run destructive tests against an existing or shared database.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$taskName = 'campus-phase04-' + [guid]::NewGuid().ToString('N')
$taskSecret = [Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
$taskEnv = Join-Path (Resolve-Path .venv).Path ($taskName + '.env')
[IO.File]::WriteAllLines($taskEnv, @('POSTGRES_USER=campus_phase04', 'POSTGRES_DB=campus_phase02_test', "POSTGRES_PASSWORD=$taskSecret"))
$taskListener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 0)
$taskListener.Start(); $taskPort = $taskListener.LocalEndpoint.Port; $taskListener.Stop()
docker pull postgres:18.6
$taskId = docker run -d --name $taskName --label 'org.campus.phase=04-test' --env-file $taskEnv --publish "127.0.0.1:${taskPort}:5432" --tmpfs '/var/lib/postgresql:rw' postgres:18.6
if ($LASTEXITCODE -ne 0) { throw 'Container startup failed' }
# Wait for readiness before migrating.
$taskReady = $false
for ($i = 0; $i -lt 60; $i++) {
    docker exec $taskName pg_isready -q -U campus_phase04 -d campus_phase02_test
    if ($LASTEXITCODE -eq 0) { $taskReady = $true; break }
    Start-Sleep -Milliseconds 500
}
if (-not $taskReady) { throw 'Disposable database did not become ready' }
$taskClusterId = docker exec $taskName psql -U campus_phase04 -d campus_phase02_test -Atc 'SELECT system_identifier FROM pg_control_system()'
$env:TEST_DATABASE_URL = "postgresql+psycopg://campus_phase04:${taskSecret}@127.0.0.1:$taskPort/campus_phase02_test"
$env:DATABASE_URL = $env:TEST_DATABASE_URL
$env:ALLOW_TEST_DATABASE_DESTRUCTION = '1'
$env:TEST_DATABASE_CLUSTER_ID = $taskClusterId
$env:LOCAL_STORAGE_DIR = Join-Path (Get-Location) '.local-data/photos'
$env:STORAGE_MODE = 'local'
$env:PUBLIC_ORIGIN = 'http://127.0.0.1:8000'
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic check
.\.venv\Scripts\python.exe -m pytest -q
```

The integration fixture requires opt-in, a literal loopback host/port, exact disposable database name, pinned hostaddr and matching cluster ID. These guards do not prove ownership: use only your fresh container. Alembic itself is not guarded. Without a test URL, integration tests are skipped. After stopping the app, use Docker Desktop to verify the unique name, ID and `org.campus.phase=04-test` label, then stop and remove only that container. Remove only the ignored environment file you created and clear credentials from your shell. Do not prune Docker globally. The native fallback below was tested in Phase 03, not Phase 04; never reuse the earlier stopped clusters listed in those reports.

## Native database fallback — Windows PowerShell

Prerequisites: Python 3.12 and PostgreSQL server binaries (tested with PostgreSQL 18.6 on Windows); choose a dedicated throwaway cluster, never a shared database. The following mirrors the isolated local approach used in Phase 02; replace the PostgreSQL binary path if needed. Commands use a temporary random password and a randomly assigned loopback port. Do not print or commit the URL or credential. The cluster is separate from any existing service.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$taskBin = 'C:\Program Files\PostgreSQL\18\bin'
$taskRoot = Join-Path $env:TEMP ('campus-phase02-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $taskRoot | Out-Null
$taskSecret = [Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
[IO.File]::WriteAllText((Join-Path $taskRoot 'pw.txt'), $taskSecret)
$taskListener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 0)
$taskListener.Start(); $taskPort = $taskListener.LocalEndpoint.Port; $taskListener.Stop()
& "$taskBin\initdb.exe" -D (Join-Path $taskRoot 'data') -U campus_phase02 -A scram-sha-256 --pwfile (Join-Path $taskRoot 'pw.txt') --encoding=UTF8 --no-instructions
if ($LASTEXITCODE -ne 0) { throw "initdb failed; do not use an existing cluster" }
& "$taskBin\pg_ctl.exe" -D (Join-Path $taskRoot 'data') -l (Join-Path $taskRoot 'postgres.log') -o "-h 127.0.0.1 -p $taskPort" -w start
if ($LASTEXITCODE -ne 0) { throw "cluster startup failed" }
$env:PGPASSWORD = $taskSecret
& "$taskBin\createdb.exe" -h 127.0.0.1 -p $taskPort -U campus_phase02 campus_phase02_test
if ($LASTEXITCODE -ne 0) { Remove-Item Env:PGPASSWORD; throw "database creation failed" }
Remove-Item Env:PGPASSWORD
$env:TEST_DATABASE_URL = "postgresql+psycopg://campus_phase02:${taskSecret}@127.0.0.1:$taskPort/campus_phase02_test"
$env:DATABASE_URL = $env:TEST_DATABASE_URL
$env:ALLOW_TEST_DATABASE_DESTRUCTION = '1'
$taskInfo = & "$taskBin\pg_controldata.exe" (Join-Path $taskRoot 'data')
$env:TEST_DATABASE_CLUSTER_ID = (($taskInfo | Select-String '^Database system identifier:').ToString() -split ':', 2)[1].Trim()
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic check
.\.venv\Scripts\python.exe -m pytest -q tests/unit
.\.venv\Scripts\python.exe -m pytest -q tests/integration
```

Integration tests delete data and exercise downgrade/upgrade. They reject absent explicit opt-in, non-loopback addresses, query parameters, database names other than `campus_phase02_test`, and a missing or mismatched `TEST_DATABASE_CLUSTER_ID` taken from the newly initialized cluster. They pin libpq hostaddr to loopback. These checks alone do not prove ownership of an existing database; obtain the identifier only from the fresh cluster you created. Use only a newly created dedicated cluster as above. Without `TEST_DATABASE_URL`, integration tests are skipped and do not count as PostgreSQL evidence. The migration CLI itself is not protected by the test guard: verify `DATABASE_URL` before any migration; **downgrade destroys report data**. In the same PowerShell session, stop only this cluster when finished, then inspect `$taskRoot` and remove only that generated temporary directory using your normal filesystem tools:

```powershell
& "$taskBin\pg_ctl.exe" -D (Join-Path $taskRoot 'data') -m fast -w stop
Remove-Item Env:DATABASE_URL, Env:TEST_DATABASE_URL, Env:ALLOW_TEST_DATABASE_DESTRUCTION, Env:TEST_DATABASE_CLUSTER_ID
Remove-Variable taskSecret
```

`.env.example` lists placeholder configuration names; it is not automatically loaded. `DB_DATA_DIR` is a future host EBS mount path, not a Python DB path. Direct dependencies are pinned, while transitive dependencies are not locked. The actual tested versions and checks are in the [phase evidence](evidence/member-1/phase-02/validation.md). Python code must supply `DATABASE_URL` explicitly at runtime and must not log it.

## Local API and administrative listener

Base Docker Compose does not include a local admin service, publish the database port, or connect a host-native admin process to its private Compose database. The isolated Member 5 workflow above adds a local-only overlay for the DB connection and starts the admin listener as a host process. Keep the server loopback-bound and do not publish the admin port.

With the disposable host-run database available, start the public API in one terminal and the separate admin listener in another. Set PUBLIC_ORIGIN to http://127.0.0.1:8000 for the public API and ADMIN_ORIGIN to http://127.0.0.1:8001 for the admin listener. The admin process requires a disposable secret of at least 16 characters; common placeholder words are rejected. The PowerShell prompt masks input, and the password is held only in the process environment while the server runs. Do not type it into a command, URL, log, screenshot, or source file. Never send real administrative credentials over public HTTP.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers
# In a separate shell with the same DATABASE_URL:
$env:ADMIN_ENABLED = 'true'
$env:ADMIN_ORIGIN = 'http://127.0.0.1:8001'
$secureAdminPassword = Read-Host -Prompt 'Disposable local admin secret (16+ characters)' -AsSecureString
$adminPasswordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureAdminPassword)
try { $env:ADMIN_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($adminPasswordPointer) }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($adminPasswordPointer); Remove-Variable secureAdminPassword }
try { & .\.venv\Scripts\python.exe -m app.admin_server }
finally { Remove-Item Env:ADMIN_PASSWORD, Env:ADMIN_ENABLED, Env:ADMIN_ORIGIN -ErrorAction SilentlyContinue; Remove-Variable adminPasswordPointer }
```

The public app exposes browser pages at `/`, `/ui/new` and `/ui/reports/{id}` as well as the original JSON API. Its interactive API docs (`/docs`, `/redoc`, `/openapi.json`) are off by default; set `PUBLIC_API_DOCS=true` to enable them for development, and they contain no administrative route. The separate admin listener exposes `/admin` and the existing `PATCH /reports/{id}/status`, requires HTTP Basic username `admin` and `ADMIN_PASSWORD`, rejects non-loopback peers and ignores forwarding headers. Browser forms use signed, expiring CSRF tokens, HttpOnly SameSite=Strict cookies and exact configured host/origin checks; the JSON PATCH continues to reject browser Origin requests. Set `PUBLIC_ORIGIN` and `ADMIN_ORIGIN` to the exact origins used in the browser. Missing Origin requires an exact-origin Referer. Cookies are Secure for configured HTTPS, but local HTTP cookies are not. Without `CSRF_SECRET` the token key is per-process and open forms fail after a restart; set `CSRF_SECRET` (32+ random characters) to keep them valid across restarts and workers.

Never publicly bind or proxy the admin listener. The AWS admin panel was validated through an SSH tunnel to a host-loopback listener; its security-group port remained closed. Docker-local admin integration is not implemented, because container networking may not provide the loopback peer required by the admin guard. Member 5 owns a secure one-command local workflow that preserves peer, authentication, CSRF, and exact-origin checks. The AWS demo has no TLS and is not a production access design. Additional identity, abuse controls and security review are necessary for real use. Pages send a strict Content-Security-Policy: same-origin CSS, one small deferred script (`/static/app.js`, for the photo preview, the publishing state and the photo transition; every page works without it), same-origin and `blob:` images plus the photo bucket host in S3 mode, and no inline scripts or styles. They also send `X-Frame-Options: DENY`, `nosniff` and `Referrer-Policy: strict-origin-when-cross-origin`. CSS and JS URLs carry a content version (`?v=`), so a deploy never pairs new HTML with cached old files. Browser pages show HTML error pages; the JSON API keeps JSON errors. `python -m app.maintenance.orphans` reports photos without reports and reports without photos (read-only; S3 mode needs `s3:ListBucket`, so run it with operator credentials).

The following example uses synthetic data and JSON. Equivalent public creation/list/detail and the admin listener were tested locally; the precise sample commands below are illustrative. Password and connection variables remain in the relevant shell only.

For the host-run local workflow, set PUBLIC_ORIGIN=http://127.0.0.1:8000 in the public API shell. Open the admin page at http://127.0.0.1:8001/admin; the listener accepts loopback requests only.

```powershell
$taskBody = @{title='Notebook'; description='Synthetic item'; kind='lost'; category='stationery'; location='Library'; event_date='2026-11-01'} | ConvertTo-Json
$taskReport = Invoke-RestMethod http://127.0.0.1:8000/reports -Method Post -ContentType 'application/json' -Body $taskBody
Invoke-RestMethod 'http://127.0.0.1:8000/reports?q=notebook&kind=lost&limit=10&offset=0'
Invoke-RestMethod "http://127.0.0.1:8000/reports/$($taskReport.id)"
# Run in the shell holding ADMIN_PASSWORD; never print the Authorization header.
$taskBasic = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes('admin:' + $env:ADMIN_PASSWORD))
Invoke-RestMethod "http://127.0.0.1:8001/reports/$($taskReport.id)/status" -Method Patch -ContentType 'application/json' -Headers @{Authorization="Basic $taskBasic"} -Body '{"status":"resolved"}'
```

JSON creation still accepts only the six documented fields and rejects extras, including `photo_key`. `POST /reports/with-photo` adds multipart creation; local retrieval is `/reports/{id}/photo`. Responses expose a report-based `photo_url` only when a valid local photo is present, never the stored key. PNG/JPEG bytes, extension and MIME must agree. Photos are limited to 5 MiB, 16 million pixels and 6000 pixels per side, decoded and re-encoded to remove metadata. Multipart requests are limited to 5 MiB + 64 KiB, eight text fields and one file; other POST/PATCH requests are limited to 64 KiB. Member 4 should also enforce ingress limits.

`LOCAL_STORAGE_DIR` defaults to ignored `.local-data/photos` and must be writable only by the app account. Set `STORAGE_MODE=local`; S3 and unknown modes fail at startup, without fallback. PostgreSQL and the filesystem do not share a transaction: known rollback triggers best-effort cleanup; ambiguous commit retains the object and logs a sanitized reconciliation warning. Local restart evidence is not EBS/EC2 persistence. `/health` runs `SELECT 1` and returns safe 503 on DB outage. Pool/connect and server statement timeouts are 3 seconds, not universal network deadlines. List pagination remains proposed for team review; count and page are separate statements.

## Responsibilities and layout

M1 owns architecture, research, local DB and integration contracts; M2 compute/network; M3 IAM/EBS/S3; M4 Docker/deployment; M5 automation/cost; M6 system testing/documentation. All members share integration and demonstration responsibilities; names remain unconfirmed. `app/`, `migrations/`, `tests/`, `docs/` and `evidence/` now contain Phase 04 work. The local CSS and visual shapes are original and use system fonts, with no external assets or CDN. Direct dependencies include FastAPI (MIT), Jinja2 (BSD), Pillow (MIT-CMU per package metadata) and python-multipart (Apache-2.0); consult distributed license files. Direct versions are pinned; transitive dependencies are not locked. See [contributions](CONTRIBUTIONS.md) and the [AI assistance declaration](AI_ASSISTANCE.md).

## Phase 05 research

See the [research synthesis](docs/research-summary.md), [four ADRs](docs/adr/), [cost assumptions](docs/research-cost-assumptions.md), [benchmark and replay instructions](benchmarks/phase05/README.md), and [team handoff](docs/handoffs/member-1-phase-05.md). The documented image sizes and costs are scoped measurements/scenarios; M4 later built the deployment image and M6 reconciled its actual trade-offs. The application uses original local CSS, not Bootstrap.

## Phase 06 local verification

See the [local validation](evidence/member-1/phase-06/validation.md), [security findings](evidence/member-1/phase-06/security-findings.md), [Docker MCP browser evidence](evidence/member-1/phase-06/browser/README.md), and [team handoff](docs/handoffs/member-1-phase-06.md). Subsequent M3–M6 phases verified the AWS S3/EBS integrations and tunnel-only admin path. TLS is still not deployed, and the final image scan retains medium, low and unspecified findings; production readiness is not claimed.

## Phase 07 proposal and integration

Review the [proposal](docs/proposal.md) ([original proposal PDF with historical status](docs/proposal.pdf)), [Member 1 consolidated report](docs/MEMBER_1_FINAL_REPORT.md), [remediation status](docs/security-remediation-status.md), [current validation](evidence/member-1/phase-07/validation.md) and handoffs for [M2](docs/handoffs/member-2.md), [M3](docs/handoffs/member-3.md), [M4](docs/handoffs/member-4.md), [M5](docs/handoffs/member-5.md) and [M6](docs/handoffs/member-6.md). The local research candidate's 19-high scan result is historical; M4's later scan and its remaining findings are recorded in the M6 report. M6 completed a bounded integrated AWS verification, but no production release is claimed. The student reported project approval; names, contributions, independent review and course submission remain human actions.

## Optional bonus: AI agent and MCP server

The MCP server serves three report tools (`search_reports`, `get_report`, `create_report`) over Streamable HTTP at `https://HOST/mcp`, with one bearer token per user. An in-app AI agent at `https://HOST/agent/` discovers those tools at runtime and chains them in a tool-calling loop, and Claude and Codex connect to the same URL. The [bonus README](mcp_bonus/README.md) covers the tools, deployment, Claude and Codex setup, the demo checklist and troubleshooting. The [architecture diagram](mcp_bonus/architecture.mmd) shows the components and where authentication happens.

## AWS infrastructure and handoffs

The existing EC2 application, LabInstanceProfile/LabRole association, encrypted separate EBS data volume, completed snapshot and private versioned S3 bucket were verified across M2–M6. M6's fresh final read confirmed EC2 stopped, the single saved SSH-only ingress restored, and retained data controls intact. No resources were created or deleted in M6. See the [Member 2 final report](docs/MEMBER_2_FINAL_REPORT.md), [network as built](docs/member-2/network-as-built.md), [Member 3 EBS/S3 reports](docs/member-3/PHASE_03_REPORT.md) and [Phase 04 S3 report](docs/member-3/PHASE_04_REPORT.md), [Member 4 deployment](docs/member-4/PHASE_02_REPORT.md) and [closeout](docs/member-4/PHASE_03_REPORT.md), [Member 5 operations](docs/member-5/PHASE_02_REPORT.md), and [Member 6 final verification](docs/member-6/PHASE_02_REPORT.md).

## Member 6 final verification and submission

The [requirements/test matrix](docs/member-6/REQUIREMENTS_AND_TEST_MATRIX.md) consolidates R1–R8 and T1–T8 with evidence provenance and limits. The editable/rendered AWS diagram is [SVG](docs/member-6/aws-as-built.svg) / [PNG](docs/member-6/aws-as-built.png). The final technical report is available as [editable DOCX](docs/member-6/FINAL_TECHNICAL_REPORT.docx) and [PDF](docs/member-6/FINAL_TECHNICAL_REPORT.pdf). The [six-speaker demonstration plan](docs/member-6/DEMO_PLAN.md) contains pre-demo checks, local contingency, safe shutdown and oral-defense prompts. The [final checklist](docs/member-6/FINAL_SUBMISSION_CHECKLIST.md) lists the remaining human review actions; sanitized live evidence is in `evidence/member-6/phase-02/`.

The Member 6 pull request is for team review and has not been merged. Complete the six student-name/contribution fields and independent review before final course submission.
