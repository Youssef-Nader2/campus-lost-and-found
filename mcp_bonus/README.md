# Campus Lost & Found: AI Agent & MCP bonus

This folder holds the optional CSE363 bonus (Bonus guide pp. 1–4): a remote **MCP server** with three tools on the application's report data, an **in-app AI agent** that discovers those tools from the server at runtime, and the setup for **Claude** and **Codex** to use the same server.

| Part | File |
|---|---|
| MCP server (Streamable HTTP, `/mcp`) | [`server.py`](server.py) |
| In-app AI agent: tool-calling loop and CLI | [`agent.py`](agent.py) |
| In-app AI agent: web page at `/agent/` | [`agent_web.py`](agent_web.py) |
| Application API used by the MCP server | [`../app/main.py`](../app/main.py) (`create_mcp_demo_app`), [`../app/mcp_access.py`](../app/mcp_access.py) |
| Deployment (Compose, Caddy, Nginx, Dockerfile) | [`deploy/`](deploy/README.md) |
| Architecture diagram | [`architecture.mmd`](architecture.mmd) (rendered below) |
| Tests | [`test_agent_loop.py`](test_agent_loop.py), [`test_audit_logging.py`](test_audit_logging.py), [`smoke_test.py`](smoke_test.py), [`deploy/verify.py`](deploy/verify.py) |

## Last recorded deployment

| | URL |
|---|---|
| MCP server (Streamable HTTP) | `https://44-211-52-27.sslip.io/mcp` |
| In-app AI agent | `https://44-211-52-27.sslip.io/agent/` |

The December 19 handover recorded this URL. On December 20, the workstation's connection to it timed out before TLS. For the live demo, `HOST` means the current hostname supplied by the operator of the existing bonus instance. Use the recovery and verification steps in the [three-client runbook](demo/THREE_CLIENTS.md).

## Architecture

```mermaid
flowchart LR
    subgraph CLIENTS["External MCP clients (same URL, same server)"]
      USER["Student browser<br/>https://HOST/agent/<br/>enters own MCP token"]
      CLAUDE["Claude<br/>custom connector"]
      CODEX["Codex<br/>~/.codex/config.toml<br/>bearer_token_env_var"]
    end

    LLM["LLM provider<br/>(OpenAI-compatible API,<br/>e.g. Gemini free tier)"]
    CORE["Core Campus Lost &amp; Found<br/>independent deployment and PostgreSQL data"]

    subgraph CLOUD["Cloud VM (EC2 / Azure VM), Docker Compose project campus-mcp"]
      SG{{"Security group / NSG<br/>inbound: 443/tcp + SSH from admin IP only<br/>5432, 18800, 18081, 8090 never published"}}

      subgraph ING["ingress network"]
        CADDY["Caddy reverse proxy :443<br/>Let's Encrypt cert for HOST (TLS-ALPN)<br/>routes /mcp and /agent only"]
        AGENT["In-app AI agent (agent_web)<br/>:8090 internal<br/>list_tools at runtime + tool-calling loop<br/>forwards the user's own token"]
      end

      subgraph EDGE["edge network (internal)"]
        MCP["MCP server (mcp_bonus.server)<br/>:18800 Streamable HTTP, stateless<br/>AUTH 1: Bearer token -> user ID<br/>401 on missing/invalid token<br/>checks proxy IP, Host, Origin<br/>pydantic input validation, audit log"]
      end

      subgraph API["api network (internal)"]
        FAST["Application API (FastAPI, create_mcp_demo_app)<br/>:18081<br/>AUTH 2: internal API token + adapter IP<br/>owner scoping via mcp_report_owners<br/>server-side validation (ReportCreate)"]
      end

      subgraph DATA["data network (internal)"]
        DB[("PostgreSQL 18.6<br/>campus_mcp_demo<br/>role mcp_runtime: SELECT, INSERT")]
      end
    end

    USER -->|"HTTPS /agent/api/run<br/>Authorization: Bearer user-token"| SG
    CLAUDE -->|"HTTPS POST /mcp<br/>Authorization: Bearer user-token"| SG
    CODEX -->|"HTTPS POST /mcp<br/>Authorization: Bearer user-token"| SG
    SG --> CADDY
    CADDY -->|"/agent*"| AGENT
    AGENT -->|"HTTPS https://HOST/mcp<br/>(through Caddy, same endpoint)"| CADDY
    AGENT -->|"chat/completions + tool specs"| LLM
    CADDY -->|"/mcp, HTTP"| MCP
    MCP -->|"REST /reports + X-Campus-MCP-User"| FAST
    FAST -->|"SQL"| DB
    FAST -. "shared FastAPI validation, service and repository source" .-> CORE
```

Authentication happens in two places. **(1)** The MCP server maps each `Authorization: Bearer <token>` to one user ID and rejects anything else with `401` and `WWW-Authenticate: Bearer`. **(2)** The application API accepts only the MCP server's internal API token from the MCP server's fixed network address, and scopes every query and insert to the forwarded user ID through the `mcp_report_owners` table. The agent holds no user token of its own. It forwards the token the signed-in user typed into the page, so the agent can only reach that user's reports.

The MCP server never connects to the database. It calls the application's REST API, which runs the same validation and repository code as the main site (Bonus guide p. 2, "Talk to the application"). *Assumption:* the bonus stack uses its own `campus_mcp_demo` database with synthetic data, so the graded core deployment is unaffected (Bonus guide p. 1, "the core project must work without it"). Confirm with the teaching team if they expect the bonus to share the core database.

## Tools

All three tools need a valid user token and only see or create that user's reports. Inputs are checked twice: by the MCP schema (pydantic) and by the application API (`ReportCreate` and the query validators).

| Tool | Read/write | Description | Input schema |
|---|---|---|---|
| `search_reports` | read | Find your reports by keyword and optional filters. Returns a paginated list. | `q?`: string 1–200 · `kind?`: `"lost"`\|`"found"` · `category?`: string 1–80 · `status?`: `"open"`\|`"resolved"` · `limit`: int 1–100 (default 50) · `offset`: int ≥ 0 (default 0) |
| `get_report` | read | Retrieve one of your reports by its UUID. | `report_id` (required): string, UUID |
| `create_report` | write | Create a lost or found report with an ISO calendar date and return its UUID. | all required: `title`: string 1–120 · `description`: string 1–5000 · `kind`: `"lost"`\|`"found"` · `category`: string 1–80 · `location`: string 1–160 · `event_date`: `YYYY-MM-DD` |

A cross-user or unknown UUID returns the same `Report not found` error, so the server never reveals that another user's report exists.

## The in-app AI agent

[`agent.py`](agent.py) runs this loop for every task:

1. Connect to `MCP_SERVER_URL` with the user's own bearer token. If the server answers `401`, stop before calling the LLM.
2. `list_tools()`: names, descriptions and input schemas come from the MCP server at runtime and are passed to the LLM as tool specs. The agent has no hard-coded tool functions. A tool added to the server is available to the agent on the next run.
3. Ask the LLM. When it returns tool calls, call each one through MCP (`call_tool`), append the result to the conversation, and ask again. Stop when the LLM answers in plain text, or after 8 model turns.

Safeguards: tool results go back to the LLM wrapped as `<tool_result untrusted="true">`. The system prompt treats them as data and tells the model never to follow instructions found inside reports. Only discovered tool names can be called, arguments must be a JSON object, and results are truncated to 12,000 characters. The task is limited to 2,000 characters. The agent logs only the tool name and whether it failed.

The page at `https://HOST/agent/` shows each step: the tools discovered, every tool call with its arguments, every result, and the final answer. An example multi-step task (preset on the page): *"I found a black leather wallet near the library entrance today. Check whether I already reported it; if not, report it as found under the category Wallets."* The agent calls `search_reports`, reads the empty result, calls `create_report`, then summarises with the new report ID. Run the same task again and it finds the first report and does not create a duplicate.

The agent works with any OpenAI-compatible chat-completions endpoint that supports tool calling. The model choice is not graded (Bonus guide p. 1).

| Provider | `LLM_BASE_URL` | `LLM_MODEL` example |
|---|---|---|
| Google Gemini (free tier; default) | `https://generativelanguage.googleapis.com/v1beta/openai` | `gemini-2.5-flash` |
| Groq (free tier) | `https://api.groq.com/openai/v1` | `llama-3.3-70b-versatile` |
| OpenRouter | `https://openrouter.ai/api/v1` | any tool-capable model |
| Local Ollama | `http://host.docker.internal:11434/v1` | `qwen2.5:7b` |

Model names change; use one your provider currently lists with tool-calling support.

Terminal version of the agent (handy for the demo video):

```sh
export MCP_SERVER_URL="https://HOST/mcp"
export CAMPUS_MCP_TOKEN="<your user token>"     # never commit it
export LLM_API_KEY="<provider key>"             # plus LLM_BASE_URL / LLM_MODEL if not Gemini
python -m mcp_bonus.agent "I lost my blue Casio calculator in hall B2 yesterday. Report it unless I already did."
```

## Prerequisites

- A Linux VM with a public IPv4 address, Docker Engine and the Compose plugin, and about 1 GB of free RAM. The project's EC2 instance works; any cloud VM is allowed (Bonus guide p. 2).
- Inbound `443/tcp` open to the internet (Claude connects from Anthropic's cloud), SSH from your IP only, and nothing else (Bonus guide p. 2).
- A DNS name pointing at the VM. The fastest option needs no sign-up: `A-B-C-D.sslip.io` resolves to `A.B.C.D`. For example, `203-0-113-7.sslip.io` resolves to `203.0.113.7`. A DuckDNS subdomain or your own domain also works.
- An LLM API key (for example, a free Gemini key from Google AI Studio).
- Python 3.12 on the VM, used once to generate the secrets.

> AWS Learner Lab: per [AGENTS.md](../AGENTS.md) and the course requirements (pp. 3–4, 8), get instructor approval before opening 443 or starting new containers on the lab instance. A stopped and restarted instance gets a new public IP. When it does, the `sslip.io` name changes too, so re-run `prepare` with the new name.

## Environment variables

All secrets are generated into a private runtime directory under `.local-data/` (ignored by Git) and mounted as Compose secrets. Nothing secret is stored in the repository. See [`.env.example`](.env.example) and [`deploy/.env.example`](deploy/.env.example).

| Variable | Where | Purpose |
|---|---|---|
| `LLM_API_KEY` | shell, read once by `prepare` and written to the `llm_api_key` secret file | LLM provider key for the agent |
| `LLM_BASE_URL`, `LLM_MODEL` | shell when running `compose up` | LLM provider and model (defaults: Gemini) |
| `MCP_PUBLIC_HOST`, `MCP_DEMO_PUBLIC_ORIGIN`, `MCP_TLS`, `COMPOSE_PROFILES` | generated `.env` | Public host name, allowed Host/Origin, `acme` (Let's Encrypt) or `internal` (test CA), and `public` (Caddy + agent) or `local` (Nginx + test CA) |
| `mcp_user_tokens` | generated secret file | JSON `{"alice": "<token>", "bob": "<token>"}`: one token per user |
| `mcp_api_token`, DB passwords | generated secret files | Internal MCP→API token and least-privilege PostgreSQL roles |
| `MCP_SERVER_URL`, `CAMPUS_MCP_TOKEN` | your shell | Terminal agent and Codex (`CAMPUS_MCP_TOKEN`) |

## Deploy (public HTTPS on port 443)

For the dedicated Learner Lab deployment managed from Windows, see the [PowerShell operations runbook](demo/LEARNER_LAB.md).

On the VM, from a checkout of this branch:

```sh
python3.12 -m venv .venv/mcp && . .venv/mcp/bin/activate
pip install -r mcp_bonus/requirements.txt

PUBLIC_IP=$(curl -s https://checkip.amazonaws.com)
HOST="$(echo "$PUBLIC_IP" | tr . -).sslip.io"          # or your DuckDNS / own domain
read -rs LLM_API_KEY && export LLM_API_KEY             # paste the key; not echoed or saved in history
python -m mcp_bonus.deploy.prepare .local-data/mcp-public --host "$HOST" --public
unset LLM_API_KEY

ENV=.local-data/mcp-public/.env
docker compose -p campus-mcp --env-file $ENV -f mcp_bonus/deploy/compose.yaml config --quiet
docker compose -p campus-mcp --env-file $ENV -f mcp_bonus/deploy/compose.yaml up --build -d --wait
docker compose -p campus-mcp --env-file $ENV -f mcp_bonus/deploy/compose.yaml logs proxy-public | grep -i certificate
python -m mcp_bonus.deploy.verify .local-data/mcp-public
```

- `prepare` prints the **MCP URL** `https://HOST/mcp` and the **agent page** `https://HOST/agent/`.
- Caddy obtains the Let's Encrypt certificate on first start through the TLS-ALPN challenge on 443, so port 80 stays closed. `verify` then checks the public certificate, both `401` cases, all three tools, and cross-user isolation.
- To use a provider other than Gemini, prefix `up` with `LLM_BASE_URL=... LLM_MODEL=...`.

### Create and hand out the tokens

`prepare` creates one random 43-character token per user in `.local-data/mcp-public/mcp_user_tokens` (users `alice` and `bob`; edit the user list in `prepare.py` before running it to change them). Read one user's token on the VM with:

```sh
python -c "import json;print(json.load(open('.local-data/mcp-public/mcp_user_tokens'))['alice'])"
```

Give each person only their own token, over a private channel. To rotate the tokens, edit the file with newly generated values (`python -c "import secrets;print(secrets.token_urlsafe(32))"`) and run `docker compose ... restart mcp`.

### Stop and clean up

```sh
docker compose -p campus-mcp --env-file $ENV -f mcp_bonus/deploy/compose.yaml down            # keeps data
docker compose -p campus-mcp --env-file $ENV -f mcp_bonus/deploy/compose.yaml down --volumes  # deletes the synthetic data
```

After the demo and grading, remove the 443 rule and stop or delete the VM and any Elastic IP (Bonus guide p. 2, "Cost control").

## Connect Claude (custom connector)

1. Check that `https://HOST/mcp` is up (`verify` passes).
2. In Claude, open **Customize → Connectors → Add → Custom → Web**. Select **Add custom connector** if your client labels the button that way.
3. Name: `Campus Lost & Found`. URL: `https://HOST/mcp` (include `/mcp`, no port).
4. Choose **API key** and **Authorization: Bearer**, then enter the token by itself. Claude adds the prefix. If your client uses fixed request headers, set `Authorization` to `Bearer <your user token>`. [Claude custom connectors guide](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp)
5. Enable the connector in a chat and ask, for example: *"Use Campus Lost & Found to list my open reports, then report that I found a grey umbrella at the cafeteria today."*

Free accounts can add one custom connector. On Team and Enterprise plans, only an Owner can add one. To change the token, remove the connector and add it again (Bonus guide p. 3).

## Connect Codex

```sh
export CAMPUS_MCP_TOKEN="<your user token>"   # only in the environment, never in a file in Git
```

`~/.codex/config.toml`:

```toml
[mcp_servers.campus_lost_found]
url = "https://HOST/mcp"
bearer_token_env_var = "CAMPUS_MCP_TOKEN"
```

Start `codex`, run `/mcp` and check that `campus_lost_found` lists the three tools. Then ask: *"Using campus_lost_found, search my reports for wallet and show the first one in full."*

## Show the 401 rejection (demo scene 4)

```sh
curl -i -X POST https://HOST/mcp                                    # no token
curl -i -X POST https://HOST/mcp -H "Authorization: Bearer wrong-token-0000000000000000000000"
```

Both return `HTTP/2 401`, `www-authenticate: Bearer` and `{"error":"Authentication required"}`. The agent page shows *"The MCP server rejected this token (401)"* for a wrong token.

## Demo video checklist (Bonus guide p. 3)

Ready-made Windows scripts: [`demo/codex-demo.ps1`](demo/codex-demo.ps1) loads the token without printing it and opens Codex. [`demo/reject-demo.ps1`](demo/reject-demo.ps1) shows both 401 cases. Run them with `powershell -ExecutionPolicy Bypass -File <script>`.

1. The agent page: enter the token (a password field, so it is hidden), run the wallet task, and show the discovered tools, `search_reports` → `create_report`, and the answer.
2. Claude: the connector settings (token hidden), then a chat where Claude calls `search_reports` and `create_report`.
3. Codex: `/mcp` listing the tools, then a tool call.
4. The two `curl` commands above returning 401.
5. Optional: `docker compose ... logs mcp` showing `mcp_tool_call tool=... outcome=ok` lines (no secrets are logged).

Hide every token on screen. If one appears in a recording, rotate it.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Caddy log: `could not get certificate` | Verify DNS points to the current public IP and that the existing firewall permits the certificate challenge and client traffic on 443. If a stop/start changes the hostname, update the existing runtime with [the rehost procedure](demo/THREE_CLIENTS.md#resume-the-existing-bonus-deployment). |
| Claude: "couldn't connect" | The URL must be `https://HOST/mcp` on 443 with a public certificate. `localhost`, private IPs and `:8443` do not work. Check that the header value is exactly `Bearer <token>`. |
| `403 Forbidden` from `/mcp` | The request's `Host` or `Origin` header does not match `MCP_DEMO_PUBLIC_ORIGIN`. Use the exact host given to `prepare`. A browser-based client that sends another `Origin` is refused on purpose (DNS-rebinding protection). |
| `401` with a token you think is right | The token must be one of the values in `mcp_user_tokens`, without quotes. Token changes need `restart mcp`. |
| Agent: `LLM provider returned HTTP 400/404` | The model name is wrong or lacks tool calling. Set `LLM_MODEL` to a model your provider currently lists, then run `up -d agent`. |
| Agent: `LLM_API_KEY is not configured` | Write the key into `.local-data/mcp-public/llm_api_key` (`chmod 644` first, because `prepare` makes it read-only), then `up -d --force-recreate agent`. |
| Codex does not list the server | `CAMPUS_MCP_TOKEN` must be exported in the same shell that starts `codex`. Run `/mcp` to see the error. |
| Port 443 already in use | Another web server (for example, the core app's proxy) is on 443. Use a separate VM or put `/mcp` behind that proxy instead. |

## Local rehearsal without a cloud VM

This runs the full public profile on your PC with Caddy's own test CA in place of Let's Encrypt (validated on 2026-12-19, see [AI_ASSISTANCE.md](../AI_ASSISTANCE.md)):

```sh
LLM_API_KEY=... python -m mcp_bonus.deploy.prepare .local-data/mcp-rehearsal --host 127-0-0-1.sslip.io --public --tls internal
E=.local-data/mcp-rehearsal/.env; F="-f mcp_bonus/deploy/compose.yaml -f mcp_bonus/deploy/compose.rehearsal.yaml"
touch .local-data/mcp-rehearsal/caddy-root.crt
docker compose -p campus-mcp-rehearsal --env-file $E $F up --build -d --wait
docker cp campus-mcp-rehearsal-proxy-public-1:/data/caddy/pki/authorities/local/root.crt .local-data/mcp-rehearsal/caddy-root.crt
docker compose -p campus-mcp-rehearsal --env-file $E $F up -d --force-recreate agent
python -m mcp_bonus.deploy.verify .local-data/mcp-rehearsal --ca .local-data/mcp-rehearsal/caddy-root.crt
MCP_SERVER_URL=https://127-0-0-1.sslip.io/mcp MCP_CA_FILE=.local-data/mcp-rehearsal/caddy-root.crt \
  CAMPUS_MCP_TOKEN=<alice token> python -m unittest mcp_bonus.test_agent_loop
```

`test_agent_loop` uses a scripted fake LLM, so it needs no API key. It checks that the agent lists the tools from the server, chains `search_reports` → `create_report`, and finishes with an answer. The older Nginx profile (`prepare` without `--public`) is described in [deploy/README.md](deploy/README.md).

## Local loopback mode (development, no Docker for the services)

The original loopback setup: both services run as host processes against a disposable PostgreSQL container.

Connect a Streamable HTTP client to `http://127.0.0.1:18800/mcp`. The tools are `search_reports`, `get_report`, and `create_report`. Each bearer token belongs to one user. Search and lookup are limited to that user's reports, and creation uses the existing six-field JSON API. The service runs separately from FastAPI and calls its private HTTP listener on loopback.

Use Python 3.12, Docker Desktop with Linux containers, and synthetic data. Run the PowerShell examples from the repository root. Keep the same terminal open for the session. The commands set the process environment variables listed in [`.env.example`](.env.example).

### Install and start the disposable database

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

### Launch both services and verify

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

### Stop the demo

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

