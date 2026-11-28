# Campus Lost & Found

A proposed campus lost-property reporting and retrieval system for the CSE363 six-person cloud project. Students can create and search lost/found reports; authorized staff can update status. Use synthetic data only.

**Phase 01: design/foundation.** Instructor approval, application development, deployment and all runtime tests remain pending. This repository does not yet contain a runnable application. No AWS resources were provisioned in this phase.

The proposed solution runs FastAPI/Jinja2/Bootstrap and PostgreSQL as two cooperating Compose services on one Linux EC2 instance. The DB files live on a separate EBS volume; optional photos live in private versioned S3. HTTP on port 80 is for a synthetic-data demonstration only. See [architecture](docs/architecture.md), [diagram](docs/architecture.svg), [data flows](docs/data-flow.md), and [security design](docs/security-design.md).

## Design and review

- [Project scope](docs/project-scope.md), [requirements](docs/requirements.md), [traceability](docs/requirements-traceability.md)
- [Database design](docs/database-design.md), [integration contracts](docs/integration-contracts.md), [Phase 01 report](docs/reports/member-1/PHASE_01_REPORT.md)
- [Contributions](CONTRIBUTIONS.md) and [AI assistance](AI_ASSISTANCE.md)

## Responsibilities and planned layout

M1: architecture, research, application foundation and integration contracts; M2: EC2/network; M3: IAM/EBS/S3; M4: Docker/deployment; M5: automation/cost; M6: tests/documentation. All members share integration and demonstration responsibilities. Names are not yet confirmed.

Future directories are planned, not proof of implementation: `app/` for application, `tests/` for verification, `infra/` for cloud configuration, `scripts/` for operations, `evidence/` for sanitized results, `docs/adr/` for research decisions, `docs/handoffs/` for coordination, and `docs/reports/member-1/` for phase reports. Implement and document startup, deployment, tests, troubleshooting and teardown in later phases.
