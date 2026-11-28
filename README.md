# Campus Lost & Found

A proposed CSE363 campus lost-property system for students and authorized staff. **Phase 03 implements a local FastAPI backend and PostgreSQL metadata layer.** The frontend, photo adapter, production Compose, AWS deployment, instructor approval and cloud/system tests remain pending. Use synthetic data only.

The proposed architecture uses FastAPI/Jinja2/Bootstrap and PostgreSQL on one EC2 instance, EBS for DB files and private versioned S3 for optional photos. HTTP-only public administration is unsafe; later phases must provide HTTPS or an appropriately restricted SSH tunnel. See [architecture](docs/architecture.md), [security](docs/security-design.md), [scope](docs/project-scope.md), [requirements](docs/requirements.md), [traceability](docs/requirements-traceability.md), [database design](docs/database-design.md), [contracts](docs/integration-contracts.md), [handoff](docs/handoffs/member-1-phase-02.md), [Phase 01 report](docs/reports/member-1/PHASE_01_REPORT.md), [Phase 02 report](docs/reports/member-1/PHASE_02_REPORT.md), and [Phase 03 report](docs/reports/member-1/PHASE_03_REPORT.md).

## Local database development — Windows PowerShell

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

With the disposable DB running and `DATABASE_URL` set as above, use separate terminals/processes. The first command is the public API; the second uses a separate app fixed to `127.0.0.1:8001` with proxy headers disabled. Enter a disposable secret of at least 16 characters when prompted; common placeholder words are rejected. Do not type it into a command, URL, logs, screenshot or source file. Never send real administrative credentials over public HTTP.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers
# In a separate shell with the same DATABASE_URL:
$env:ADMIN_ENABLED = 'true'
$env:ADMIN_PASSWORD = Read-Host -Prompt 'Disposable local admin secret (16+ characters)' -MaskInput
.\.venv\Scripts\python.exe -m app.admin_server
```

The public app exposes `GET /health`, `GET /reports`, `GET /reports/{id}` and `POST /reports`. Its `/docs` and `/openapi.json` contain no administrative route. The admin listener exposes only `PATCH /reports/{id}/status`, requires HTTP Basic username `admin` and `ADMIN_PASSWORD`, rejects non-loopback peers and browser `Origin` requests, and ignores forwarded headers. This is a local CLI-oriented interface, not a browser authentication or CSRF solution. A network boundary is still necessary: never publicly bind or proxy this listener; M4 must design and verify a loopback/SSH-tunnel or HTTPS arrangement, including container source-address behavior. No EC2 tunnel or TLS has been deployed. Production `/docs` exposure needs M4's review.

The following example uses synthetic data and JSON. Equivalent public creation/list/detail and the admin listener were tested locally; the precise sample commands below are illustrative. Password and connection variables remain in the relevant shell only.

```powershell
$taskBody = @{title='Notebook'; description='Synthetic item'; kind='lost'; category='stationery'; location='Library'; event_date='2026-11-01'} | ConvertTo-Json
$taskReport = Invoke-RestMethod http://127.0.0.1:8000/reports -Method Post -ContentType 'application/json' -Body $taskBody
Invoke-RestMethod 'http://127.0.0.1:8000/reports?q=notebook&kind=lost&limit=10&offset=0'
Invoke-RestMethod "http://127.0.0.1:8000/reports/$($taskReport.id)"
# Run in the shell holding ADMIN_PASSWORD; never print the Authorization header.
$taskBasic = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes('admin:' + $env:ADMIN_PASSWORD))
Invoke-RestMethod "http://127.0.0.1:8001/reports/$($taskReport.id)/status" -Method Patch -ContentType 'application/json' -Headers @{Authorization="Basic $taskBasic"} -Body '{"status":"resolved"}'
```

Creation requires only the six documented fields and rejects extras, including `photo_key`; photo upload and real URLs are deferred to Phase 04. Responses include `photo_url: null`, never the stored key. List returns `items`, `total`, `limit`, `offset`; limit defaults to 50 and is 1–100, offset is 0 to 9223372036854775807. Keyword `q` is 1–200 characters and is a literal case-insensitive substring. `/health` runs `SELECT 1` and returns 503 with a safe message when the DB is unavailable. PostgreSQL connection and pool acquisition have 3-second limits and statements have a server-side 3-second timeout; these do not guarantee a hard deadline for every network failure. Test commands above include the old and new tests; no SQLite or AWS is involved.

## Responsibilities and layout

M1 owns architecture, research, local DB and integration contracts; M2 compute/network; M3 IAM/EBS/S3; M4 Docker/deployment; M5 automation/cost; M6 system testing/documentation. All members share integration and demonstration responsibilities; names remain unconfirmed. `app/`, `migrations/`, `tests/`, `docs/` and `evidence/` now contain Phase 03 work. `infra/`, `scripts/`, `docs/adr/` and additional implementation are future work. See [contributions](CONTRIBUTIONS.md) and [AI assistance](AI_ASSISTANCE.md).
