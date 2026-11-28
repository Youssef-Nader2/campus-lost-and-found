# Member 1 — Phase 01 report: requirements and architecture

- **Execution date:** 2026-11-29 (Africa/Cairo)
- **Repository:** https://github.com/Youssef-Nader2/campus-lost-and-found
- **Branch:** `member-1/architecture-research`
- **Status: Partial** — foundation and proposed design are complete for review; exact requested blueprint filename was not found, its matching alternate cannot be proven identical, Mermaid rendering was unavailable, and human/instructor review is pending. This is not a deployment or implementation report.
- **Scope:** requirements, proposed design, interfaces, repository guidance, sanitized evidence, and review report. No application, AWS resources, production Docker, migrations or benchmark were created.

## Inputs and source limitations

1. `D:/0 Youssef 0/education/SEM 7/Cloud Computing/CSE363_Cloud_Computing_Project_Updated.pdf` — all 9 pages read through extracted text; assignment architecture diagram on p. 3 rendered and visually inspected. Pages 1–2 cover scope and team; 3–5 R1–R8 and research; 6–7 milestones, deliverables, T1–T8 and rubric; 8 lab constraints; 9 completion and references. The assignment is authoritative.
2. `D:/0 Youssef 0/education/SEM 7/Cloud Computing/CSE363_Campus_Lost_and_Found.pdf` — all 15 pages read through extracted text; architecture on p. 3 rendered and inspected. It identifies itself as the proposed Campus Lost & Found AWS deployment and team execution blueprint: product scope pp. 2–3, contracts p. 4, team responsibilities pp. 5–10, roadmap/tests pp. 11–12, research/cost/deliverables pp. 13–15. It is not evidence of approval or execution.
3. The exact requested name `CSE363_Campus_Lost_and_Found_Project_Blueprint_EN.pdf` was not found in the course directory or under `D:/0 Youssef 0`. The available document has a matching title and subject, but identity with that exact file is unverified. Product-specific decisions based on it are explicitly proposals; the assignment remains the source for official obligations. PDF text was extracted on every page; only architecture pages were visually rendered, so other page layout/graphics were not exhaustively inspected.

## Work performed

Captured the assignment obligations and proposed campus workflows; prepared a requirement/test ownership matrix, proposed architecture and data flows, database schema and integration contracts, network/security boundaries, and repo foundation. Created a diagram, inspected its rendered SVG, and recorded structural validation. No teacher approval, deployed resources, runtime behavior, test passes, measured cost, security properties or research results are claimed. Initial clean branch at `707203a`; `git fetch origin` succeeded. No existing user changes were overwritten.

## Files created or modified

| File | Contents and purpose |
|---|---|
| [README.md](../../../README.md) | Project overview, phase status, owners, planned layout and design links. |
| [.gitignore](../../../.gitignore) | Ignore secrets, environments, keys, caches, local data and builds. |
| [AGENTS.md](../../../AGENTS.md) | Repository safety, evidence, phase and collaboration guidance. |
| [CONTRIBUTIONS.md](../../../CONTRIBUTIONS.md) | Actual request/AI-assisted work and unconfirmed names; no fabricated member work. |
| [AI_ASSISTANCE.md](../../../AI_ASSISTANCE.md) | AI assistance disclosure and human review responsibility. |
| [project-scope.md](../../project-scope.md) | Problem, users, MVP, acceptance criteria and assumptions. |
| [requirements.md](../../requirements.md) | R1–R8, T1–T8, milestones, rubric, research, deliverables and lab limits with page references. |
| [requirements-traceability.md](../../requirements-traceability.md) | All 16 IDs, proposed leads/support, work, evidence, status and dependencies. |
| [architecture.md](../../architecture.md), [architecture.mmd](../../architecture.mmd), [architecture.svg](../../architecture.svg) | Proposed service, network, storage and identity design; source and rendered diagram. |
| [data-flow.md](../../data-flow.md), [security-design.md](../../security-design.md) | Workflow, access, failure compensation and security limitations. |
| [database-design.md](../../database-design.md), [integration-contracts.md](../../integration-contracts.md) | Proposed schema, routes, validation, storage adapter, configuration and member handoffs. |
| [validation.md](../../../evidence/member-1/phase-01/validation.md) | Sanitized local check results, checker correction and tool limitations. |
| [PHASE_01_REPORT.md](PHASE_01_REPORT.md) | This standalone phase review artifact. |

Planned `app/`, `tests/`, `infra/`, `scripts/`, `docs/adr/` and `docs/handoffs/` are described in README rather than populated with placeholder code. Evidence and report directories exist for actual artifacts.

## Architecture and contracts

All choices are proposed, subject to approval and lab access: `us-east-1`, VPC `10.0.0.0/16`, public `10.0.1.0/24` with default IGW route, private `10.0.2.0/24` local routing only, no NAT. One Linux EC2 runs FastAPI/Jinja2/Bootstrap and PostgreSQL as cooperating Compose services. SG permits approved-source HTTP 80 and authorized-source SSH 22; host 80 maps to app 8000, DB 5432 is internal and not published or exposed by SG. Allowed and blocked paths still require evidence. HTTP is unencrypted, including credentials and URLs: synthetic data only; safe administrative demo access must be resolved and TLS is needed before real use.

PostgreSQL files are planned on an EBS-backed host bind mount; EBS is attached in EC2's AZ and is block storage, not a DB. Quiesce writes for snapshots and verify restoration to a new volume; none has been tested. Private versioned S3 with Block Public Access holds optional report photos; DB stores keys, app issues short-lived presigned URLs after authorization. LabInstanceProfile/LabRole is proposed, actual policy unverified; S3 and IAM are outside the subnet. Single-instance failure/downtime and recovery-point risk remain; a second EC2 or managed DB is unnecessary for the core model. DynamoDB is a later research alternative, not a design change.

Planned readiness `GET /health` returns 200 only when DB query succeeds, 503 when unavailable. Report list/detail/create/status routes and constraints are in [contracts](../../integration-contracts.md); none exists yet. The sole planned configuration contract is `DATABASE_URL`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `S3_BUCKET`, `AWS_REGION`, `STORAGE_MODE`, `DB_DATA_DIR`, `ADMIN_PASSWORD`. Values containing secrets are runtime inputs, not committed. Upload limits (5 MiB), types, database constraints and protected status updates remain team proposals.

## Requirements and verification coverage

[R1–R8 and T1–T8 matrix](../../requirements-traceability.md) maps each ID to lead, supporting members, plan, evidence and dependencies. All eight requirements are **pending implementation/evidence**; all eight tests are **pending / not run**, not passed. Assignment-required workflows, optional per-report photo and proposed choices are distinguished in [scope](../../project-scope.md) and [requirements](../../requirements.md). Source references are documented by PDF page; no deployment, approval or as-built verification is inferred from design.

## Validation record

| Check | Expected | Actual / status | Evidence |
|---|---|---|---|
| `git fetch origin` | Fetch without changing branch or user work | Exit 0; clean starting branch at `707203a` | [validation](../../../evidence/member-1/phase-01/validation.md) |
| `pypdf` extraction; `pdftoppm` p. 3 | Read sources and inspect diagrams | 9 + 15 pages extracted; both architecture pages visually inspected; exact blueprint filename missing | [validation](../../../evidence/member-1/phase-01/validation.md) |
| Python local link/ID/config/XML/file-name checks | Existing links, 16 IDs, config rows, valid SVG XML, no obvious secret filenames | Exit 0 after fixing checker; final rerun checked 14 Markdown files and all local links including the report, all 16 IDs and configuration rows; limited structural checks, not a comprehensive secret audit | [validation](../../../evidence/member-1/phase-01/validation.md) |
| `git check-ignore .env secret.pem .venv/test.py local.db` | All four ignored | Exit 0; all four printed | [validation](../../../evidence/member-1/phase-01/validation.md) |
| `sharp` SVG-to-PNG + visual inspection | Readable architecture | Exit 0, 1500 × 950; preview inspected; region/AZ boundary and label collision corrected and final rendering re-inspected | [SVG](../../architecture.svg), [validation](../../../evidence/member-1/phase-01/validation.md) |
| `npx --no-install mmdc --version` | Mermaid renderer available | Exit 1, executable unavailable; source reviewed as text only; no render or parser pass claimed | [validation](../../../evidence/member-1/phase-01/validation.md) |
| `git diff --cached --check` | No whitespace errors in foundation | Exit 0 before foundation commit | Git commit `16bff155eae6790b564e5fa13106b85c12df21f5` |
| `git diff --cached --check` (report) | No whitespace errors | Exit 0 before report commit | Local staged report |
| Runtime/AWS/benchmark tests | Actual working behavior | Not run: no implementation or deployment in phase | Pending |

The first local validation check failed due to its own incorrect configuration-table matching, then again due to an overescaped regex. The checker was corrected to inspect table rows and passed. `cairosvg` was unavailable; bundled `sharp` rendered the SVG. Windows Git warned it may convert LF to CRLF on checkout; staged diff check passed.

## Open work and dependencies

- Confirm whether the alternate-named blueprint is the requested exact document; inspect any different source before relying on its product-specific instructions. Team must review design, API, auth, EBS mount, image and configuration contracts; named owners are placeholders.
- Obtain instructor approval for topic, deployment and costs. Prepare the actual Week 11 proposal including named team and a sourced preliminary cost/risk estimate; neither approval nor estimate has been established.
- M1/M4: implement application and tests only after next phase authorization; M2: network/EC2; M3: IAM/S3/EBS and restore; M4: production Docker/deployment; M5: CLI, cost, operations; M6: integration tests and final documentation. These are assignments, not recorded completed work.
- Complete three sourced research decisions with alternatives and one actual measurement; test T1–T8, validate allowed/blocked paths and IAM, perform backup/restore and compare as-built architecture. Instructor approval, application development, production Docker, AWS deployment, research measurements and as-built validation remain pending.

## Commits, push and readiness

Foundation commit: `16bff155eae6790b564e5fa13106b85c12df21f5` (`Document project requirements and proposed architecture`). `git push origin member-1/architecture-research` exited 0 and advanced the remote from `707203a` to that commit. This report is intentionally a separate subsequent commit; its own future hash and push cannot be truthfully embedded here. Verify the branch's remote head after the report commit/push. No other branch was pushed or merged.

**Recommendation:** review this report and clarify the exact blueprint, demo authentication over HTTP, and shared interface decisions before authorizing Phase 02. This report does not itself authorize the next phase.
