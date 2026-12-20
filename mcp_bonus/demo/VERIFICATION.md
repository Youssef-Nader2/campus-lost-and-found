# MCP verification, December 20, 2026

| Check | Observed result |
| --- | --- |
| Local Compose HTTPS and Streamable HTTP | PASS using the existing Nginx profile and its generated test CA. The MCP SDK discovered the three tools. |
| Data path | PASS. A synthetic report was created through MCP, searched and retrieved by UUID. The same report was retrieved after PostgreSQL and the private FastAPI API restarted. |
| Authentication and isolation | PASS locally. Missing and invalid tokens produced 401. Invalid tool input was rejected, the public proxy kept the application API private, and a second token could neither find the report in search nor retrieve it by UUID. |
| Agent loop | PASS for runtime tool discovery and chained search/create with a scripted model and the real local MCP server. |
| Core project regression | 214 passed and 1 skipped using a separate disposable core PostgreSQL database. |
| Existing public deployment | The documented address timed out before TLS. The local Learner Lab profile returned `ExpiredToken`. The handover identifies a separate team member as the owner of the bonus instance. |
| Live three-client workflow | Pending. Needs the current reachable public endpoint, approved demo identities and a signed-in Claude account with custom connector access. December 19 results remain in the handover. |

The rehost and audit-log test suites passed six tests together. No changes were made to the deployed core application, the approved cloud storage, or the existing remote bonus database. [Three-client runbook](THREE_CLIENTS.md) · [Historical deployment handover](../HANDOVER.md)
