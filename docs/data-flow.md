# Data flows: local Phase 03 and proposed integration

Phase 03 implements JSON create without photos, list/detail and local-only admin status updates. Photo upload, storage compensation, browser retrieval and AWS remain proposed future flows; the numbered photo flow below is not implemented.

1. **Create:** browser submits validated report fields and optional JPEG/PNG to app over demo HTTP; app validates size/content, creates unpredictable object key, uploads photo over HTTPS through the storage adapter, then commits report and key to PostgreSQL over the internal Compose network. If DB commit fails, compensate by deleting the uploaded object; log cleanup failures for reconciliation. In a versioned bucket, delete creates a delete marker rather than erasing versions; lifecycle/retention cleanup requires authorized separate handling.
2. **Search/detail:** app queries DB by keyword/filter or ID. For an existing photo it checks access, signs a short-lived URL with role credentials and returns it. Browser retrieves the object over HTTPS from S3. URL is a bearer capability: avoid logs and share only with authorized recipients. HTTP response can expose it in transit.
3. **Status:** authorized staff submits a valid state change on the separate loopback admin listener; server enforces authentication/authorization and persists update; retrieval confirms it. HTTP is not safe for real credentials: the local CLI interface is loopback-only; agree and verify secure transport before cloud use.
4. **Recovery:** stop/quiesce DB, snapshot the attached EBS volume, resume service and later restore to a separate volume for verification. No snapshot, restore or timing has been tested.

See [contracts](integration-contracts.md), [architecture](architecture.md) and [security](security-design.md).
