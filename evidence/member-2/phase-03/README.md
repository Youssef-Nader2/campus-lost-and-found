# Phase 03 evidence — blocked before provisioning

**Historical snapshot:** the subsequent recovery created one instance and stopped it; see the [current recovery evidence](recovery/README.md). This original preflight record is preserved for provenance.

The student authorized one `t3.small`/encrypted gp3/public IPv4, a $1 Phase 03 limit, and stopping rather than terminating after validation or before expiry. The credit and session-time entries were placeholders; the supplied local key and authorized-source files did not exist on two checks. Therefore key permissions, key match, source validation and budget/session sufficiency remain blocked. No secret, source address, public endpoint, account ID or key material is recorded here.

| Evidence | Actual result |
| --- | --- |
| [First preflight](preflight-first.json) | Sanitized first attempt; the SG aggregate encountered a local `TypeError` on an untagged resource. The bug was corrected; no AWS writes occurred. |
| [Corrected preflight](preflight.json), [script](preflight.py) | Actual rechecks using `campus-lab` and `us-east-1`: expected role and Phase 02 network checks passed, no competing project network/Phase 03 instance/SG observed, `t3.small` offered in the AZ, official AL2023 candidate found. EC2 vCPU quota read returned `AccessDeniedException`, exit 254. |
| [SG dry-run](security-group-dry-run.json) | `create-security-group --dry-run` returned `DryRunOperation`, exit 254; this is one permission probe, not a created SG or proof of launch authorization/capacity. Exact future tag permissions were not tested. |
| [Local prerequisites](local-prerequisites.json) | Both supplied files absent; no key permission, key-match or source-IP check could run. Actual credit/session values were not supplied. |
| [Read-only scaffold plan](plan-result.json) | Exit 0 for network/duplicate preflight; key, budget and SSH were not checked and apply is not implemented. |
| [Local validation](local-validation.json) | Twelve synthetic safeguard tests passed; bootstrap shell syntax passed; the incomplete compute scaffold refused `--apply` as designed. |

All AWS calls used `--profile campus-lab --region us-east-1 --no-cli-pager --output json`, cleared inherited AWS environment overrides, disabled metadata fallback and ignored configured endpoint overrides. The native `mcp__aws_knowledge__aws___search_documentation` tool returned [AL2023 Docker guidance](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-docker.html), [EC2 host-key verification guidance](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/connection-prereqs-general.html), [T3 pricing](https://aws.amazon.com/ec2/instance-types/t3/), and [gp3 pricing example](https://docs.aws.amazon.com/emr/latest/ManagementGuide/emr-plan-storage-compare-volume-types.html). Documentation is not live account evidence.
