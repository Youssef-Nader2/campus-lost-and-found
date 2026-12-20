# Three-client MCP demonstration

Use synthetic reports and the same authorized demo identity in Claude, the in-app agent and Codex. The course guide p. 3 requires visible tool calls, a chained agent task, the Claude connector, Codex, and a rejected request. Keep tokens, private configuration and LLM credentials off screen.

For the Windows-managed Learner Lab deployment, run `.\scripts\start-mcp-bonus.ps1` to get the public URL and `.\mcp_bonus\demo\codex-demo.ps1 -LearnerLab` for Codex. Use the `alice` identity in Claude and the agent. After Claude creates the report, the Windows verifier can check that UUID with `.\scripts\check-mcp-bonus.ps1 -VerifyAgent -ReportId <uuid>`. [Windows operations](LEARNER_LAB.md)

## Resume the existing bonus deployment

On the bonus host, preserve the existing checkout, `campus-mcp` project name, runtime directory, database and volume. If the current public hostname has changed after a Learner Lab stop/start, update the existing ACME runtime in place:

```sh
RUNTIME=.local-data/mcp-public
python -m mcp_bonus.deploy.prepare "$RUNTIME" --rehost --host "$CURRENT_BONUS_HOST"
docker compose -p campus-mcp --env-file "$RUNTIME/.env" -f mcp_bonus/deploy/compose.yaml up -d --wait
python -m mcp_bonus.deploy.verify "$RUNTIME"
```

Use the operator-confirmed current DNS name for `CURRENT_BONUS_HOST`. The rehost command replaces the two origin settings in the existing runtime and preserves its credentials. Use the verifier with public trust on port 443. Local-CA results are rehearsal evidence. Update clients to the current URL after TLS and authenticated MCP verification pass. If the LLM key mentioned in the handover is still in use, the account owner should rotate it before the live agent demo.

## Live recording order

1. Add the Claude Web connector for the current `https://HOST/mcp` with the demo user's Bearer authentication. In chat enable the connector and ask it to use `create_report` for a synthetic found item with a unique title, synthetic location, category, description and today's ISO date. Record the returned UUID from the actual tool result.
2. At `https://HOST/agent/`, use that same identity. Ask the in-app agent to search for the unique title and then call `get_report` on the returned UUID. Show tool discovery, both calls and the matching report. Do not ask it to create a replacement.
3. Configure Codex using [the README](../README.md#connect-codex), with the same URL and token supplied to the process. Run `/mcp` to show tool discovery, then ask Codex to search for the title and retrieve the same UUID through `get_report`. Show the two tool calls and the result.
4. In a private operator terminal, run `python -m mcp_bonus.deploy.verify "$RUNTIME" --report-id "$REPORT_ID"` against that UUID. This verifies that the fixture is visible to its owner, absent from the other identity's search, and inaccessible by UUID to the other identity. It also tests missing and invalid tokens, invalid input, and the private application API boundary. Show only sanitized results.

Record date, public HTTPS result, client names, synthetic UUID and tool outcomes. The client run counts only when its actual tool result matches the same UUID. The verifier checks the server and both user scopes. It cannot establish that a particular UI created a row.

## Data boundary

The MCP adapter calls a private FastAPI instance built from the same repository. It uses the same report service, validation and PostgreSQL repository with an owner-scope table. The designated synthetic database and Compose volume isolate the bonus workload from the core deployment. Keep the core site's database out of the bonus configuration. [Architecture](../architecture.mmd)
