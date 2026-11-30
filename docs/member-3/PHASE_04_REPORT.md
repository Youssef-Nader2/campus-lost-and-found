# Member 3 Phase 04 — S3 implementation

**Outcome: PASS for private S3 storage and live role-based access.** The application now has an S3 `PhotoStorage` adapter while local storage remains the default. One private project bucket was configured and verified. The existing EC2 instance was used for the live `LabRole` check and is stopped again; the existing encrypted EBS volume and `LabInstanceProfile` remain attached.

## Implementation

- Added `S3Storage` with generated `reports/<32-hex>/photo` keys, PNG/JPEG content detection, a 5 MiB cap, safe missing-object behavior, bounded reads, and sanitized storage errors. Existing report-creation compensation uses the same `PhotoStorage.delete` contract.
- `STORAGE_MODE=local` remains the default. `STORAGE_MODE=s3` requires `S3_BUCKET`; the adapter uses boto3's standard credential chain and configured `AWS_REGION`. Boto3 is pinned in `requirements.txt`.
- The bucket has all four Block Public Access settings enabled, BucketOwnerEnforced ownership, versioning, default SSE-S3, and project tags. No public bucket policy or ACL was added; no prefix-specific IAM isolation is claimed.

## Live verification

All AWS CLI calls used `--profile campus-lab --region us-east-1` and AWS HTTPS endpoints.

- Two synthetic PNG versions were written to one generated key. Both versions were read back and their contents differed. A short-lived presigned HTTPS GET returned the current version with a matching checksum; an unsigned anonymous GET returned HTTP 403.
- The existing instance passed EC2 status checks. Strict SSH used the previously accepted ED25519 host key and the exact temporary `/32` ingress rule. The guest's STS identity was `LabRole`; a synthetic S3 put/get through the guest's normal AWS CLI credential chain returned matching content. The object was retained for M6.
- A safe `iam:ListUsers` read was allowed. It did not establish a denied permission. No IAM role or policy was changed, and the broad course-approved `LabRole` is not least privilege.
- Cleanup independently verified the instance is stopped, the original SSH ingress source remains, and the temporary rule is absent. The existing root volume and encrypted 8 GiB gp3 data volume remain attached; `LabInstanceProfile` remains associated.

The sanitized machine-readable results are in [live-results.json](../../evidence/member-3/phase-04/live-results.json). The operator S3 object retains two versions and the guest role test object retains one version for later project validation.

## Tests and recovery

`uv run --no-project --with-requirements requirements.txt --with pytest pytest -q tests/unit/test_storage_phase04.py` passed **25 tests**, including S3 adapter behavior, local mode, image validation, and report-creation compensation. The system Python initially could not load the suite because Alembic was absent; running through the project requirements resolved the environment issue. See [local-tests.json](../../evidence/member-3/phase-04/local-tests.json).

The local PowerShell journal did not initially contain two optional runtime fields. The first error occurred before an AWS write. The second occurred after a single temporary SSH rule was added and before EC2 was started. I reconciled that exact rule through a read-only AWS query, recorded it privately, then completed the run and verified its removal. No duplicate ingress rule was created.

## Boundaries and M4 handoff

No application container, database, snapshot/restore workflow, or container credential path was exercised. The host-level role test does not prove IMDSv2 credentials reach a Docker container; M4 must test its container path and connect the adapter to the deployed app. Continue to retain the synthetic S3 versions for M6, keep the bucket private, and avoid claiming prefix isolation.
