# Phase 01 evidence provenance

Collected 2026-11-29. The [sanitized JSON](aws-inventory.json) is the actual read-only AWS CLI inventory, not an as-built record. Raw responses were held only in the local process and reduced to counts, safe metadata and the role name. All calls returned exit code 0. Child environments removed inherited AWS credential/profile overrides, used `AWS_EC2_METADATA_DISABLED=true` and disabled the pager. No default profile or metadata fallback was used. Each command below was invoked with `--profile campus-lab --region us-east-1 --no-cli-pager --output json`; exact JMESPath projections and argument lists are in the [inventory script](aws-inventory.py), used to produce the recorded output. Do not run the unfiltered commands in a way that logs raw account data.

| Check | Actual command operation and additional arguments |
| --- | --- |
| identity | `aws sts get-caller-identity`; role extracted in memory only |
| AZs | `aws ec2 describe-availability-zones --filters Name=state,Values=available` |
| VPCs and CIDRs | `aws ec2 describe-vpcs` |
| subnets | `aws ec2 describe-subnets` |
| route tables | `aws ec2 describe-route-tables` |
| gateways | `aws ec2 describe-internet-gateways` |
| security groups | `aws ec2 describe-security-groups` |
| instances | `aws ec2 describe-instances` |
| key metadata | `aws ec2 describe-key-pairs` |
| offerings | `aws ec2 describe-instance-type-offerings --location-type availability-zone --filters Name=instance-type,Values=t3.small` |
| size metadata | `aws ec2 describe-instance-types --instance-types t3.micro t3.small t3.medium` |
| public image | `aws ec2 describe-images --owners amazon --filters Name=name,Values=al2023-ami-2023*-kernel-*-x86_64 Name=state,Values=available Name=is-public,Values=true` |
| lab profile | `aws iam get-instance-profile --instance-profile-name LabInstanceProfile` |

Instance offerings and metadata do not prove launch capacity or permission. STS authentication and read access do not prove write permissions. The native `mcp__aws_knowledge__aws___search_documentation` documentation tool was invoked successfully for [internet gateway routing](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Internet_Gateway.html), [T3 instances](https://aws.amazon.com/ec2/instance-types/t3/), and [IMDSv2 on AL2023](https://docs.aws.amazon.com/linux/al2023/ug/imdsv2.html). The VPC result states that public subnets route through an internet gateway, private subnets do not, and IPv4 internet access also needs a public IPv4 address. The tool also returned the [AWS public IPv4 pricing announcement](https://aws.amazon.com/blogs/aws/new-aws-public-ipv4-address-charge-public-ip-insights/). These are documentation results, not account-resource evidence.

AI assistance: OpenAI Codex assisted with the phase's research, read-only checks and documentation. The human team remains responsible for review, approvals, deployment and independent verification.
