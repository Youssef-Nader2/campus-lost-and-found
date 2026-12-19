# Milestone C Phase 01 — IAM verification

**Status: PASS.** On 2026-12-19 at 18:43:32 UTC, the same verified `LabRole` session in the deployed app container made both requests. [Sanitized live transcript](../../evidence/milestone-c/phase-01/live-verification.txt)

| Check | Observed result |
| --- | --- |
| Runtime identity | **LabRole**. Boto3 selected the EC2 instance-profile provider (`iam-role`). STS confirmed an assumed-role session for the selected instance, whose attached `LabInstanceProfile` contains LabRole. |
| Allowed action | **PASS.** S3 `HeadObject`, authorized by `s3:GetObject`, returned HTTP 200 with PNG content type and a 1,351-byte object. |
| Denied action | **PASS.** IAM `GetPolicy` on the first verified customer-managed policy attachment returned HTTP 403 `AccessDenied`. |

## Deployment and test targets

- Fetched `origin/main` at `72a371c` and verified the running container's OCI revision matched it. AWS reported both EC2 checks OK. The operator-scoped application health endpoint returned HTTP 200 and Docker reported healthy app and database containers. The verification branch uses the release's guarded scripts, including the closeout fix for run records without a tunnel PID. [AWS redeployment report](../aws-release/AWS_REDEPLOYMENT_REPORT.md)
- The allowed request is signed S3 `HeadObject`, which requires `s3:GetObject`. The script resolves the retained synthetic PNG's object key with a read-only query on its exact acceptance report ID. A successful result requires HTTP 200, PNG content type and positive size. [S3 HeadObject reference](https://docs.aws.amazon.com/boto3/latest/reference/services/s3/client/head_object.html)
- The denial candidate is the read-only `iam:GetPolicy` metadata operation on a current customer-managed attachment of LabRole. Member 3 found this read restricted during the IAM review, and Member 4 recorded a live `AccessDenied` for the same operation from the app runtime. If a candidate is allowed, the script records that outcome and tries another verified attachment or the same project's `s3:GetBucketPolicyStatus` configuration read. [IAM review](../member-3/PHASE_02_REPORT.md), [Member 4 live result](../../evidence/member-4/phase-03/live-results.json), [IAM GetPolicy reference](https://docs.aws.amazon.com/IAM/latest/APIReference/API_GetPolicy.html)

## Live demonstration for Member 3

Run from the verification branch in PowerShell 7 on the operator workstation. It needs the active local `campus-lab` profile, the private project manifest and SSH key, and the saved trusted ED25519 host identity.

```powershell
pwsh -NoProfile -File .\scripts\verify-aws-iam.ps1 -PreflightOnly
pwsh -NoProfile -File .\scripts\verify-aws-iam.ps1
```

The second command repeats preflight, opens the guarded validation window, then uses strict SSH to run the read-only checks in the deployed app container. The same boto3 session supplies the credentials for STS, S3 and IAM. The script requires the EC2 metadata provider (`iam-role`) and checks that the STS assumed-role name is `LabRole` and that the session belongs to the selected EC2 instance. The operator profile is used on the workstation for the guarded infrastructure workflow. The container receives resource selectors and the check code over SSH. [Boto3 credential providers](https://docs.aws.amazon.com/boto3/latest/guide/credentials.html)

During the discussion, explain that the signed photo metadata read exercises the permission needed to read an existing report photo. Reading IAM policy metadata requires a separate authorization. A PASS requires a live AWS denial code from the same verified LabRole session. Credential failures, missing resources and connectivity errors leave the denial check incomplete.

The script prints UTC timestamps, outcomes, AWS action names, HTTP statuses and the denial code. On completion, it runs the guarded stop, then rechecks the stopped state and saved SSH-only ingress. If it reports incomplete closeout, the same operator can retry from the verification branch after checking the private run record.

```powershell
pwsh -NoProfile -File .\scripts\stop-aws.ps1 -StopPreexistingInstance '-Confirm:$false'
```

## Validation notes

- The initial STS check returned `ExpiredToken` before any AWS write. The student refreshed the local profile, and a fresh preflight verified the instance, profile association, required IMDSv2, the SSH-only security group, and the private bucket's versioning and Block Public Access settings. [Initial preflight output](../../evidence/milestone-c/phase-01/preflight.txt)
- The instance was already running at fresh preflight. The guarded start used temporary operator-scoped ingress and refreshed the application's ephemeral public origin. The health checks and IAM demonstration used the existing deployment and synthetic photo. The verification issued read-only application data and AWS policy requests. Phase 02 remains unopened.
- At 18:44:08 UTC, closeout verified EC2 stopped, the exact SSH-only ingress baseline restored and the private run record removed. A fresh read at 18:44:38 UTC independently confirmed the stopped state, the profile association, IMDSv2 and the ingress baseline. The procedure used existing cloud resources and made no IAM changes. [Live transcript](../../evidence/milestone-c/phase-01/live-verification.txt), [Independent closeout check](../../evidence/milestone-c/phase-01/closeout-check.txt)

## Remaining risks

- Learner Lab sessions expire. The operator needs an active session through start, verification and closeout.
- The verification is pinned to the documented release and its synthetic fixture. A new release or a missing fixture requires reconciling the target before claiming a pass.
- LabRole has broader documented permissions than the application needs. The results apply to the exact requests tested.

The scripts are [the PowerShell demo runner](../../scripts/verify-aws-iam.ps1) and [the in-container verification](../../scripts/deploy/verify_iam_runtime.py).
