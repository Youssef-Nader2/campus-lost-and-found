# Member 3 Phase 02 — IAM role and permissions report

**Outcome: PARTIAL.** The sanitized role/profile review, resource-specific simulations, local tests and documentation are complete. The approved profile was **not attached** because the provided LabRole exceeds the runtime design and the review found additional blockers. R3/T6 cloud acceptance remains pending. No AWS resource, IAM policy, EC2 state, security group, volume or profile association was changed.

## Scope and baseline

Executed Phase 02 only in the existing `member-3/iam-storage` linked worktree. The branch contains the Phase 01 commits and the M2 merge as an ancestor. M1/M2 worktrees and other branches were not modified. The private M2 manifest and Phase 03 journal were used to pin the exact project EC2 target; identifiers and private paths are omitted from Git.

The review used AWS CLI directly with the fixed `campus-lab` profile and `us-east-1`; MCP was not needed. The shared M2 AWS helper fixed the profile/region, removed inherited `AWS_*` credential and endpoint overrides, disabled metadata fallback and configured endpoint overrides, suppressed the pager, checked CLI history, and used bounded subprocess timeouts. Only sanitized output was persisted.

## Fresh observation and policy review

Evidence is in [`iam-review.json`](../../evidence/member-3/phase-02/iam-review.json). The collection time is recorded as `2026-11-30T15:51:04+02:00` (13:51:04 UTC). Identity succeeded for the expected `voclabs` lab role.

| Area | Result |
| --- | --- |
| Exact instance | Private journal/manifest and ownership tags matched; instance was stopped, `t3.small`, in `us-east-1a`, and in the expected VPC/public subnet. No instance profile was attached. |
| Existing configuration | IMDS endpoint enabled, IMDSv2 required, hop limit 1. The recorded encrypted 8 GiB gp3 root volume and single SSH TCP/22 IPv4 `/32` ingress summary matched. No configuration was modified. |
| Instance profile | Existing `LabInstanceProfile` contains the expected `LabRole`. |
| Role trust | 52 AWS service principals plus one AWS principal; includes EC2 but is not EC2-only and has no conditions. |
| Permissions | Seven managed policies, zero inline policies, no permissions boundary. Four AWS-managed default policy documents were read; three customer-managed policy document reads returned `AccessDenied`. |
| Scope | The four readable policies include SSM, EKS, EC2/networking, load-balancing, ECR and IAM service-linked-role actions. Allow statements include all-resource scope; EKS statements also contain condition keys, whose values were not persisted. The trust and visible policy scope are broader than the proposed photo-runtime role. |

The review did not treat the unreadable policies as empty, and did not claim least privilege. No instructor-approved exception for the existing broad role was recorded.

## Simulations and association gate

There were **38** AWS API calls: 21 identity/instance/profile/policy reads and 17 successful policy simulations. The only API errors were three `AccessDenied` responses from `iam.get-policy` for customer-managed policy documents. No dry-run or association call was made.

The simulator allowed the intended `GetObject`, `PutObject` and `DeleteObject` operations under `reports/*`, but it also allowed the same three operations outside that prefix, `DeleteObjectVersion`, `ListBucket`, bucket policy/versioning changes, `iam:PassRole`, and EC2 volume/snapshot operations. It explicitly denied simulated LabRole profile association and role-policy attachment. For the student operator, it denied simulated association on the exact instance and allowed simulated `iam:PassRole` for EC2. These are simulator decisions only; no live object access or write authorization was tested.

The runner set association status `BLOCKED` with reason `preexisting-role-is-broader-than-runtime-design`. The role trust is not EC2-only, readable policies exceed the runtime design, three policy documents remain unavailable, and the simulator shows unexpected allows. The lab-provided profile therefore failed the prompt's attachment gate. Skipping the dry-run and real association was the required guarded behavior. The instance remained stopped and without a profile.

The actor/action/resource/condition matrix, proposed runtime policy labeled **NOT DEPLOYED**, simulation interpretation, and later live-test plan are in [`PHASE_02_IAM_MATRIX.md`](PHASE_02_IAM_MATRIX.md). The proposal limits runtime S3 actions to the `reports/*` object prefix, requires TLS, and excludes bucket listing, version deletion and infrastructure/IAM control-plane access.

## Commands and verification

The exact runner and local verification commands were:

```text
py -B infra/member-3/iam_phase02.py
py -B -m unittest discover -s infra/member-3 -p 'test_*.py'
py -B -m unittest discover -s infra/member-2 -p 'test_*.py'
py -B -m py_compile infra/member-3/iam_phase02.py infra/member-3/test_iam_phase02.py
```

The runner invoked fixed-profile reads for `sts.get-caller-identity`; `ec2.describe-instances`, `ec2.describe-volumes`, `ec2.describe-security-groups`, and `ec2.describe-iam-instance-profile-associations`; IAM role, profile, attached/inline policy, default-version reads; and `iam.simulate-principal-policy`. Calls were bounded and output was projected before persistence. No AWS write operation was attempted.

The helper's actual AWS CLI form was `aws <service> <operation> <bounded query/selectors> --profile campus-lab --region us-east-1 --no-cli-pager --output json`. The following show the executed command forms; private instance/resource selectors and policy ARNs are intentionally represented by placeholders:

```text
aws sts get-caller-identity --profile campus-lab --region us-east-1 --no-cli-pager --output json
aws ec2 describe-instances --instance-ids <private-journal-target> --query 'Reservations[].Instances[]' --profile campus-lab --region us-east-1 --no-cli-pager --output json
aws iam get-role --role-name LabRole --query 'Role.{RoleName:RoleName,Arn:Arn,Trust:AssumeRolePolicyDocument,Boundary:PermissionsBoundary,MaxSessionDuration:MaxSessionDuration}' --profile campus-lab --region us-east-1 --no-cli-pager --output json
aws iam get-instance-profile --instance-profile-name LabInstanceProfile --query 'InstanceProfile.{Name:InstanceProfileName,Roles:Roles[].RoleName}' --profile campus-lab --region us-east-1 --no-cli-pager --output json
aws iam simulate-principal-policy --policy-source-arn <reviewed-principal> --action-names <single-action> --resource-arns <illustrative-resource> --query 'EvaluationResults[].{Decision:EvalDecision,MissingContext:MissingContextValues,EvalDecisionDetails:EvalDecisionDetails}' --profile campus-lab --region us-east-1 --no-cli-pager --output json
```

| Check | Result |
| --- | --- |
| Member 3 regression suite | PASS — 17 tests. |
| Member 2 regression suite | PASS — 74 tests. Two expected blocked-apply messages are assertions in the tests. |
| Python compile check | PASS — runner and its IAM tests. |
| Live AWS review | PARTIAL — identity/target/profile reads and all 17 simulations succeeded; three policy reads denied. |
| Association | BLOCKED by role scope and incomplete review; no dry-run/write made; profile remains unattached. |
| Local evidence | Sanitized test results recorded in [`local-tests.json`](../../evidence/member-3/phase-02/local-tests.json). |

The simulated authorization results do not establish live access; AWS describes the policy simulator as a testing aid with limitations ([IAM policy simulator](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_testing-policies.html)). A stopped state makes profile association technically possible, but does not itself approve an overbroad role ([EC2 role attachment guide](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/attach-iam-role.html)).

## Requirement and handoff status

| Requirement | Phase 02 status | Remaining acceptance |
| --- | --- | --- |
| R3 — IAM role and permissions | **Pending; review partial.** | Obtain an approved least-privilege role/profile path; review every attached policy; verify the association if approved; prove a real allowed runtime operation and real out-of-scope denial. |
| T6 — allowed and blocked paths/IAM | **Pending; simulations only.** | M6 independently verifies one allowed and two blocked paths using actual deployed resources, with outcomes attributable to IAM/bucket controls rather than network failure. |
| R4/R5, T3–T5 | **Pending; not part of Phase 02.** | Continue only under their own phase prompts and permissions; do not infer EBS/S3 completion from these IAM simulations. |

M3 handoff: do not use the unattached LabRole as the runtime credential path. M4 should keep deployment/profile validation blocked until the course-approved narrow role/profile path is resolved. M3's EBS and S3 phases remain separate; any operator or maintenance permissions must be scoped independently from app runtime. M6 must not count these simulations as the independent T6 acceptance test.

## Git delivery

Phase 02 changes are committed and pushed normally to `member-3/iam-storage` after staged-name, diff, Markdown-link and scoped privacy checks. The final commit is recorded in the delivery summary. No PR or merge was created, and Phase 03 was not started.

## Course-brief and approval reconciliation — 2026-11-30

The report body above is the Phase 02 snapshot as written before the user supplied the course-brief correction and current project approval. Its statement that no profile was attached and its self-imposed narrow-role gate were accurate for that earlier snapshot; they are superseded for the current project state.

The official CSE363 assignment page 8 expressly provides the pre-provisioned LabInstanceProfile/LabRole as the AWS Academy alternative when custom IAM roles or policies are restricted. The user subsequently confirmed that instructor and full-team approval covers the project and required AWS resources. See the [approval record](PROJECT_APPROVAL_RECORD.md). No separate instructor document was inspected; this records the user's confirmation.

During the later authorized Phase 03 work, the existing LabInstanceProfile was associated once with the exact project instance and fresh AWS CLI reads confirmed it remained associated. LabRole was not modified. The broad trust/policy findings, three unreadable customer-managed policy documents, and all simulator results above remain valid historical findings. They do not establish least privilege or live S3 authorization. R3/T6 remain incomplete until safe live runtime allowed/denied evidence exists.