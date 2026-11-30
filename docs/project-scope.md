# Project scope

## Problem and users

Lost-property information is scattered. The proposed campus service gives students a shared place to report and find items and gives authorized lost-property staff a protected status update. The course requires an original practical application with at least two meaningful workflows, persistent data and a legitimate object-storage use (assignment pp. 1–2). The blueprint proposes this topic (pp. 2–4); instructor and full-team approval is confirmed per the user statement dated 2026-11-30. See the [approval record](member-3/PROJECT_APPROVAL_RECORD.md).

## MVP and acceptance

1. A student submits a lost or found report with title, description, category, location and date; an optional validated photo is stored separately. Acceptance: a valid submission is persisted and retrievable; invalid fields or photos are rejected.
2. A visitor lists and searches by keyword and filters by category, kind and status, opens a report and retrieves its optional photo through a short-lived URL. Acceptance: matching records and their details persist across the specified recovery tests.
3. Authorized staff change an existing report's status and subsequently retrieve it. Acceptance: unauthorized changes are rejected and the new status persists. An admin password is proposed, not a verified identity system.

These are proposed product details; core course technical requirements are in [requirements](requirements.md). Photo upload is optional per report; a meaningful S3 use and its demonstration are required by R5. AI matching, SSO, payment and mobile apps are outside the MVP; HTTPS and additional infrastructure are optional extensions subject to approval. HTTP-only demo cannot protect credentials or session data in transit: use synthetic data and an isolated demonstration, and do not use a real sensitive admin password over HTTP. A secure access mechanism must be agreed before use beyond that boundary.

## Assumptions and limits

The proposed design uses one EC2 and PostgreSQL on EBS, not a managed DB. Project approval is confirmed. Region, AMI, AZ, permissions, cost, remaining deployment, and as-built verification require phase-specific checks. Single-instance downtime and data loss between backups remain risks. See [security](security-design.md) and [architecture](architecture.md).
