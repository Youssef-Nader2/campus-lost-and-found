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
