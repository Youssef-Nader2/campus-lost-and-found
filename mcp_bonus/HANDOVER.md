# MCP bonus: status and remaining steps (`feature/mcp-bonus`)

The full guide is in [README.md](README.md). This page lists only what is done and what is left.

## Done in code and validated locally

- [x] MCP server: 3 tools (`search_reports`, `get_report` read; `create_report` write), typed schemas, Streamable HTTP at `/mcp`, `401` + `WWW-Authenticate: Bearer` for a missing or invalid token, one token per user, server-side validation, per-user scoping in the application API, audit log without secrets.
- [x] In-app AI agent: `agent.py` (loop + CLI) and `agent_web.py` (page at `/agent/`). Calls `list_tools()` on every run (no hard-coded tools), loops through tool calls up to 8 model turns, treats tool results as untrusted data, and forwards the user's own token.
- [x] Public deployment profile: Caddy on 443 with an automatic Let's Encrypt certificate (TLS-ALPN, so only 443 is open), routing `/mcp` and `/agent*`. `prepare.py --public --host <name>` sets it up.
- [x] Local rehearsal of the public profile (Caddy test CA): `deploy.verify` passed, the agent page and API passed, a discover → search → create → answer run in the agent container passed, and `test_agent_loop` plus `test_audit_logging` passed (5 tests).
- [x] README (tools table, environment variables, deploy, tokens, Claude steps, Codex snippet, troubleshooting) and architecture diagram.

## Left: needs a person, an account or approval

1. **Pick the VM and get approval.** AWS Learner Lab needs instructor approval for 443 and new containers (course pp. 3–4, 8). The team's Azure VM is an alternative if it is still running and allowed.
2. **Get an LLM key** (for example, a free Gemini key from Google AI Studio).
3. **Deploy:** follow [README → Deploy](README.md#deploy-public-https-on-port-443) with a host such as `A-B-C-D.sslip.io`, then check that `verify` passes against the real certificate.
4. **Connect Claude** ([steps](README.md#connect-claude-custom-connector)) and **Codex** ([snippet](README.md#connect-codex)) with a user token.
5. **Record the demo video:** follow the [demo checklist](README.md#demo-video-checklist-bonus-guide-p-3) and hide every token.
6. **Replace `HOST`** in the README with the real deployed URL, record the names and the review in `CONTRIBUTIONS.md`, and open a PR into `main`.
7. **Clean up** after grading: remove the 443 rule and stop the VM and any Elastic IP.
