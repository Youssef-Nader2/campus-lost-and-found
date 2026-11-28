# Proposed integration contracts

No route or adapter is implemented. The local PostgreSQL schema and repository are implemented; see [database design](database-design.md). JSON is the proposed API response format; a server-rendered HTML UI may call equivalent handlers. Requests/responses and auth must be confirmed by M1/M3/M4/M6 before implementation.

## Routes

| Route | Input | Success | Errors |
|---|---|---|---|
| GET /health | none | 200 `{"status":"ready"}` only after app and lightweight DB query succeed | 503 `{"status":"unavailable"}` if DB unavailable; no internal details |
| GET /reports | optional `q`, `category`, `kind`, `status`, `limit`, `offset` filters | 200 `{"items":[report],"total":0}`; total is matching count | 422 invalid filter |
| GET /reports/{id} | UUID | 200 report with optional short-lived `photo_url` | 404 missing, 422 malformed ID |
| POST /reports | multipart fields title, description, kind, category, location, event_date; optional photo | 201 report, Location header | 422 validation, 413 too large, 415 unsupported image, 503 storage/DB unavailable |
| PATCH /reports/{id}/status | JSON `{"status":"resolved"}` or `{"status":"open"}` | 200 updated report | 401 unauthenticated, 403 unauthorized, 404 missing, 422 invalid, 503 DB unavailable |

Report contains `id`, title, description, kind, category, location, event_date, status, created_at and nullable `photo_url`; never expose internal key in public responses. Errors: `{"error":{"code":"...","message":"..."}}` with no secrets. Validate against [database design](database-design.md), sanitize output, parameterize queries and ensure DB transactions. Photo URL may be omitted/null when absent; no long-lived URL stored. Administrative protection is required server-side, with a proposed `ADMIN_PASSWORD`; auth/session and CSRF design must be agreed. Demo HTTP cannot protect password or cookie; do not use real sensitive data and resolve safe demo access before deployment.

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
| ADMIN_PASSWORD | proposed admin authentication secret | M1/M4; runtime only; transport limitation above |

M1 added a placeholder-only `.env.example` for Phase 02; M4 owns the future Compose mapping and must reconcile it; no actual credentials or real `.env` are committed. M1 owns app foundation and integration contract, M2 compute/network, M3 IAM/storage and adapter, M4 Docker/deployment, M5 automation/cost, M6 system testing/documentation. M1+M3 agree adapter and failure cleanup; M1+M4 agree routes, schema, DB URL and authentication; M2+M4 agree ports/SG; M3+M4 agree mount/data ownership and IAM; M5+M6 agree operations and evidence. All team members confirm the as-built integration.

## Phase 02 interface change for team confirmation

Repository listing now has proposed bounded pagination: `limit` defaults to 50 (1–100), `offset` defaults to 0 (nonnegative); `total` is the matching count before pagination. The future API must validate/map these inputs and confirm the change with M1, M4 and M6. Results order by `created_at DESC, id DESC`; count and page are separate queries and can differ under concurrent writes at READ COMMITTED. Search is case-insensitive literal substring across title and description: `%`, `_` and the SQL escape character are escaped, not wildcards. Repository calls accept a caller-owned SQLAlchemy Session and never commit; use the transaction context in the database layer. DB exceptions must be mapped without leaking SQL or secrets. No HTTP authorization is implemented here.
