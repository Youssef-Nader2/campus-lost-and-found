# PostgreSQL database design — Phase 02

Implemented locally with SQLAlchemy 2 and Alembic revision `20261129_01`. Assignment pp. 2–4 and the student-confirmed renamed blueprint `CSE363_Campus_Lost_and_Found.pdf` pp. 2–4 motivate this design. Instructor and team approval is confirmed per the user statement and the [approval record](member-3/PROJECT_APPROVAL_RECORD.md). The separate EBS data mount is now implemented; production PostgreSQL deployment and S3 remain future integrations. PostgreSQL stores report metadata, not photo bytes.

| Field | PostgreSQL type | Null | Default / constraints |
|---|---|---|---|
| id | uuid | no | Primary key; SQLAlchemy generates UUIDv4 on insert; no server default. |
| title | varchar(120) | no | Nonblank CHECK. |
| description | text | no | Nonblank and at most 5000 characters CHECK. |
| kind | varchar(5) | no | CHECK `lost` or `found`. |
| category | varchar(80) | no | Nonblank CHECK. |
| location | varchar(160) | no | Nonblank CHECK. |
| event_date | date | no | Any valid date; no unsupported past/future restriction. |
| status | varchar(8) | no | Server default `open`; CHECK `open` or `resolved`. |
| photo_key | text | yes | Unique if present; nonblank, rejects HTTP(S) URLs; an object key, not an image. |
| created_at | timestamptz | no | Server `now()`; timezone-aware. |

Repository validation strips surrounding Python whitespace and checks field lengths; PostgreSQL checks nonblank using a POSIX whitespace pattern but does not enforce trimming. The repository additionally limits a photo key to 1024 characters; this is a defensive application-boundary limit, not a database length constraint. Migration `upgrade` creates the table; `downgrade` drops it and is destructive. Apply only to the intended database, back up before production migrations, and review future migrations. No DB startup uses `create_all`.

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

Indexes: primary key on id; unique photo key (multiple NULL values allowed); `(kind, category, status)` for filters; `(created_at, id)` for deterministic descending listing. PostgreSQL may use prefixes of the composite filter index, but it does not accelerate every filter combination. B-tree indexes do not accelerate arbitrary case-insensitive substring search; measurement and a future index decision are pending.

`create_report`, `get_report`, `list_reports`, and `update_status` accept an existing Session. Creation and updates flush but do not commit. `transaction(factory)` owns commit/rollback/close; users with their own Session own those operations. Both `open` ↔ `resolved` transitions and idempotent updates are permitted. Listing escapes wildcard and escape characters and uses parameterized SQLAlchemy expressions over title/description, with limit 1–100 (default 50), nonnegative offset and total count. Detail and update return `None` for absent IDs. These functions do not provide authentication, authorization, storage or HTTP behavior. See [handoff](handoffs/member-1-phase-02.md) and [contracts](integration-contracts.md).

## Phase 04 photo integration

No schema migration was needed: `photo_key` remains nullable and unique, containing a server-generated local key, not bytes or URLs. Local photo and database writes are separate operations; pre-commit failure uses best-effort compensation, while an ambiguous commit retains the object for reconciliation. A separate readback is attempted but an immediately absent record is not proof that a commit cannot complete later. Photo retrieval is report-ID based. S3/EBS remain unimplemented and unverified.
