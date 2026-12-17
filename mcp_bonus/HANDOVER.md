# MCP Bonus Handover Guide (`feature/mcp-bonus`)

This document hands over the optional **CSE363 Project Bonus: AI Agent & MCP Integration (10 marks)** from the current state on `feature/mcp-bonus` (pushed commit `4192b0c`) to the next teammate.

> **Current state:** A major and technically demanding portion of the bonus is already complete — including the Streamable HTTP MCP server, per-user authentication and data-ownership isolation, security hardening and audit logging, and the isolated Docker Compose HTTPS reverse-proxy stack. The remaining work builds on top of this foundation: the **in-app AI agent**, **public HTTPS domain with a valid TLS certificate on port 443**, **Claude & Codex live verification**, **final README/diagram updates**, and **demo video**.

---

## 1. What Is Already Completed (Do Not Rewrite)

- **MCP Streamable HTTP server** ([`mcp_bonus/server.py`](server.py)):
  - Exposes 3 tools over Streamable HTTP (`/mcp`):
    - `search_reports` (read) — search/filter/paginate the authenticated user's reports.
    - `get_report` (read) — retrieve a single report by UUID scoped to the authenticated user.
    - `create_report` (write) — create a new lost/found report via the 6-field JSON API.
  - Calls the FastAPI HTTP API (never accesses PostgreSQL directly).
  - Enforces `Authorization: Bearer <token>`, returns `401` with `WWW-Authenticate: Bearer` on missing/invalid tokens, validates peer/Host/Origin headers, and writes sanitized stderr audit logs (`mcp_tool_call` / `mcp_request_rejected`) without logging secrets or payloads.
- **Private FastAPI entry points & per-user ownership** ([`app/main.py`](../app/main.py), [`app/mcp_access.py`](../app/mcp_access.py), [`20261217_01_mcp_report_owners.py`](../migrations/versions/20261217_01_mcp_report_owners.py)):
  - Opt-in `create_mcp_app` (loopback) and `create_mcp_demo_app` (Compose demo) modes.
  - Per-user ownership scoping via `mcp_report_owners` so one user cannot read another user's reports.
  - Standard public/admin web app remains untouched and rejects the reserved `X-Campus-MCP-User` header.
- **Isolated Docker Compose HTTPS stack** ([`mcp_bonus/deploy/`](deploy/README.md)):
  - Digest-pinned `compose.yaml`, hardened `Dockerfile`, Nginx TLS reverse proxy (`nginx.conf`, `https.conf`) exposing only `/mcp`, least-privilege DB roles (`mcp_migrator`, `mcp_runtime`), `prepare.py`, and `verify.py`.
- **Local verification & secret review**:
  - Recorded in [`AI_ASSISTANCE.md`](../AI_ASSISTANCE.md): 215 app tests, 3 MCP audit-logging tests, loopback smoke test, manual MCP Inspector checks, and local Docker Desktop HTTPS rehearsal on `https://127.0.0.1:18443/mcp` (including persistence across container recreation).
  - Secret audit confirmed no credentials, private keys, real `.env` files, or raw AWS IDs are committed.

---

## 2. Remaining Tasks to Complete the 10-Mark Bonus

### Step 1 — Instructor Approval & Scope Check (Course pp. 3–4, 8; Bonus PDF pp. 1–2)
- [ ] Obtain instructor approval before opening `443/tcp` on AWS EC2 or deploying new containers on the Learner Lab instance.
- [ ] Confirm with the team/teaching staff whether the EC2 MCP container should talk to the **existing core app API/database** (Bonus PDF p. 1–2) or remain on the isolated `campus_mcp_demo` database.

### Step 2 — Build the Application AI Agent (2 marks — Bonus PDF §1, §4, §5.1)
- [ ] Add an AI agent inside the application (e.g., a dedicated route/UI or CLI/service connected to FastAPI) using any allowed LLM provider (free tier such as Gemini/Groq or a local model).
- [ ] **Dynamic tool discovery**: The agent must connect to the MCP server at runtime and call `list_tools()` — **do not hard-code tool functions** inside the agent.
- [ ] **Real multi-step tool-calling loop**: Implement a bounded loop (decide → call MCP tool → read result → continue) that completes a task requiring **at least two chained tool calls** (e.g., `search_reports` to check for duplicates, then `get_report` or `create_report`).
- [ ] **Prompt-injection hygiene**: Treat tool results and user-supplied report text as untrusted data; instruct the model not to follow instructions embedded inside returned report fields.
- [ ] Keep LLM API keys and MCP bearer tokens in environment variables only (document in `.env.example`, never commit `.env`).

### Step 3 — Deploy Remotely on Port 443 with a Real Domain & Valid Certificate (part of 3 marks — Bonus PDF §3, §8)
> **Critical blocker to fix before Claude testing:**  
> `mcp_bonus/deploy/prepare.py` currently generates a **self-signed test CA (`ca.crt`)** for an IPv4 address. **Claude connects from Anthropic's cloud and rejects self-signed certificates, raw private IPs, and non-443 ports.**

- [ ] Point a real domain or free subdomain (e.g., **DuckDNS**) to the EC2 instance's public IPv4 address.
- [ ] Terminate HTTPS on **port 443** with a **valid, publicly trusted TLS certificate** (e.g., Let's Encrypt via Caddy or Certbot + Nginx) serving `https://<your-domain>/mcp`.
- [ ] Update `MCP_DEMO_PUBLIC_ORIGIN` (and Nginx/Caddy config) to match `https://<your-domain>` (no `:8443` or custom port).
- [ ] Verify network security on EC2:
  - Security group exposes only `443/tcp` (plus SSH from your allowed IP).
  - PostgreSQL (`5432`) and MCP (`18800`) ports remain unpublished.
  - Container access to EC2 instance metadata (IMDS) is blocked.
  - Core application and its database remain healthy.
- [ ] Run an end-to-end check against `https://<your-domain>/mcp`, including a `401` check for a missing/invalid bearer token.
- *(Note: If the Learner Lab EC2 instance stops and restarts, its public IPv4 may change — update the DNS A-record to the new IP before demoing.)*

### Step 4 — Connect & Verify Claude and Codex (2 marks — Bonus PDF §5.2, §5.3)
- [ ] **Claude Custom Connector**:
  1. In Claude connector settings, add a custom connector with URL `https://<your-domain>/mcp`.
  2. Configure fixed header authentication: `Authorization: Bearer <user-token>`.
  3. Enable it in a conversation and run a prompt that triggers your MCP tools.
- [ ] **Codex MCP Client**:
  1. Export the token in the shell (`export CAMPUS_MCP_TOKEN="<user-token>"`) — never write the token directly in `config.toml`.
  2. Add to `~/.codex/config.toml`:
     ```toml
     [mcp_servers.campus_lost_found]
     url = "https://<your-domain>/mcp"
     bearer_token_env_var = "CAMPUS_MCP_TOKEN"
     ```
  3. Start Codex, run `/mcp` to verify the server and its 3 tools appear, and invoke a tool.

### Step 5 — Finalize README, Architecture Diagram, and Demo Video (1 mark — Bonus PDF §6, §9)
- [ ] Update [`mcp_bonus/README.md`](README.md) to include all required deliverables from Bonus PDF §6:
  - Deployed MCP URL (`https://<your-domain>/mcp`).
  - Complete **Tools table** (tool name, description, typed input schema, read/write).
  - How to run and test the **AI Agent**.
  - **Claude custom connector** setup steps.
  - **Codex `config.toml` snippet** (using `bearer_token_env_var`, no token value).
  - **Troubleshooting notes**.
- [ ] Update [`mcp_bonus/architecture.mmd`](architecture.mmd) (and the embedded diagram in `mcp_bonus/README.md`) to explicitly match Bonus PDF Figure 1 (p. 1) & §6:
  - Application, **AI Agent**, MCP Server, Cloud infrastructure (**EC2, Security Group, Reverse Proxy**), all **three external clients (App AI Agent, Claude, Codex)**, and **where authentication happens**.
- [ ] Record the **Demo Video** (tool calls clearly visible, **all tokens/secrets hidden**) showing all 4 required scenes:
  1. The app's AI agent completing a multi-step task through the MCP server.
  2. Claude using the custom connector.
  3. Codex using the MCP server.
  4. One request rejected (`401`) for a missing or invalid token.

### Step 6 — Cleanup, Team Sign-off, and Merge
- [ ] After evaluation/recording, remove temporary EC2 security-group rules and stop/clean up AWS resources to avoid charges (Bonus PDF §3).
- [ ] Complete independent teammate review and fill in real student names, contributions, and reviewer sign-offs in [`CONTRIBUTIONS.md`](../CONTRIBUTIONS.md).
- [ ] Commit all remaining changes on `feature/mcp-bonus`, push to `origin/feature/mcp-bonus`, and open a Pull Request into `main` (do not force-push).

---

## 3. Final Pre-Submission Self-Check (Bonus PDF §9, p. 4)

- [ ] MCP server has at least 3 tools, including read (`search_reports`, `get_report`) and write (`create_report`).
- [ ] Each tool has a clear name, description, and typed input schema.
- [ ] Server is deployed remotely over HTTPS on **port 443** with a **valid certificate** using Streamable HTTP.
- [ ] Requests without a valid token are rejected (`401`), and this is shown in the demo video.
- [ ] Tools are scoped per user, and inputs are validated on the server.
- [ ] The in-app AI agent discovers tools dynamically from the MCP server and completes a multi-step task.
- [ ] The same MCP server works from the app's AI agent, Claude, and Codex.
- [ ] README includes setup, deployment, tools list, Claude steps, Codex snippet, and troubleshooting.
- [ ] Architecture diagram and demo video are included.
- [ ] No secrets are committed; `.env.example` is provided and up to date.
