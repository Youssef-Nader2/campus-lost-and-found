# Member 1 Phase 05 handoff

- **M4:** Review [the image ADR](../adr/003-python-base-image.md) and [replay](../../benchmarks/phase05/README.md); slim passed the local dependency and synthetic PostgreSQL smoke. Direct dependencies are pinned, transitive versions are not. Independently build the production image, validate native libraries and security, and demonstrate the remaining R6 improvement. The local comparison addresses one measured improvement only.
- **M3:** Review [storage decision](../adr/002-storage-selection.md), EBS data mount, database-consistent snapshot/restore and private versioned S3 plus IAM. None is implemented or verified in AWS. Local photo storage is a development adapter; S3 is not implemented.
- **M5:** Validate [pricing assumptions](../research-cost-assumptions.md), permissions, actual rates, resource durations and cleanup. There is no invoice or completed monthly total.
- **M6:** Independently verify cloud R1–R8 and T1–T8. Local tests, tmpfs and a temporary isolated Docker network do not prove cloud networking, persistence, S3 versioning, restore or R6 production quality. See [validation evidence](../../evidence/member-1/phase-05/validation.md).

Production admin transport, real S3 adapter, EBS persistence, and Linux symlink behavior remain open. The current admin app is separate and loopback-only. No AWS resources or instructor approvals were created.
