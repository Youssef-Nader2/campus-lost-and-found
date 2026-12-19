# MCP bonus: status and remaining steps (`feature/mcp-bonus`)

Last updated 2026-12-19. The full guide is in [README.md](README.md). This page says what is done, what is running now, and what is left.

## Done and verified

| Item | Evidence |
|---|---|
| MCP server: 3 tools (2 read, 1 write), typed schemas, Streamable HTTP, per-user tokens, 401 for a missing or wrong token | `deploy.verify` passed against the live URL |
| Public HTTPS on 443 with a real certificate | Caddy + Let's Encrypt (valid until 2027-03-19) at `https://44-211-52-27.sslip.io/mcp` |
| In-app AI agent that discovers tools from the server and chains calls | `https://44-211-52-27.sslip.io/agent/` with `gemini-2.5-flash`: `search_reports` → `create_report`, then no duplicate on a second run |
| **Codex** client | Codex CLI 0.179 ran `search_reports` → `get_report` against the live server and showed the report |
| 401 rejection | [`demo/reject-demo.ps1`](demo/reject-demo.ps1): no token → 401, wrong token → 401 |
| Network hardening on EC2 | Only 22 (admin IP) and 443 open; DB/MCP/API/agent ports not published; containers cannot reach the instance metadata service (IMDSv2, hop limit 1) |
| README, tools table, architecture diagram, `.env.example` files, demo scripts | In this folder |

## What is running now

- **Server:** AWS Learner Lab of the team member who deployed it, `us-east-1`, one `t3.small` Ubuntu 24.04 instance named `campus-mcp-bonus`, with security group `campus-mcp-bonus` and key pair `campus-mcp-bonus`. Only that member's lab can start, stop or SSH into it. The SSH key is on their machine and not in Git.
- **Tokens:** generated on the server in `~/campus/.local-data/mcp-public/mcp_user_tokens` (users `alice` and `bob`). Ask the member who deployed it for a token over a private channel. Never put one in Git, the chat or the video.
- **The Learner Lab stops after about 4 hours.** After a restart the public IP changes, and so do the URL and the certificate name. Redeploy with the new host (README → Deploy), update the URL in Claude and Codex, and update the "Deployed endpoint" table in the README.

## Left to do

1. **Claude custom connector (portability, 2 marks).** "Add custom connector" was greyed out on the first account tried. That means either a free account that already has one custom connector (remove the old one) or a Team/Enterprise account where only the Owner can add connectors. Use an account that can add one, then follow [README → Connect Claude](README.md#connect-claude-custom-connector). If no team member can, ask the teaching team to approve an alternative client before the deadline (Bonus guide p. 3).
2. **Demo video (1 mark, together with the README and diagram).** Follow the [checklist](README.md#demo-video-checklist-bonus-guide-p-3): the agent page, Claude, Codex (`demo/codex-demo.ps1`) and the 401 scene (`demo/reject-demo.ps1`). Hide every token.
3. **Rotate the Gemini API key** before submission, because the current one was shared in a chat. Make a new key in Google AI Studio, delete the old one, then on the server write the new key into `~/campus/.local-data/mcp-public/llm_api_key` (`chmod 644` first) and run `docker compose -p campus-mcp --env-file .local-data/mcp-public/.env -f mcp_bonus/deploy/compose.yaml up -d --force-recreate agent`.
4. **Team records:** add real names and contributions to `CONTRIBUTIONS.md`, get an independent review, then open a PR from `feature/mcp-bonus` into `main`.
5. **Clean up after grading:** terminate the instance, then delete the security group and the key pair (Bonus guide p. 2, "Cost control").
