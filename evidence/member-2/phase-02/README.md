# Phase 02 evidence index

Collected 2026-11-29 using only the `campus-lab` profile and `us-east-1`; every AWS operation included `--profile campus-lab --region us-east-1 --no-cli-pager --output json`. Child environments discarded inherited AWS settings and disabled instance-metadata and configured endpoint overrides. The user confirmed required approvals, sufficient credit/session and the approved lab profile; exact amounts and expiry are not independently known. No credentials, account IDs, identity output, unrelated resource IDs or personal addresses are stored here. The repository was confirmed private before project-only IDs were recorded.

| Evidence | Actual result |
| --- | --- |
| [Preflight script](preflight.py), [sanitized results](preflight.json) | STS role `voclabs`, available zones, no relevant tags or CIDR overlap; all inventory reads exit 0. VPC Service Quotas read returned `AccessDeniedException`, exit 254; the quota is unknown. |
| [Plan 1](plan-1.json), [plan 2](plan-2.json) | Both read-only runs exited 0, agreed, and found the proposal clear before creation. |
| VPC permission probe | `aws ec2 create-vpc --cidr-block 10.0.0.0/16 --dry-run --profile campus-lab --region us-east-1 --no-cli-pager --output json` returned `DryRunOperation`, exit 254. |
| IGW permission probe | `aws ec2 create-internet-gateway --dry-run --profile campus-lab --region us-east-1 --no-cli-pager --output json` returned `DryRunOperation`, exit 254. |
| [Project manifest](project-manifest.json) | Exact successful project-only apply/wait command arguments and exit codes. Separate dry-runs were repeated by the apply script. Successful probes do not guarantee permission for other operations. |
| [Post inventory](post-inventory.json), [post validation](post-validation.json) | Independent project-specific describe calls exited 0 and the recorded configuration checks passed; not a connectivity test. |
| [Post-plan 1](post-plan-1.json), [post-plan 2](post-plan-2.json) | Both read-only runs exited 0, agreed and detected the existing project network, so apply would stop rather than create a duplicate. |
| [Local validation](local-validation.json) | CIDR containment/non-overlap, Markdown links, sensitive-pattern scan, six synthetic validator tests and Mermaid source inspection passed. No Mermaid or Graphviz renderer was available. |

Before/after account-level aggregate counts changed from 1 to 2 VPCs, 6 to 8 subnets, 1 to 4 route tables, 1 to 2 IGWs, and 1 to 2 security groups, matching this creation plus the inherent main route table and default SG. No content comparison of unrelated resources was made. The writable manifest also remains outside the Git worktree. The exact read-only and apply implementation is in [`infra/member-2`](../../../infra/member-2/README.md). Mermaid and Graphviz renderers were unavailable; no rendered diagram or screenshot is claimed.

Sources consulted with native `mcp__aws_knowledge__aws___search_documentation`: [AWS VPC pricing overview](https://docs.aws.amazon.com/vpc/latest/userguide/what-is-amazon-vpc.html), [AWS IGW routing and pricing](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Internet_Gateway.html), and [VPC pricing](https://aws.amazon.com/vpc/pricing/). Documentation is not evidence of account state.
