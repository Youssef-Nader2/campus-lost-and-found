# Member 2 Phase 03 Direct Access Report

**Date:** 2026-11-30 (Africa/Cairo)
**Starting branch commit:** c371f5d27d966529951ae31764ca7ae365092b21
**Outcome:** **BLOCKED — Phase 03 did not pass. Phase 04 was NOT STARTED. The existing instance remains stopped.**

## Scope and current state

This report follows the supplied direct-console instructions. The Member 2 branch and linked worktree were clean at the starting commit. Prior authorization for the project instance, the existing approved SSH source, one t3.small instance, and the conditional Phase 04 scope remains in force. The new temporary EC2 Instance Connect ingress rule and a fresh Phase 03 start window have not been separately approved.

The latest targeted read-only readiness evidence, collected at 2026-11-30 01:02:10 UTC, matched the private journal to the exact project-owned instance and confirmed state stopped. Credentials worked with profile campus-lab in us-east-1 and role voclabs. The local key ACL and match to the exact instance launch key passed; the current approved source matched the existing exact SSH /32 rule. The encrypted gp3 root volume remains attached and healthy. Resource IDs, account identity, key name, IP, and fingerprints are withheld.

Prior current-path checks are preserved in [alternate-access readiness evidence](../../../evidence/member-2/phase-03/alternate-access/readiness.json) and the [alternate trusted-access report](PHASE_03_ALTERNATE_ACCESS_REPORT.md). The evidence showed an updated cumulative cost estimate of USD 0.8376 for historical runtime, the root volume through 30 additional days, two potential 15-minute windows plus one minute per start, and a USD 0.15 uncertainty buffer. It is an estimate, not a billing value or guarantee.

## Console access gate

The local computer-use inventory did not surface a browser app. No AWS console sign-in or manual connection was attempted. The user must be ready in the signed-in EC2 console before a bounded window if the browser-based connection needs a manual handoff.

Read-only checks identified the exact instance AMI as AL2023 standard. AWS documents EC2 Instance Connect as preinstalled on AL2023 standard AMIs. The official AWS-managed IPv4 prefix list for EC2 Instance Connect in us-east-1 exists and matched its expected AWS owner and name. The existing project security group has the approved SSH /32 rule and does not reference that prefix list. The EC2 console browser connection therefore requires a temporary inbound TCP/22 rule on this exact existing security group.

The read-only IAM policy simulation returned allowed for ec2-instance-connect:SendSSHPublicKey with OS user ec2-user. The actual AWS call was not attempted; simulation is not proof that a live console connection will succeed. The browser client’s trusted host-key check was not exercised. No temporary ingress rule was added because the supplied instructions require separate explicit approval for it.

The account-level Serial Console check was enabled. The identity-policy simulation returned allowed for ec2-instance-connect:SendSerialConsoleSSHPublicKey. Local ssh, ssh-keygen, and ssh-keyscan were present. The first bounded scan of the regional Serial Console endpoint timed out; a second returned nonzero without a key matching AWS’s published endpoint fingerprint. No ephemeral serial public key was sent and no serial session was opened. The latest system-log read had no guest host fingerprint/public-key block and no bootstrap completion marker; an earlier historical observation of a marker is retained separately.

The system-log read returned timestamp 2026-11-30 00:04:51 UTC. Its first query projection failed with local ParamValidation; a corrected read succeeded. Raw console content was parsed in memory only and was not saved.

## Commands and results

AWS commands used the explicit campus-lab profile and us-east-1 region, disabled pager output, removed inherited AWS_* overrides, and kept CLI history disabled. The project Python wrapper supplied common profile and output arguments to exact-target API calls.

| Command or tool | Result |
|---|---|
| aws sts get-caller-identity | PASS; role voclabs; identity values withheld. |
| aws ec2 describe-instances --instance-ids <private-journal-target> | PASS; exact project-owned instance is stopped. |
| aws ec2 describe-security-groups --group-ids <private-journal-group> | PASS; exact approved SSH /32 rule present; EC2 Instance Connect rule absent. |
| aws ec2 describe-managed-prefix-lists --filters Name=owner-id,Values=AWS Name=prefix-list-name,Values=com.amazonaws.us-east-1.ec2-instance-connect | PASS; AWS-owned regional IPv4 prefix list found. |
| aws ec2 describe-images --image-ids <instance-image> | PASS; AL2023 standard image identified. |
| aws ec2 get-serial-console-access-status | PASS; enabled. |
| aws ec2 get-console-output --instance-id <private-journal-target> --latest | PASS after corrected projection; no guest key block or completion marker in that timestamped output. |
| aws ec2 describe-volumes and aws ec2 describe-volume-status | PASS; root remains attached, encrypted gp3; volume health ok. |
| aws iam simulate-principal-policy for SendSSHPublicKey and SendSerialConsoleSSHPublicKey | PASS; both decisions were allowed in simulation only. |
| ssh-keyscan against serial-console.ec2-instance-connect.us-east-1.aws | FAIL; timeout followed by nonzero/no matching published endpoint fingerprint. No key submission followed. |
| Computer-use sky.list_apps() | PASS; no local browser app surfaced. |

The full sanitized results and timestamps are in the linked prior readiness evidence. This report does not duplicate the unchanged network preflight.

## Phase status and missing gate

**Phase 03: BLOCKED.** No direct guest login or trusted guest SSH host identity was obtained. Strict SSH, authenticated OS/cloud-init/Docker checks, and final bootstrap acceptance remain incomplete.

**Phase 04: NOT STARTED.** The previously approved conditional scope applies only after a full Phase 03 PASS and a fresh time/credit check with stop margin.

The Learner Lab dashboard could not be inspected because no signed-in browser app was available through the local computer-use surface. The dashboard’s current available credit and remaining session minutes are therefore unknown. The previous request for fresh values and approval of one new Phase 03 start remains unanswered. The direct-console instructions also require explicit approval for the temporary inbound TCP/22 EC2 Instance Connect prefix-list rule, plus the student ready in the signed-in EC2 console for the manual connection step. No instance start or security-group change is authorized until these missing items are supplied together.

The latest successful STS call confirms credentials worked at its collection time, but the profile did not expose a credential-expiration time. Authentication and session validity must be checked again before any authorized window. Do not retry the failed Serial Console scan repeatedly.

## Official references

- [EC2 Instance Connect prerequisites](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-connect-prerequisites.html) — browser traffic must be allowed from the Regional EC2 Instance Connect prefix list.
- [EC2 Instance Connect methods](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-connect-methods.html)
- [Install EC2 Instance Connect](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-connect-set-up.html) — AL2023 standard AMI support.
- [Grant IAM permissions for EC2 Instance Connect](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-connect-configure-IAM-role.html)
- [EC2 host-key validation troubleshooting](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/TroubleshootingInstancesConnecting.html)
- [EC2 Serial Console connection](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/connect-to-serial-console.html)

No application code or AWS configuration changed, and no new resources, security rules, or Phase 04 work were created. The previous scoped local test run remains 48 passed; this documentation-only update did not rerun tests. UTF-8, diff, and secret checks are recorded with this report’s commit.

OpenAI Codex assisted with read-only verification, evidence review, and this report. No work by other team members is asserted.
