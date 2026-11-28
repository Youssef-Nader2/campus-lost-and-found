# Integration contracts — Phase 03

The local JSON API and PostgreSQL repository are implemented; UI, file adapter, AWS and production deployment remain pending. These contracts are proposed for team integration, not instructor-approved. The previous multipart create proposal is deferred to Phase 04; the current JSON create accepts no photo.

| Mode / route | Input | Success | Errors / access |
|---|---|---|---|
| Public GET /health | none | 200 `{"status":"ready"}` after DB `SELECT 1` | 503 safe error if DB unavailable; does not check S3/EBS |
| Public GET /reports | `q`, `kind`, `category`, `status`, `limit`, `offset` | 200 `{"items":[],"total":0,"limit":50,"offset":0}` | 422 invalid; list count and page are separate statements |
| Public GET /reports/{id} | UUID | 200 report | 404 absent, 422 malformed |
| Public POST /reports | JSON title, description, kind, category, location, event_date; no extra fields | 201 report and relative Location | 422 invalid, 503 DB unavailable; photo upload deferred |
| Separate local admin PATCH /reports/{id}/status | JSON `{"status":"open"}` or `{"status":"resolved"}` | 200 updated report | 401 bad/missing Basic credentials, 403 non-loopback or Origin, 404 missing, 422 invalid, 503 DB unavailable; not registered on public app |

Report contains UUID, title, description, kind, category, location, ISO event_date, status, timezone-aware created_at and `photo_url: null`. Never expose `photo_key`; do not invent a public URL. Inputs are trimmed, checked against [database design](database-design.md), and unexpected write fields forbidden. Search `q` is 1–200 characters, case-insensitive literal substring on title/description, with SQL wildcard characters escaped; NUL is invalid. Category is 1–80 characters, not blank. Limit 1–100 (default 50), offset 0–9223372036854775807 (default 0); order `created_at DESC, id DESC`. Pagination and the upper bound are proposed for team review. Count/page queries can differ under concurrent updates. Errors use `{"error":{"code":"...","message":"..."}}` and avoid user input, credentials, SQL and exception text. Unexpected errors are safe 500 responses.

The admin app is a distinct explicitly enabled process: `ADMIN_ENABLED=true`, non-placeholder 16+ character `ADMIN_PASSWORD`, HTTP Basic user `admin`. The documented launcher binds `127.0.0.1:8001`, disables proxy headers and rejects non-loopback peers; never place it behind an untrusted proxy or expose it publicly. These app safeguards do not establish a cloud network boundary. M4 must design and test host/container binding and SSH/TLS before any deployment. Browser state changes need a dedicated CSRF design in Phase 04. The public app never registers the admin route even if admin environment variables or forged forwarding headers are supplied.

## Storage adapter

`upload(stream, content_type) -> key`, `temporary_url(key, expiry_seconds) -> URL`, `delete(key) -> result`. Validate actual content, JPEG/PNG only, maximum 5 MiB proposed, handle malformed or oversized streams; generate `reports/<uuid>/photo` server-side. AWS mode uses private S3 and role credentials; local mode uses a confined test-file store or mock. Local success is not AWS evidence. If upload succeeds but DB write fails, delete object and log/reconcile failures; versioning means delete marker, not removal of prior versions. Check authorization before generating URLs and avoid storing or logging URLs.

## Configuration ownership

| Variable | Purpose | Owner / constraint |
|---|---|---|
| DATABASE_URL | app connection string to Compose `db` | M1/M4; secret-bearing, injected at runtime, never committed |
| POSTGRES_DB | DB name | M4; non-secret |
| POSTGRES_USER | DB user | M4; non-secret identifier |
| POSTGRES_PASSWORD | DB password | M4; secret runtime input |
| S3_BUCKET | AWS bucket name | M3; required in AWS mode |
| AWS_REGION | proposed `us-east-1` | M3/M2; confirm permitted region |
| STORAGE_MODE | `local` or `s3` | M3/M4 |
| DB_DATA_DIR | host EBS-backed bind-mount path | M3/M4; verify expected mount |
| ADMIN_PASSWORD | admin authentication secret | M1/M4; runtime only; transport limitation above |
| ADMIN_ENABLED | explicitly enable separate local admin app | M1/M4; default disabled, `true` required |

M1 added a placeholder-only `.env.example` and `ADMIN_ENABLED` for the isolated admin process; M4 owns the future Compose mapping and must reconcile it; no actual credentials or real `.env` are committed. M1 owns app foundation and integration contract, M2 compute/network, M3 IAM/storage and adapter, M4 Docker/deployment, M5 automation/cost, M6 system testing/documentation. M1+M3 agree adapter and failure cleanup; M1+M4 agree routes, schema, DB URL and authentication; M2+M4 agree ports/SG; M3+M4 agree mount/data ownership and IAM; M5+M6 agree operations and evidence. All team members confirm the as-built integration.

## Phase 02 interface change for team confirmation

Repository listing now has proposed bounded pagination: `limit` defaults to 50 (1–100), `offset` defaults to 0 (nonnegative); `total` is the matching count before pagination. The API now validates/maps these inputs; confirm the proposal with M1, M4 and M6. Results order by `created_at DESC, id DESC`; count and page are separate queries and can differ under concurrent writes at READ COMMITTED. Search is case-insensitive literal substring across title and description: `%`, `_` and the SQL escape character are escaped, not wildcards. Repository calls accept a caller-owned SQLAlchemy Session and never commit; use the transaction context in the database layer. DB exceptions must be mapped without leaking SQL or secrets. The separate local admin app implements HTTP Basic; UI and cloud protection remain pending.
