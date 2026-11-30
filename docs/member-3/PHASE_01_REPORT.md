# Member 3 Phase 01 — IAM and storage preflight report

**Outcome: PASS for Phase 01 read-only preflight and local deliverables. R3–R5 and T3–T6 cloud acceptance remain pending.** No AWS resource was created, changed, started, stopped, attached, detached or deleted.

## Scope and integration baseline

This delivery executes Member 3 Phase 01 only: read-only IAM, EC2/EBS, snapshot and project-tagged S3 inventory; a reusable bounded preflight; practical R3–R5 implementation contracts; a test/cleanup matrix; and sanitized evidence. Phases 02–05 were not performed.

The separate `member-3/iam-storage` worktree was based on the fetched `origin/main` at Member 2 merge commit `cf16c1b619c129b8759eacdf937b40633bbb3533`. It is a normal two-parent merge commit with the earlier `main` tip and Member 2 tip as parents; a fresh fetch and `git ls-remote` confirmed remote `main` still points to this commit. The prior M2 audit documents the integration review and 74 passing M2 tests. No M2 PR existed in the repository at that time; M2 was integrated under the user's direct merge instruction, and no PR or review status is fabricated here. Member 1 and Member 2 worktrees were left untouched.

Course traceability in `docs/requirements-traceability.md` maps R3 to IAM, R4 to separate EBS persistence/restore, R5 to private versioned S3, and T3–T6 to persistence, S3 access/version, snapshot restore and allowed/blocked paths (assignment pp. 3–5 and p. 7). The project blueprint is planning context, not evidence that these cloud requirements have been implemented.

## Fresh read-only observation

Captured **2026-11-30 13:13:52 UTC** in [`evidence/member-3/phase-01/preflight.json`](../../evidence/member-3/phase-01/preflight.json). The preflight used AWS CLI `aws-cli/2.42.5`, Python `3.12.10`, fixed profile `campus-lab`, fixed region `us-east-1`, no CLI pager, JSON output, and a preflight check that CLI history is disabled. The shared M2 AWS helper strips inherited `AWS_*` credential/endpoint overrides, disables metadata fallback and configured endpoint overrides, and uses bounded subprocess timeouts. Only sanitized results were written.

All **16** AWS API reads completed successfully. The wrapper's exact non-sensitive invocation pattern was:

```text
aws <read-only service operation and query> --profile campus-lab --region us-east-1 --no-cli-pager --output json
```

Before the API calls, the helper also ran the local read-only configuration check `aws configure get cli_history --profile campus-lab`; it did not change AWS CLI configuration. The default/empty or explicit `disabled` value was accepted as history disabled.

The invoked operations were `sts.get-caller-identity`; `ec2.describe-vpcs`, `ec2.describe-subnets`, `ec2.describe-vpc-attribute` for DNS support and hostnames, `ec2.describe-instances`, two `ec2.describe-volumes` inventory reads, `ec2.describe-security-groups`, `ec2.describe-snapshots`; `iam.get-role`, `iam.list-attached-role-policies`, `iam.list-role-policies`, `iam.get-instance-profile`, `iam.simulate-principal-policy`; and `resourcegroupstaggingapi.get-resources`. No account number, ARN, resource ID, public source address, bucket name, key, or credential is in the evidence.

| Area | Fresh observation |
| --- | --- |
| Identity and local ownership | Caller identity succeeded for the expected Learner Lab role (`voclabs`). Private Phase 02 manifest consistency and the private Phase 03 journal/ACL checks passed; the journal records the instance as stopped. No identity ARN or account number was retained. |
| Network | The exact private-manifest VPC and two subnets were available and matched their project tags. VPC CIDR was `10.0.0.0/16`; public and private subnet CIDRs were `10.0.1.0/24` and `10.0.2.0/24`, both in `us-east-1a`. DNS support and DNS hostnames were enabled; subnet public-IP auto-assignment was disabled. These VPC/subnet/DNS checks matched the expected topology. Routes and gateway connectivity were not queried by this M3 preflight. |
| EC2 | One exact private-journal/tag match was observed: `t3.small`, stopped, in `us-east-1a`, in the expected VPC and public subnet. No instance profile was attached. One security group was attached; its observed ingress was a single TCP/22 rule with one IPv4 `/32` source and no IPv6, prefix-list or group-reference ingress. The `/32` value was intentionally neither printed nor stored; this check did not compare that value to the private source file. |
| EBS | Project-tagged inventory contained one volume: the retained encrypted 8 GiB gp3 root volume, attached/in-use in `us-east-1a`. Its root mapping matched the private journal and had delete-on-termination enabled. No separate application data volume was observed. |
| IAM | `LabRole` and `LabInstanceProfile` were available; the profile contained `LabRole`. `LabRole` had seven attached managed policies and zero inline policies. The policy documents were not copied into evidence. The existing EC2 instance had no profile attached. |
| IAM simulation | `simulate-principal-policy` returned `allowed` for `s3:ListBucket`, `s3:GetObject`, `s3:PutObject` and `s3:DeleteObject` for `LabRole` against resource `*`. This is an unscoped simulation only; it does not establish live authorization, object-prefix isolation, bucket-policy behavior, role attachment permission or operator write permissions. No real S3 request was made. |
| S3 and snapshots | Zero project-tagged S3 buckets and zero project-tagged EBS snapshots were found. The preflight did not list or download object contents. This is a tag-scoped inventory, not a claim that no untagged resources exist. |

AWS write operations and guest commands were not attempted. The stopped state is a fresh observation at the timestamp above; the older M2 Phase 03/04 capture remains historical and is not substituted for it. No cost estimate or spend claim is made.

## Implementation decisions

The proposed IAM actor/action/resource matrix, EBS mount and restore procedure, private versioned S3 contract, public photo-route authorization caveat and phase dependencies are in [`PHASE_01_IMPLEMENTATION_CONTRACTS.md`](PHASE_01_IMPLEMENTATION_CONTRACTS.md). The test owners, future commands, expected evidence and cleanup rules are in [`PHASE_01_TEST_MATRIX.md`](PHASE_01_TEST_MATRIX.md).

Key decisions:

- Use the lab-provided instance role and temporary credentials if its scope is approved; never ship long-term keys. Current simulator results do not establish that the operator can attach a role or that the app role has only the intended S3 prefix.
- Keep the S3 bucket private with all Block Public Access flags, Bucket owner enforced, versioning and default SSE-S3. Scope runtime object calls to `reports/*`; omit bucket listing and version deletion from the app role. Coordinate the existing public report-ID photo endpoint with M1/M4 before treating the bucket's privacy as user-level authorization.
- Propose a separate encrypted 8 GiB gp3 data disk in the verified instance AZ, mounted by filesystem UUID. Require mount verification before database startup so a missing EBS mount fails closed. M4 must select the database image and its actual numeric UID/GID before ownership is set.
- Quiesce/checkpoint and cleanly stop PostgreSQL before snapshot; restore to a separate volume and compare a synthetic fixture/checksum while preserving the original. No root-volume or unverified snapshot is credited as R4.

These designs follow AWS guidance for EC2 role credentials, private S3 controls/ownership, UUID-based EBS mounts and quiesced snapshots: [EC2 application roles](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_switch-role-ec2.html), [S3 Block Public Access](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html), [S3 Object Ownership](https://docs.aws.amazon.com/AmazonS3/latest/userguide/about-object-ownership.html), [EBS mounts](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-using-volumes.html), [EBS snapshot consistency](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-creating-snapshot.html).

## Requirement status

| Requirement | Status after Phase 01 | Remaining acceptance |
| --- | --- | --- |
| R3 — IAM role and permissions | **Pending** | Coordinate approved profile/policy with instructor/team; attach only if allowed; capture scoped effective permissions plus one allowed and one denied action. Current profile availability and wildcard simulation are not completion. |
| R4 — separate EBS persistence and restore | **Pending** | Create/verify a separate data volume in an approved phase; mount and guard startup with M4; prove container recreation persistence; create a database-consistent snapshot; restore to a separate volume and verify a synthetic record. |
| R5 — private versioned S3 and controlled retrieval | **Pending** | Agree photo authorization with M1/M4; configure private/versioned storage; implement the adapter; test upload/retrieval, prior-version recovery and unauthorized access. |
| T3 — persistence across container recreation/restart | **Pending** | M6 independent test after M3/M4 deployment. |
| T4 — S3 version/access behavior | **Pending** | M6 independent test after M1/M3/M4 agree API authorization and storage behavior. |
| T5 — snapshot restore | **Pending** | M6 independent test after M3 provisions the dedicated volume and consistent backup. |
| T6 — allowed and blocked paths/IAM | **Pending** | M6 tests effective permissions and records actual results; simulation and network timeouts are not substitutes. |

No Phase 02–05 work is implied or claimed.

## Verification and execution notes

| Command/check | Result |
| --- | --- |
| `aws --version` | Exit 0 — AWS CLI 2.42.5. |
| `py --version` | Exit 0 — Python 3.12.10. |
| `py -B -m unittest discover -s infra/member-3 -p 'test_*.py'` | Exit 0 — 6 focused synthetic tests passed. |
| `py -B -m py_compile infra/member-3/preflight.py infra/member-3/test_preflight.py` | Exit 0 — both Member 3 Python files compiled. |
| `py -B infra/member-3/preflight.py` | Exit 0 — final read-only preflight outcome `PASS`; 16 API reads passed. Evidence timestamp above. |
| `py -B -m unittest discover -s infra/member-2 -p 'test_*.py'` | Exit 0 — 74 regression tests passed. Two test cases intentionally printed their expected blocked-apply messages. |
| M2 history check | Normal two-parent merge commit; fresh remote `main` matched the merge commit. |
| `git diff --check` | Exit 0 — no whitespace errors. |
| Staged Markdown relative-link check | PASS — all local links in changed Markdown resolve. |
| Staged privacy-pattern scan | PASS — no AWS credentials, account IDs, raw ARNs/resource IDs, host fingerprints, user paths, or actual SSH source addresses in the changed evidence/docs/code. The unit test uses a reserved synthetic TEST-NET address only. |

During development, a preliminary local preflight version omitted `ec2.describe-vpcs` from its read-only allowlist; the call was blocked locally before AWS and the allowlist/tests were corrected. A later launch using `py -B -m infra.member_3.preflight` exited 1 because the hyphenated directory is not an importable Python package; it made no AWS call. The final direct-script invocation above passed. No permission denial, credential failure, or AWS mutation occurred in the final preflight.

## Files and Git delivery

Phase 01 files delivered:

- `infra/member-3/preflight.py` — bounded profile-pinned, read-only preflight with sanitized output.
- `infra/member-3/test_preflight.py` — focused tests for tag matching, sanitization, allowlisting, error projection and SSH-source redaction.
- `evidence/member-3/phase-01/preflight.json` — latest sanitized live result.
- `docs/member-3/PHASE_01_IMPLEMENTATION_CONTRACTS.md` and `docs/member-3/PHASE_01_TEST_MATRIX.md` — design and acceptance contracts.
- `docs/member-3/PHASE_01_REPORT.md` — this final report.
- `docs/handoffs/member-3.md`, `CONTRIBUTIONS.md`, `AI_ASSISTANCE.md` — updated handoff and truthful disclosure.

The Member 3 branch is committed and pushed with normal Git operations; the delivery verification compares the remote branch head with local `HEAD`. No PR was created. Do not merge Member 3 or execute later AWS phases based on this Phase 01 report.
