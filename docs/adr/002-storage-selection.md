# ADR 002: EBS or S3 for each data type?

- **Question:** Where should PostgreSQL files and uploaded photos live?
- **Status/date/scope:** Selected for proposed design, 2026-11-29; no AWS storage deployed or instructor approval. R4/R5; future T3/T4/T5.
- **Criteria:** access pattern, persistence, attachment, recovery, versioning, sharing, IAM and cost.

| Alternative | Benefits | Costs and limits |
|---|---|---|
| EBS block volume attached to EC2 | Filesystem access supports PostgreSQL; persistent beyond container recreation when mounted correctly; snapshots can restore new volumes. | Same-AZ attachment and host/database operations; an attached volume is not itself a backup or HA. Snapshot consistency and restore must be tested. |
| S3 objects | Object upload/retrieval, version history and temporary presigned sharing fit photos. | Not a POSIX database filesystem; requests, versions, storage and transfer can incur charges. Versioning is not an independent complete backup strategy. |

AWS describes EBS volumes and snapshots in [What is Amazon Elastic Block Store?](https://docs.aws.amazon.com/ebs/latest/userguide/what-is-ebs.html) and AZ placement in [Amazon EBS volumes](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-volumes.html), accessed 2026-11-29. For consistent DB snapshots, plan to quiesce writes or stop PostgreSQL and verify restore to a new volume; no restore has run. S3 versioning preserves object versions; deleting normally creates a delete marker and older versions remain billable ([Retaining multiple versions of objects with S3 Versioning](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html), AWS, accessed 2026-11-29). Presigned URLs use the signer's IAM credentials and grant time-limited bearer access ([Download and upload objects with presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html), AWS, accessed 2026-11-29).

**Engineering judgment:** plan a separate same-AZ EBS-backed host bind mount for PostgreSQL and private, versioned S3 with Block Public Access for photos. The implemented filesystem adapter is local development only; no EBS/S3, consistency, IAM or restore result is measured. Availability, durability, versioning and backup are separate concerns. Reconsider if access or recovery needs change and a compatible service is justified. **Handoff:** M3 EBS/S3/IAM and restore, M4 mount, M6 T3/T4/T5 evidence.
