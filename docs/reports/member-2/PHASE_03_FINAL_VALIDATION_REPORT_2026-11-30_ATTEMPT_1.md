# Member 2 Phase 03 Final Validation — 2026-11-30 (Attempt 1)

**Outcome: BLOCKED. Phase 03 did not pass, and Phase 04 was not started.**

## Authorization and scope

The latest user instruction superseded the earlier numeric budget prompts and authorized use of the existing project instance for a bounded Phase 03 window, one temporary TCP/22 rule referencing the AWS-owned regional EC2 Instance Connect IPv4 prefix list, and Phase 04 only after a full Phase 03 PASS. A fresh private check found that the machine’s current public source did not match the saved SSH /32. The user then explicitly authorized temporarily changing that one existing SSH rule to the current verified /32 and restoring its original value afterward.

No new instance, volume, IAM resource, application deployment, or unrelated AWS resource was authorized or created. No user dashboard balance was requested under the latest instruction.

## Execution result

The campus-lab profile authenticated as role voclabs. The exact existing project instance was stopped before the attempt. The local private-key ACL and match to the existing lab key pair passed. The saved SSH rule was exact before the change; the AWS-owned regional EIC IPv4 prefix list matched the required name, family and owner.

Dry-run calls passed for the temporary source update, temporary EIC ingress, and the existing-instance start. The existing SSH rule was temporarily updated, the one EIC rule was added, the existing instance was started once, and EC2 health reached ok.

A local runner guard then incorrectly required the security group to have only one inbound rule after adding the authorized EIC rule. At that point the intended inbound state had two rules: the existing SSH /32 rule and the temporary EIC prefix-list rule. The guard stopped the workflow before the manual EC2 Instance Connect browser handoff. No browser connection or guest fingerprint was obtained. Strict SSH, guest OS/cloud-init, Docker, and bootstrap validation did not run, so Phase 03 cannot pass.

The runner also had a report-generation NameError. Its EIC cleanup check returned InvalidSecurityGroupRuleId.NotFound while checking the revoked rule by ID. The independent group-level recheck confirmed the temporary EIC rule was absent, the original SSH /32 was restored, the instance was stopped, and the encrypted gp3 root volume remained attached and preserved. AWS did not deny any attempted operation.

## Cleanup and current state

- Temporary EIC rule absent: **PASS**, independently checked against all inbound rules.
- Original saved SSH /32 restored: **PASS**, still the single inbound rule.
- Existing instance stopped: **PASS**, independently described after cleanup.
- Encrypted 8 GiB gp3 root preserved: **PASS**.
- Phase 04: **NOT STARTED**.

The one authorized Phase 03 start was used. No automatic restart was issued after the local guard failure. A fresh Phase 03 attempt requires a new bounded start authorization after the guard is corrected.

## Commands and sanitized evidence

AWS calls used --profile campus-lab --region us-east-1 --no-cli-pager --output json; inherited AWS environment overrides were removed, metadata fallback disabled, and CLI history checked as disabled. Commands included STS identity, exact-instance and security-group rule describes, modify-security-group-rules for one TCP/22 rule, authorize-security-group-ingress for the scoped EIC prefix list, start-instances, revoke-security-group-ingress by the recorded rule ID, stop-instances, and independent instance, rule, and volume describes. No raw AWS output or sensitive identifiers were saved in the new evidence.

- [Sanitized attempt reconciliation](../../../evidence/member-2/phase-03/direct-console/phase03-attempt-reconciled.json)
- [Post-cleanup live recheck](../../../evidence/member-2/phase-03/direct-console/failure-cleanup-recheck.json)
- [Runner result before report repair](../../../evidence/member-2/phase-03/direct-console/phase03-result.json)
- [Pre-write dry-run evidence](../../../evidence/member-2/phase-03/direct-console/phase03-preflight.json)

The local runner’s Python syntax check passed after its guard and report-writer corrections. No application code or AWS configuration change remains. No software test suite was run. No Phase 05 or merge was performed.

OpenAI Codex assisted with the bounded AWS operations, debugging and sanitized report; no other team member’s work is asserted.
