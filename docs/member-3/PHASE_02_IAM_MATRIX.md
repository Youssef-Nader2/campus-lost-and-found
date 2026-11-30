# Member 3 Phase 02 — IAM permissions matrix

**Status: PARTIAL.** This is a sanitized review of the lab-provided role and profile. It does not claim effective least privilege or live S3 authorization. No IAM or EC2 resource was changed, and `LabInstanceProfile` remains unattached to the project instance.

## Observed role and profile

The bounded read completed at **2026-11-30 13:51:04 UTC** in `us-east-1` under the `campus-lab` profile. The exact M2-journal and project-tag matched EC2 instance was stopped, remained in its recorded public subnet and AZ, and had no profile association. Its metadata endpoint was enabled with IMDSv2 required and hop limit 1. Its retained encrypted 8 GiB gp3 root volume and single SSH `/32` ingress summary matched the local project record. The existing `LabInstanceProfile` contains `LabRole`.

The `LabRole` trust policy includes EC2, **52 service principals in total**, and one AWS principal. It has no trust conditions, no permissions boundary, and no inline policies. Seven managed policies are attached. Four AWS managed policy documents were readable; the three customer-managed policy documents returned `AccessDenied` and remain unknown. Review is incomplete.

| Observed policy | Sanitized scope and action summary | Conditions recorded | Review |
| --- | --- | --- | --- |
| `AmazonSSMManagedInstanceCore` | SSM, SSM Messages and EC2 Messages actions; statements include all-resource scope. | None in the reviewed statements. | Read; beyond the photo-runtime design. |
| `AmazonEKSClusterPolicy` | Autoscaling, EC2, Elastic Load Balancing, KMS and IAM actions; statements include all-resource scope. | `iam:AWSServiceName`; `ec2:ResourceTag/eks:eni:owner`. Condition values are intentionally omitted. | Read; broad and unrelated to the photo-runtime design. |
| `AmazonEC2ContainerRegistryReadOnly` | ECR read actions; all-resource scope. | None in the reviewed statement. | Read; unrelated to S3 photo storage. |
| `AmazonEKSWorkerNodePolicy` | EC2, EKS and EKS Auth actions; all-resource scope. | None in the reviewed statement. | Read; beyond the photo-runtime design. |
| Three customer-managed policies | Documents could not be retrieved. Their actions, resources and conditions are unverified. | Unknown. | `iam.get-policy` returned `AccessDenied` for all three. |

The visible policies contain capabilities outside an EC2 photo-runtime role, including SSM management, EKS, EC2/networking, load-balancing, ECR, and IAM service-linked-role actions. Several allow statements use wildcard resources. The inaccessible policy documents could widen this further. The evidence stores AWS-managed policy names, generic labels for unreadable custom policies, resource-scope categories, action names, condition keys/types and error codes; it stores no raw policy response, ARN, account or condition value.

## Actor and permission contract

| Actor | Required/desired action | Resource and condition boundary | Observed lab state | Enforcement and remaining check |
| --- | --- | --- | --- | --- |
| Public website visitor | Use the public application API and receive photos only under the API's agreed authorization rules. | No AWS principal, S3 key, or AWS credential in the browser. | Cloud app and photo authorization are not deployed. | Application authorization and M6 endpoint checks; a private bucket alone does not make a public photo proxy private. |
| Application runtime on EC2 | `s3:GetObject`, `s3:PutObject`, and `s3:DeleteObject` only if adapter compensation requires deletion. | `<approved-bucket-arn>/reports/*`; require TLS (`aws:SecureTransport`). No listing, version deletion, bucket configuration, IAM, or EC2 controls. | No profile is attached. LabRole simulations allowed intended actions, but also allowed outside-prefix and control-plane actions. | Use an approved narrowly scoped runtime role/profile. Then perform live allowed and denied tests against a project bucket and synthetic objects in Phase 04. |
| App administrator | Use the app's reviewed administrative functions. | App authorization only; no AWS access from the UI or app settings. | Existing local admin route is not a cloud IAM principal; deployment remains pending. | Keep app admin and AWS operator roles separate; verify deployed admin protections with M4/M6. |
| Student / infrastructure operator | Perform explicitly approved EC2, EBS, snapshot and S3 setup/recovery tasks; read-only verification. | Exact tagged project resources in the approved region; destructive cleanup and IAM changes require separate scope/approval. | Operator simulation returned `explicitDeny` for `ec2:AssociateIamInstanceProfile` on the exact project instance and `allowed` for `iam:PassRole` to EC2. No real write or dry-run was attempted. | Simulation is not live permission evidence. Use the lab's documented operator path; do not broaden or mutate LabRole to bypass a denial. |
| Backup / maintenance operator | Inspect approved S3 prefixes/versions and create/restore project EBS snapshots when separately authorized. | Separate time-bounded operator role; any bucket listing must be restricted with an `s3:prefix` condition; version deletion is excluded unless specifically approved. | LabRole simulation allowed `s3:ListBucket`, `s3:DeleteObjectVersion`, `ec2:CreateVolume`, and `ec2:CreateSnapshot` on illustrative resources. | These actions are not app permissions and simulations are not an authorization grant. Define and validate the maintenance scope in a later approved phase. |

## Proposed runtime policy — NOT DEPLOYED

The current adapter generates `reports/<32 lowercase UUID hex>/photo`, stores the key in the database, and does not need bucket listing. `GetObject` supports reads, `PutObject` supports uploads, and `DeleteObject` is limited to the adapter's compensating cleanup behavior; under versioning it creates a delete marker rather than removing historical versions. The bucket name is a placeholder and no bucket is known or created in this phase.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "PhotoObjectsInReportsPrefixOnly",
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::<approved-bucket>/reports/*",
      "Condition": {"Bool": {"aws:SecureTransport": "true"}}
    }
  ]
}
```

This example is a design proposal only. Do not attach it to the shared lab role. Keep `s3:ListBucket`, `s3:DeleteObjectVersion`, IAM mutations, `iam:PassRole`, EC2/EBS controls, bucket-policy/versioning changes and public ACL actions out of the application runtime role. If a separately approved maintenance actor requires listing, scope `s3:ListBucket` to the bucket ARN and prefix values `reports/` and `reports/*`; do not add it to the runtime policy.

## Simulation results and interpretation

The runner made **17** successful `iam.simulate-principal-policy` calls against illustrative resource ARNs; no bucket/object was created. Results below are IAM simulator decisions, not live API tests:

| Principal/action group | Simulated result |
| --- | --- |
| LabRole: `GetObject`, `PutObject`, `DeleteObject` on `reports/*` | All `allowed`. |
| LabRole: same three actions outside `reports/*` | All `allowed` — unexpected for the proposed runtime boundary. |
| LabRole: `DeleteObjectVersion`, `ListBucket`, `PutBucketPolicy`, `PutBucketVersioning`, `iam:PassRole`, `ec2:CreateVolume`, `ec2:CreateSnapshot` | All `allowed` on illustrative resource scopes. |
| LabRole: `ec2:AssociateIamInstanceProfile`, `iam:AttachRolePolicy` | `explicitDeny`. |
| Student operator: `ec2:AssociateIamInstanceProfile` on the exact instance | `explicitDeny`. |
| Student operator: `iam:PassRole` to LabRole for EC2 | `allowed` in simulation. |

The simulator result can differ from a live request because of session context, permission boundaries, SCPs, resource policies and other authorization layers. No unexpected allow was rewritten as a deny. AWS also documents that the simulator has limitations and does not replace testing the real request ([IAM policy simulator](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_testing-policies.html)).

## Future live allowed/denied plan

After a separately approved least-privilege role/profile and Phase 04 bucket/object exist:

1. Independently verify the exact instance/profile association and that the intended runtime role is present.
2. From the application runtime, upload, retrieve and delete only a synthetic `reports/<uuid>/photo` object; confirm versioning retains prior data as designed.
3. Attempt a harmless read or write outside `reports/*` and a version-delete/control-plane action using a non-destructive authorization check or controlled test. Record a real IAM denial; do not infer it from network timeout or simulation.
4. Keep bucket listing and bucket configuration out of runtime; verify anonymous access is denied and the bucket remains private.

Until those checks pass, R3 and T6 cloud acceptance remain pending. At the Phase 02 snapshot time, no instance profile was attached because the existing role was broader than the runtime design, its trust relationship was not EC2-only, three policy documents were unreadable, and the page 8 course alternative had not yet been reconciled. This historical attachment gate was superseded by the user approval confirmation and the later verified LabInstanceProfile association. EC2 supports instance-profile association while an instance is stopped, but that fact does not override the policy gate ([EC2 role attachment guide](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/attach-iam-role.html), [AWS CLI association reference](https://docs.aws.amazon.com/cli/latest/reference/ec2/associate-iam-instance-profile.html)).

## Course-brief reconciliation — 2026-11-30

The profile observations and association gate above are the historical Phase 02 review. They are superseded by the later user confirmation of instructor/team project approval and the assignment page 8 AWS Academy alternative. Page 8 allows the pre-provisioned LabInstanceProfile/LabRole path when custom IAM setup is restricted; a separate least-privilege role is not a prerequisite solely for using that alternative. The existing LabInstanceProfile was associated during the later authorized Phase 03 work and verified with fresh reads.

LabRole remains broader than the proposed application runtime scope. It was not modified, and this association is not a least-privilege finding. The three unreadable customer-managed policies and the recorded simulator outcomes remain open limitations. The proposed application policy remains a design proposal, not a policy deployed to LabRole. Live runtime allow/deny checks against the assigned S3 integration are still needed for R3/T6.