# M3 handoff: IAM, EBS and S3

- **Ownership:** IAM/storage configuration and implementation in agreed M3 paths. Coordinate `app/storage/`, `docs/integration-contracts.md`, security and storage documentation with M1/M4 before edits.
- **Dependencies/inputs:** approved lab, EC2 and AZ from M2, actual LabInstanceProfile/LabRole policy, permitted S3/EBS operations, private bucket and KMS choices if authorized. Use instance-role credentials; never commit permanent keys.
- **Contract/tasks:** local `PhotoStorage` exposes `put(bytes)->key`, `read(key)->bytes|None`, `delete(key)`, `exists(key)`; keys use `reports/<32 lowercase UUID hex>/photo`. The present adapter is local only. Agree S3 content type, private versioning, authorized/presigned retrieval, key handling, rollback compensation, uncertain-commit inventory reconciliation and failure semantics with M1/M4 before extending it. Keep Block Public Access.
- **EBS:** attach a separate same-AZ volume, format/mount and bind-mount the compatible PostgreSQL data path; verify mount before DB startup. Plan a database-consistent snapshot and restore to a separate volume; local Docker volume evidence is not EBS evidence.
- **Tests/evidence/acceptance:** permission matrix, one allowed/one permitted denied action, upload/retrieval, prior object version and protected access, DB data across container recreation/EC2 restart where feasible, consistent snapshot/restore record. M6 independently verifies T3–T5; document lab restrictions and approved alternatives. No AWS implementation is claimed.

App/contract baseline `0f9bc6318785b3723850fc0115f7a95212e7e54c`; synchronize with the final verified Phase 07 head after review.
