# Dedicated Learner Lab verification, December 20, 2026

| Check | Observed result |
| --- | --- |
| AWS inventory and installation | The active `campus-lab` profile initially listed no dedicated bonus instance. A separate Ubuntu 24.04 `t3.small` in `us-east-1` passed both EC2 status checks. Its 20 GiB gp3 root volume was encrypted. |
| SSH and ingress | The SSH public host key was obtained through the authenticated EC2 console output and pinned to the instance alias. Strict SSH succeeded. The dedicated security group was attached only to the bonus instance and allowed TCP 22 from the operator's `/32` and TCP 443 publicly. No instance profile was attached. |
| Public transport and isolation | The remote agent page returned HTTP 200. The MCP endpoint used publicly trusted TLS and Streamable HTTP on 443. An unauthenticated request returned HTTP 401. Caddy was the only published Compose service. |
| Live data and authorization | Through the public endpoint, the verifier discovered all three tools, created, searched and retrieved fixture `27c15d3e-46e5-495a-810b-ac93979af7bf`, rejected missing and invalid tokens and invalid inputs, and confirmed that the second identity could neither search for nor retrieve the report. The private reports API returned 404 at the public boundary. |
| Codex | Codex CLI used the same public MCP endpoint and `alice` identity. Real `search_reports` and `get_report` results both contained the fixture UUID above. Only those two tools were enabled for the session. |
| Gemini and Claude | The agent page was reachable. Live Gemini tool chaining requires a Gemini key configured by the lab operator. Claude opened at its sign-in page. The Claude-created fixture and the matching three-client run are pending the signed-in connector setup and Gemini test. |
| Regression check | A separate disposable loopback PostgreSQL database backed the core suite. It passed 214 tests with one skip. The MCP unit run passed seven tests with one environment-dependent skip. |

The dedicated database contains synthetic bonus data. This evidence omits credentials, resource IDs and the operator IP. The bonus instance was left running for the manual demonstration.

The Gemini setup follow-up tested pasted values with whitespace, quotes and a dotted authorization-key shape. Windows PowerShell 5.1 passed a synthetic invalid key through pinned SSH to the provider probe. Google returned HTTP 400, and the secret file was unchanged. Positive validation and agent tool execution require the operator's real Gemini key.

[Windows operations](LEARNER_LAB.md) · [Three-client recording](THREE_CLIENTS.md)
