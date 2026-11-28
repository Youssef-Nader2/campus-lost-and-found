# Proposed database design

PostgreSQL holds metadata; S3 holds photo bytes. This is a design, not a migration or deployed schema. Input constraints are proposed and require team confirmation.

| Field | PostgreSQL type | Constraints / meaning |
|---|---|---|
| id | uuid | primary key, generated server-side |
| title | varchar(120) | non-null, trimmed, 1–120 characters |
| description | text | non-null, trimmed, 1–5000 characters |
| kind | varchar(5) | non-null, CHECK `lost` or `found` |
| category | varchar(80) | non-null, trimmed, 1–80 characters |
| location | varchar(160) | non-null, trimmed, 1–160 characters |
| event_date | date | non-null; date of loss/finding |
| status | varchar(8) | non-null, default `open`, CHECK `open` or `resolved` |
| photo_key | text | nullable; unique unpredictable S3/local object key, never a URL |
| created_at | timestamptz | non-null, server default current timestamp |

```mermaid
erDiagram
    REPORT {
        uuid id PK
        varchar title
        text description
        varchar kind
        varchar category
        varchar location
        date event_date
        varchar status
        text photo_key "nullable object key"
        timestamptz created_at
    }
```

Lifecycle: create as open; authorized staff may transition open to resolved or reopen resolved to open, with idempotent updates; deletion and audit history are not in MVP. Index `(kind, category, status)` for filters, `created_at` for listing and PK for detail. Initially use parameterized case-insensitive keyword matching on title/description; measure before adding a full-text or trigram index. Confirm dates, categories, transitions and indexing with M4/M6 before implementation. Backups must capture consistent data; see [architecture](architecture.md).
