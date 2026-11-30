# Member 2 Phase 03 Alternate Trusted Access Report

**Date:** 2026-11-30 (Africa/Cairo)
**Starting branch commit:** e42e1bbb203dcc3786070ae5a21dca4bbfab9af2
**Outcome:** **BLOCKED — no trusted guest login completed. Phase 03 did not pass. Phase 04 was NOT STARTED. The existing instance remains stopped.**

## Scope

This report records the targeted alternate-access preparation and read-only checks requested by the supplied instructions. The current worktree was verified on member-2/aws-compute-networking; the health-gate recovery implementation and its 48 passing scoped tests were already committed and pushed at the starting commit above. No application or AWS configuration was changed during this task.

The exact existing instance was matched privately against the local lifecycle journal and project ownership. AWS credentials succeeded with profile campus-lab, region us-east-1, and expected role voclabs. The instance was stopped. Its encrypted 8 GiB gp3 root volume remains attached and healthy. No EC2 status check was run against the stopped instance.

## Alternate access path findings

### EC2 Instance Connect browser client

The local computer-use inventory surfaced no browser app, so no already-open AWS console session was available through that surface. I did not open a login page, request credentials or MFA, or attempt console authentication.

The live instance AMI was identified as an AL2023 standard image. AWS documents that EC2 Instance Connect is preinstalled on AL2023 standard AMIs. AWS also documents that the EC2 console browser client requires inbound SSH from the Region-specific EC2 Instance Connect managed prefix list and the ec2-instance-connect:SendSSHPublicKey permission. The exact AWS-owned IPv4 prefix list for us-east-1 exists, and the identity-policy simulation returned allowed for SendSSHPublicKey with OS user ec2-user. The existing project security group has only the approved student /32 ingress and no EC2 Instance Connect prefix-list rule. Therefore the browser path would require a temporary TCP/22 rule on the existing exact security group.

No temporary rule was added. The supplied instructions require separate explicit approval for that security-group change, and no such approval has been given. The service prefix-list ID, current source address, security-group ID, and instance ID are withheld.

AWS documents that the browser client checks the guest key against its trusted host-key database; a host-key validation error must not be bypassed. That trusted browser route was not exercised.

### EC2 Serial Console

The account-level Serial Console access check passed. The local ssh, ssh-keygen, and ssh-keyscan tools are available. The identity-policy simulation returned allowed for ec2-instance-connect:SendSerialConsoleSSHPublicKey.

A first bounded ssh-keyscan to the official us-east-1 Serial Console endpoint timed out. A second bounded attempt returned a nonzero exit and no key matching AWS’s published endpoint fingerprint. The endpoint identity was therefore not verified from this workstation. No ephemeral serial public key was submitted and no serial session was opened. No guest host fingerprint or guest public-key block was found in the latest system-log read. The read was timestamped 2026-11-30 00:04:51 UTC; its bootstrap completion marker was also absent. An earlier historical console observation had a marker, so the timestamped current output is kept distinct from that historical observation.

The prepared recovery implementation will verify the regional endpoint fingerprint before sending any temporary serial key. It will not send a key if endpoint verification fails. The AWS Serial Console endpoint fingerprint is not a guest SSH fingerprint. Guest login through Serial Console remains unavailable without the guest’s supported login credentials; no password change or boot interruption is in scope.

## Read-only results

All AWS CLI calls used the explicit campus-lab profile and us-east-1 region, disabled pager output, removed inherited AWS_* overrides, and kept CLI history disabled. Calls used the project AWS wrapper where noted. Identifiers and raw output were kept out of this report and committed evidence.

| Command or tool | Result |
|---|---|
| aws sts get-caller-identity --profile campus-lab --region us-east-1 | PASS; role voclabs; account and identity values withheld. |
| aws ec2 describe-instances --instance-ids <private-journal-target> | PASS; exact owned instance is stopped. |
| aws ec2 describe-security-groups --group-ids <private-journal-group> | PASS; existing SSH ingress exactly matches the current approved /32; no EC2 Instance Connect prefix-list rule exists. |
| aws ec2 describe-managed-prefix-lists --filters Name=owner-id,Values=AWS Name=prefix-list-name,Values=com.amazonaws.us-east-1.ec2-instance-connect | PASS; one official AWS-owned IPv4 list matched. |
| aws ec2 describe-images --image-ids <instance-image> | PASS; AL2023 standard AMI identified; no guest package state inferred from this read. |
| aws ec2 get-serial-console-access-status | PASS; account-level Serial Console access is enabled. |
| aws ec2 get-console-output --instance-id <private-journal-target> --latest | PASS; output parsed in memory only; no guest host-key block or completion marker in the returned timestamped content. |
| Initial aws ec2 get-console-output query projection | FAIL; local CLI ParamValidation from malformed projection; corrected read succeeded. |
| aws ec2 describe-volumes --volume-ids <private-journal-root> and aws ec2 describe-volume-status --volume-ids <private-journal-root> | PASS; encrypted gp3 root remains attached; volume health is ok. |
| aws iam simulate-principal-policy for ec2-instance-connect:SendSSHPublicKey (ec2:osuser=ec2-user) and ec2-instance-connect:SendSerialConsoleSSHPublicKey against the exact instance resource | PASS; both evaluated allowed. This is a policy simulation, not a live key-push or connection test. |
| ssh-keyscan -T 4 -t ed25519,ecdsa,rsa serial-console.ec2-instance-connect.us-east-1.aws; retry ssh-keyscan -T 8 -t ed25519 serial-console.ec2-instance-connect.us-east-1.aws | FAIL; first attempt timed out, retry returned nonzero with no matching published endpoint fingerprint. No key submission followed. |
| Computer-use sky.list_apps() | PASS; no browser app appeared in the local app inventory. No browser login was attempted. |

The SSH private-key ACL and unique match to the exact instance launch key passed. The approved local SSH /32 matched the current public source, and the existing security group contained exactly that SSH rule. The IP and key-pair name are not recorded.

## Cost and restart gate

The updated conservative cost projection is **USD 0.8376** for all journaled historical runtime, the current root-volume age plus 30 additional days of retention, two potential 15-minute windows plus one minute per future start, and a USD 0.15 uncertainty buffer. This remains under the USD 1 cumulative cap. It is an estimate, not billing data or a spend guarantee.

The current dashboard credit and remaining session time are not available to this task. The previous request for fresh dashboard values and explicit approval of one new Phase 03 window remains unanswered. The STS identity call succeeded at collection time, but the configured profile did not expose a credential-expiration timestamp; credential validity must be checked again before any authorized window. The instance was not started. The earlier conditional Phase 04 authorization remains subject to a complete Phase 03 PASS and a fresh remaining-time/credit/cleanup check.

## Result and next action

**Phase 03: BLOCKED.** The browser path is not available through the local computer-use browser inventory and requires a separately authorized temporary EC2 Instance Connect ingress rule. The Serial Console endpoint could not be authenticated from this workstation, so no ephemeral serial key was submitted. The latest system log contains no guest host key. Trusted guest identity, strict SSH, and live guest/bootstrap checks remain incomplete.

**Phase 04: NOT STARTED.** It remains gated on full Phase 03 acceptance. No Phase 04 report was created, no new AWS resources or ingress rules were created, and the instance remains stopped.

The pending fresh restart gate is required before another Phase 03 start. The existing conditional Phase 04 approval can be used only if Phase 03 passes and the fresh time and credit checks preserve the stop/verification margin. If the browser route is selected later, its temporary exact security-group rule needs separate explicit approval before it is created. The Serial Console route remains the no-ingress alternative, subject to successful endpoint fingerprint verification during an authorized window.

## Official references

- [EC2 Instance Connect prerequisites](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-connect-prerequisites.html) — console traffic must be allowed from the Region-specific EC2 Instance Connect prefix list.
- [Connect using EC2 Instance Connect](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-connect-methods.html) — console connection steps and temporary public-key behavior.
- [Install EC2 Instance Connect](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-connect-set-up.html) — AL2023 standard AMI has the package preinstalled.
- [Grant IAM permissions for EC2 Instance Connect](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-connect-configure-IAM-role.html) — SendSSHPublicKey, ec2:osuser, and console describe permissions.
- [AWS-managed prefix lists](https://docs.aws.amazon.com/vpc/latest/userguide/working-with-aws-managed-prefix-lists.html) — regional EC2 Instance Connect managed prefix list identity.
- [EC2 connection troubleshooting](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/TroubleshootingInstancesConnecting.html) — browser-client host-key validation and trusted host-key database.
- [EC2 Serial Console connection](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/connect-to-serial-console.html)

OpenAI Codex assisted with read-only AWS checks, alternate-path preparation, evidence sanitization, and report preparation. No work by other team members is asserted.
