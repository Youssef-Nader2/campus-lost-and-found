# Member 2 Phase 03 — Trusted SSH and Bootstrap Completion

**Date:** 2026-11-29
**Outcome:** **PARTIAL — completion blocked**. The last successful live check found the instance stopped and its project configuration verified. Trusted host-key evidence and authenticated bootstrap/runtime validation have not been obtained.

## Authorization and budget gate

The previously confirmed student and instructor/team approvals cover the existing Phase 03 instance, its encrypted root volume and restricted SSH rule, the cumulative USD 1 Phase 03 cap, and the instruction to stop and preserve the instance. The user previously reported USD 50 available and 2 hours 47 minutes remaining on the Learner Lab dashboard. Those are historical readings, not fresh values for this follow-up. A fresh balance/session reading and explicit authorization for this additional bounded validation restart were not provided, so no restart was made.

The account identity call succeeded through profile `campus-lab` in `us-east-1`; only the expected role name `voclabs` was recorded. The instance ID, security-group ID and root-volume ID supplied by the brief matched the private journal and live project ownership tags. Project network IDs matched the committed Phase 02 manifest. No account ID, source address, credential, token, raw ARN, private key, public key or host fingerprint was recorded.

## Live state and configuration

At 2026-11-29 15:08:54 UTC, a final independent read confirmed exactly one instance for the expected ID, matching project ownership tags and Phase 02 network, with state **stopped** and no instance profile. The existing root volume is the expected attached, encrypted 8 GiB gp3 volume. The existing security group still has only TCP 22 from the locally approved current `/32`; the address itself is not recorded. The private key ACL and unique match to the existing lab key pair passed local checks.

A later post-push read-only recheck returned `ExpiredToken`; its combined STS/instance-read script did not retain which of those calls failed, and no newer state is claimed. No AWS write or restart occurred after the successful 15:08 UTC check. If a refreshed console check finds this exact instance running, use **EC2 > Instances > select `<redacted-instance-id>` > Instance state > Stop instance**, then verify `Stopped`. Do not terminate it.

The EC2 `userData` value matched the repository's `bootstrap-al2023.sh` bytes. This verifies only the configured payload. A cloud-init `finished` line was present in the console log, but it does not prove the user-data script succeeded or that Docker is installed or running.

No AWS resource write, restart, serial-console session, `ssh-keyscan`, SSH login, user-data change, IAM change, or application deployment was performed in this follow-up. No public application, admin or database endpoint was tested.

## Console parsing and host-key result

The installed AWS CLI is 2.42.5. Its local `get-console-output --help` listed `--latest` and `--no-latest`. The first help attempt returned a Windows error because `cat` was not on the child PATH; retrying with the already-installed Git for Windows `usr/bin` on that child PATH succeeded. No software was installed.

The [AWS CLI command reference](https://docs.aws.amazon.com/cli/latest/reference/ec2/get-console-output.html) says the CLI decodes the API console-output blob. The validator receives the JSON-parsed `Output` string and does not base64-decode it again. I queried cached and latest output with JSON, then queried latest with text. Both JSON responses were 10,775 characters and had no SSH host-key fingerprint block, public-key block, or SHA256 marker. Both contained a cloud-init completion marker. The text result had the same non-empty line content as JSON but included 104 extra blank lines from CR/LF rendering; the runtime therefore stays on JSON. Raw console output was never saved.

The prior recovery report records that an earlier console request failed with CLI exit 255; subsequent cached/latest requests succeeded. The [AWS fingerprint procedure](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/connection-prereqs-general.html) identifies the trusted fingerprint block in console output. No trusted fingerprint or host key was found in the current API responses, so no host-key comparison was possible in this follow-up. The separate AWS Console **Actions > Monitor and troubleshoot > Get system log** screen was not opened.

## Out-of-band path assessment

The SSM read returned zero managed-node records, and the instance has no profile, so Session Manager is not currently usable. The read-only account status says EC2 Serial Console access is enabled. IAM policy simulation returned `allowed` for `ec2-instance-connect:SendSerialConsoleSSHPublicKey` and `ssm:StartSession`; policy simulation is not a live authorization or connection test.

AWS documentation says the Linux EC2 Serial Console requires the instance to be running and allows boot-log monitoring without an OS password; logging in to Linux for troubleshooting requires a password-based user. The configured bootstrap does not set an OS password. Given the enabled account setting and simulated permission, Serial Console is a plausible trusted way to read boot messages after a bounded restart, but no session was attempted. See [Serial Console access requirements](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configure-access-to-serial-console.html) and [instance-state prerequisites](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-serial-console-prerequisites.html).

## Commands and results

The following read-only AWS calls used the explicit profile and region, with `--no-cli-pager --output json`; inherited AWS environment overrides were removed, metadata fallback was disabled and configured endpoint overrides were ignored. Outputs containing sensitive identifiers were parsed in memory and reduced to the results below.

| Command | Result |
| --- | --- |
| `aws --version` | PASS — AWS CLI 2.42.5. |
| `aws sts get-caller-identity` | PASS — expected role `voclabs`; account ID and ARN withheld. |
| `aws ec2 describe-instances --instance-ids <redacted-instance-id>` | PASS — one matching project instance; stopped; tags and project network match. |
| `aws ec2 describe-volumes --volume-ids <redacted-data-volume-id>` | PASS — encrypted 8 GiB gp3 root attached to the expected instance. |
| `aws ec2 describe-security-groups --group-ids <redacted-project-security-group-id>` | PASS — the only ingress remains TCP 22 from the locally approved current `/32`; address withheld. |
| `aws ec2 get-console-output --instance-id <redacted-instance-id> --query Output` | PASS — cached JSON output read; no trusted fingerprint/key block. |
| `aws ec2 get-console-output --instance-id <redacted-instance-id> --latest --query Output` | PASS — latest JSON output read; same host-key result. |
| `aws ec2 get-console-output --instance-id <redacted-instance-id> --latest --query Output --output text` | PASS — same non-empty line content as JSON, with 104 extra blank lines. |
| `aws ec2 describe-instance-attribute --instance-id <redacted-instance-id> --attribute userData --query UserData.Value` | PASS — configured user data matches the local bootstrap file; payload not recorded. |
| `aws ssm describe-instance-information --filters Key=InstanceIds,Values=<redacted-instance-id>` | PASS — zero managed-node records. |
| `aws ec2 get-serial-console-access-status` | PASS — account-level access enabled. |
| `aws iam simulate-principal-policy --policy-source-arn arn:aws:iam::<redacted-account>:role/voclabs --action-names ec2-instance-connect:SendSerialConsoleSSHPublicKey ssm:StartSession` | PASS — both simulated decisions `allowed`; account ID redacted; this was not a connection attempt. |
| Post-push read-only STS/instance-state recheck | BLOCKED — `ExpiredToken`; the successful 15:08 UTC state check above is the last verified state. |

All service calls included `--profile campus-lab --region us-east-1`. The help command is local CLI inspection, not an AWS service call. No start, launch, terminate, delete, permission update, or serial-key submission command was issued. An earlier preflight's EC2 vCPU quota read was denied with `AccessDeniedException`; it remains unknown and was not bypassed.

## Cost, tests and delivery

The previous journaled running intervals total about 501.6 seconds. At the illustrative rates in the [cost plan](../../member-2/ec2-cost-and-stop-plan.md), estimated known charges through the 2026-11-29 14:54 UTC investigation were about USD 0.00444 for compute, ephemeral IPv4 and retained storage. A conservative cumulative projection that adds 60 seconds per previous start, one further 15-minute validation window, the existing storage age, 30 additional retention days and a USD 0.15 unknown-charge buffer was USD 0.80178. These are estimates, not billing data or a hard cap; retention beyond the modeled 30 days, tax, transfer, price changes and other charges can increase spend.

Local verification passed 47 unit tests, Python AST parsing for five files, `ruff check --select F`, bootstrap `bash -n`, `git diff --check`, and added-line scans for credentials, private keys, account IDs, raw ARNs, emails and IP/fingerprint values in documentation/evidence. Ruff's default style check still reports 221 E701/E702 one-line-style findings across the compact existing modules; the same check at the prior branch head reported 236, so this change reduced that count by 15. No F-rule issues remain.

The implementation, sanitized evidence and as-built/handoff updates were committed and pushed normally to `member-2/aws-compute-networking` as `6d7633c510c60ac55eb5e84c0e078dd1304c83ff`. Remote head matched that commit before this report was committed separately. The report's final commit is on the same branch and its SHA is given in the delivery response. No PR, main merge, other-branch edit, force push, or Phase 04 work was performed. Earlier reports and evidence were preserved.

## One next action

Provide a fresh Learner Lab dashboard balance and remaining session time, and explicitly authorize one bounded restart of this exact stopped instance under the existing cumulative USD 1 limit. The approved scope would use the enabled EC2 Serial Console only to read boot logs and obtain the instance host-key fingerprint, compare any scanned host key to that trusted output, then use strict SSH with the existing local key to run the scoped OS, cloud-init, filesystem and Docker checks. Stop and independently verify the instance immediately afterward or on any failure/deadline; preserve it and never terminate it. No new resources, IAM changes, user-data changes, or public application ingress are included. The cumulative estimate for this validation and 30 further storage days is about USD 0.802 under the listed assumptions, not a guarantee.
