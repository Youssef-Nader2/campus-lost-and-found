# Network recovery and future cleanup

## Operator runbook for the existing M2 resources

The most recent retained result is historical: the instance was stopped, the original single SSH source rule was restored, temporary EC2 Instance Connect ingress/listeners were removed, and the encrypted root volume was retained at `2026-11-30T11:43:35.063410Z`. Phase 05 did not obtain a fresh AWS result. Verify current state before operating. Do not recreate the VPC, subnets, IGW, route tables or EC2 instance. Exact resource IDs and private source data are only in the approved private manifests; match `Project`, `ManagedBy`, phase/run tags, account context, region, subnet and AZ before action. The commands below are an operator reference for a separately authorized future task, not authorization to start/stop or change AWS now.

### Session and identity

Use only the authorized Learner Lab `campus-lab` profile and `us-east-1`. Verify the caller privately and suppress output so account IDs, session names and ARNs do not enter logs:

```powershell
aws sts get-caller-identity --profile campus-lab --output json 1>$null 2>$null
if ($LASTEXITCODE -ne 0) { throw 'campus-lab session unavailable; do not continue' }
```

If the session is expired, use the existing signed-in Learner Lab workflow to refresh it. Do not switch accounts/profiles, paste credentials into chat, save them to the repository, or retry a failed AWS action until current resource state has been reconciled. A failed API response may follow an accepted write.

### Inspect, start and stop

Set `$taskInstanceId` only from the approved private manifest after matching ownership tags; do not paste the identifier into reports. These queries show only state/type/AZ or state:

```powershell
$taskInstanceId = '<existing-instance-id-from-private-manifest>'
aws ec2 describe-instances --instance-ids $taskInstanceId --profile campus-lab --region us-east-1 --query 'Reservations[].Instances[].{State:State.Name,Type:InstanceType,AZ:Placement.AvailabilityZone}' --output table
```

Start only with separate current authorization, confirmed lab session/time/budget and a defined stop deadline. Starting the instance can assign a different ephemeral public IPv4 because no project EIP exists. Inspect the new address privately and update approved DNS/demo notes only if authorized. The existing subnet's public-IP auto-assignment is disabled, and the public route alone does not create a reachable service.

```powershell
aws ec2 start-instances --instance-ids $taskInstanceId --profile campus-lab --region us-east-1 --query 'StartingInstances[].CurrentState.Name' --output text
```

After validation, on any unresolved failure, or before the authorized window ends, stop the instance and independently read the state. Preserve the instance and root volume; never terminate it as part of this runbook.

```powershell
aws ec2 stop-instances --instance-ids $taskInstanceId --profile campus-lab --region us-east-1 --query 'StoppingInstances[].CurrentState.Name' --output text
aws ec2 describe-instances --instance-ids $taskInstanceId --profile campus-lab --region us-east-1 --query 'Reservations[].Instances[].State.Name' --output text
```

Confirm the final query returns `stopped`, and independently verify the encrypted root mapping remains attached. Preserve timestamped sanitized output. A stopped instance still retains and can incur charges for its EBS root volume; consult current prices and the lab dashboard separately.

### SSH source and trusted host identity

The baseline security group allows only SSH TCP/22 from the privately approved `/32`; no HTTP, TCP/5432 or TCP/8001 ingress was present in the final recorded check. Read the authorized source file locally. If the current source no longer matches, stop: switch back to the approved network or obtain a separately scoped authorization before making any temporary source-rule change. Never use broad SSH, a permanent EC2 Instance Connect rule, or weakened host-key checking as a workaround.

Use the signed-in EC2 console to obtain the guest host fingerprint. Do not trust `ssh-keyscan` alone. From the repository root, the helper generates a unique evidence filename under the private `.ssh\campus-lab` directory, prompts for only the fingerprint using a secure input prompt, strips whitespace, validates the format and exact schema, writes UTF-8 without BOM using the directory's restrictive inherited permissions, then calls the runner's acceptance validator. It displays only `PASS` or `FAIL`:

```powershell
$taskAttempt = [guid]::NewGuid().ToString('N').Substring(0, 12)
$taskEvidence = Join-Path (Join-Path $env:USERPROFILE '.ssh\campus-lab') "phase03-guest-fingerprint-$taskAttempt.json"
& .\infra\member-2\write-phase03-fingerprint.ps1 -OutputPath $taskEvidence
if ($LASTEXITCODE -ne 0) { throw 'Trusted fingerprint evidence rejected; do not continue' }
```

Then use the runner's documented strict SSH flow and pinned known-host identity. Never disable strict checking, expose the fingerprint, commit the JSON file, or include it in a report. Keep the `.ssh\campus-lab` directory and private AWS recovery journal outside Git.

### Safe cleanup and recovery

At completion, reconcile the project by private manifest and exact ownership tags. Remove only temporary EIC ingress by its recorded exact rule, restore the exact original SSH source, stop temporary listeners, verify the instance is stopped, and verify the root volume is preserved. Check each outcome with a separate read-only query. On a failed/timed-out write, stop and reconcile before retrying; do not blindly repeat or automatically roll back. Never remove the instance, VPC or retained root volume as part of Phase 03/04 cleanup. Network/storage deletion requires separate authorization and coordinated data-retention approval from M3/M4/M5/M6. See the phase-specific reports and [evidence index](evidence-index.md).

The network is currently present. This document is **not** authorization to delete or change it. The script stores project IDs and a step journal in the local sibling `member2-phase02-local/manifest.json`; a sanitized project-only copy exists in the private repository's [phase evidence](../../evidence/member-2/phase-02/project-manifest.json). If an apply fails, times out or is interrupted, stop all dependent writes. Compare each resource's exact `Name`, `Project=CampusLostAndFound`, `ManagedBy=Member2`, `Phase=02`, `Environment=learner-lab`, `RunId=m2p02-60eadb64d10c`, VPC, region, CIDR and associations with the local manifest and AWS describe results. A response failure can occur after AWS accepted a request: search by RunId and reconcile before any retry. Untagged or ambiguous resources require human review; never assume ownership from a name alone. The tool deliberately refuses a second apply when it detects a matching network or existing local manifest. Do not reset, blindly retry or automatically delete.

For a later separately approved cleanup, first coordinate M3/M4 and identify all dependencies and data-retention decisions. Confirm the exact IDs and ownership tags above, plus the approved account/profile and region. Stop/remove only separately authorized project workloads and dependent ENIs; preserve or handle EBS/S3/snapshots under their owners' approved retention plan. Remove the two explicit subnet associations and public default route; remove only the two confirmed project subnets and custom route tables in dependency order. Detach and remove only the confirmed project IGW; then delete the confirmed custom VPC after all dependencies are gone. The VPC's main route table, default SG and default ACL are inherent and are handled by VPC deletion; do not modify or delete the account's pre-existing default VPC, unrelated network resources or lab IAM. Verify resulting project-only inventory and any continuing charges. This is an ordered checklist, not an executed cleanup or a broad deletion command.

According to [AWS VPC documentation](https://docs.aws.amazon.com/vpc/latest/userguide/what-is-amazon-vpc.html), there is no additional charge for a VPC itself; [AWS IGW documentation](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Internet_Gateway.html) says there is no IGW charge, while data transfer by instances may be charged. This phase created no NAT gateway or public IPv4; those and other VPC features can incur charges if added later. Future EC2, public IPv4, EBS, snapshots, S3, data transfer and taxes require a fresh estimate; EBS and S3 may persist after lab sessions. Credit and exact session time were confirmed sufficient by the student but not independently read. Recheck current pricing and monitor the lab dashboard with M5; no free-tier eligibility is assumed.
