# Learner Lab MCP operations

Run these commands in PowerShell from the `feature/mcp-bonus` checkout.

| Task | Command |
| --- | --- |
| Start or resume and print the current URLs | `.\scripts\start-mcp-bonus.ps1` |
| Check public HTTPS, ingress rules and Compose services | `.\scripts\check-mcp-bonus.ps1` |
| Create and verify a fresh synthetic fixture through MCP | `.\scripts\check-mcp-bonus.ps1 -VerifyTools` |
| Verify the three MCP tools and the Gemini-backed agent together | `.\scripts\check-mcp-bonus.ps1 -VerifyAgent` |
| Confirm the agent finds a particular synthetic report | `.\scripts\check-mcp-bonus.ps1 -VerifyAgent -ReportId <uuid>` |
| Open Codex with the live URL and the demo identity | `.\mcp_bonus\demo\codex-demo.ps1 -LearnerLab` |
| Stop, remove the operator SSH rule and retain data | `.\scripts\stop-mcp-bonus.ps1` |

The launcher uses the `campus-lab` profile in `us-east-1` and selects the dedicated `campus-mcp-bonus` instance and its exclusively attached security group. Keep the dedicated SSH key and the ED25519 host key from that instance's authenticated AWS console output in `%LOCALAPPDATA%\CampusMcpBonus` as `operator-ed25519` and `known_hosts`. The known-host entry uses the instance ID as its alias so strict host-key checking continues across public IPv4 changes.

Run `.\scripts\start-mcp-bonus.ps1 -Install` once on a newly provisioned Ubuntu 24.04 bonus host, or when deliberately deploying a new committed revision. The host needs Docker, Compose v2, and Python 3 venv support. The installer transfers the current committed tree and initializes the private synthetic runtime on the dedicated host. It preserves the database volume and credentials on later launches. With `-SetGeminiKey`, the launcher prompts for a masked value and sends it over pinned SSH standard input to the private agent secret file.

Copy the key value in [Google AI Studio](https://aistudio.google.com/api-keys), then paste it at the masked prompt. The launcher accepts dotted authorization keys and strips surrounding whitespace or a matching pair of quotes. It discovers stable Flash and Flash-Lite models using the key, tries Flash-Lite first, and requires both a function call and a successful tool-result follow-up through the OpenAI-compatible endpoint. Only then does it persist the working model and key. On an already running deployment, `-SetGeminiKey` recreates only the agent service. [Gemini Models API](https://ai.google.dev/api/models) · [Gemini OpenAI-compatible API](https://ai.google.dev/gemini-api/docs/openai)

Each start updates the operator SSH rule to the detected IPv4 `/32`, refreshes the `sslip.io` hostname if it changed, and waits for the publicly trusted HTTPS responses. The agent and Codex launcher use the current URL automatically. Update the Claude custom connector if the hostname changes. Use the `alice` demo identity in Claude and the agent to match the identity used by the Windows verifier and Codex launcher. Follow the [client and recording steps](THREE_CLIENTS.md).

The provisioned layout uses one small EC2 instance with encrypted root storage and no instance role. Only HTTPS and the operator's SSH rule are exposed. Stop after the discussion. The stopped instance retains the encrypted EBS volume and its storage charges.

[Sanitized live evidence](LEARNER_LAB_EVIDENCE.md)
