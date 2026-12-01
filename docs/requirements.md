# Requirements and course obligations

Source: `CSE363_Cloud_Computing_Project_Updated.pdf`, pp. 1–9 (assignment takes precedence). Page numbers are PDF pages. The separately supplied proposed campus blueprint informs product-specific choices, not proof of approval or implementation. Current R/T evidence and statuses are maintained in the [Member 6 integrated matrix](member-6/REQUIREMENTS_AND_TEST_MATRIX.md); this document defines the acceptance requirements.

## Functional and quality requirements

The assignment requires two meaningful workflows including creation/update and later retrieval, persistent data and a legitimate object-storage use (p. 2). The team's proposed product adds report creation, search/filter/details, optional photos and authorized persistent status updates ([scope](project-scope.md)). Validate inputs and use synthetic data. Proposed operational qualities include internal DB isolation, controlled image access, recoverability and reproducibility; they are acceptance goals until verified.

## Compulsory technical requirements

- **R1 EC2 (p. 3):** At least one Linux EC2; document AMI, type, region/AZ and rationale, server bootstrap, restricted inbound/administrative access; actually deploy and provide an endpoint during the approved demo.
- **R2 network isolation (pp. 3–4):** Custom VPC, public/private subnets, route tables, IGW and security groups when permitted. Single EC2 Compose stack in public subnet; private subnet has no IGW route; no NAT required. Keep DB port unpublished and without SG ingress. Record one allowed and two blocked paths with commands, expected/actual outcomes. If required network operations are blocked, document error and instructor-approved alternative. A second private EC2 is optional bonus.
- **R3 IAM (p. 4):** Permission matrix for team, workload and S3; least privilege or instance role as permitted; explain role vs embedded keys; allowed and, where allowed, denied test or documented equivalent for restricted role creation. No committed secrets.
- **R4 EBS (p. 4):** Separate same-AZ volume, formatted/mounted and bound to meaningful container data. Demonstrate persistence after recreation and stop/start when feasible; explain container storage, Docker volumes and EBS. Snapshot and restore to new volume with sample verification, or document restriction and instructor-approved recovery plan.
- **R5 S3 (p. 4):** Bucket with meaningful use, upload/retrieve, versioning and prior version demonstration, controlled access through presigning or role access, Block Public Access unless essential and authorized, and EBS/S3 rationale. Static hosting does not substitute for EC2.
- **R6 Docker (p. 4):** Student-authored Dockerfile and .dockerignore; at least two useful Compose services, internal networking, secret-free .env.example, persistence, restart policy and health check; show build, start, logs, troubleshooting, recreation and clean deployment. Two image/runtime improvements and one measured comparison.
- **R7 CLI (p. 5):** At least three meaningful operations across at least two AWS services; a reusable safe script/sequence with inputs, comments, expected results and error handling, without credentials; compare one CLI advantage and limitation with console.
- **R8 operations/cost (p. 5):** EC2/available CloudWatch and Docker health/status/logs, realistic failure diagnosis and recovery, estimate for compute, EBS, S3, snapshots and potentially billable network with assumptions/region; hidden charges and tested cleanup. Never increase costs without instructor authorization.

## Minimum tests (p. 7)

T1 deployed endpoint and meaningful workflow; T2 two services communicate with status/logs/health; T3 record/file survives container recreation; T4 S3 version history and controlled access; T5 EBS snapshot and verified restore or approved substitute; T6 one allowed and two blocked network paths plus permitted IAM allowed/denied evidence; T7 AWS CLI and reusable script yield verifiable results; T8 diagnose and recover a stopped/unhealthy container. For each record goal, inputs/steps, expected and actual results, pass/fail, date and evidence. Actual results, provenance and remaining gaps are in the current [integrated matrix](member-6/REQUIREMENTS_AND_TEST_MATRIX.md).

## Milestones, deliverables and evaluation

- **A, Week 11:** 1–2 page proposal with title, problem, users, two workflows, initial diagram, preliminary cost/risk and six names/responsibilities; topic and deployment require instructor approval.
- **B, Week 13:** working local multi-container system, initial Dockerfile/Compose, EC2/VPC evidence and a create/retrieve vertical slice, with restrictions and risks.
- **C, Week 14:** one accessible team package/repository on Canvas with source/dependencies, Dockerfile(s), compose.yaml, .dockerignore, .env.example, complete README, as-built diagram, sanitized cloud/backup evidence, scripts/logs, 5–10 page report (excluding cover/references/appendices), tests, cost, sources, individual contributions and AI declaration. 12–15 minute demonstration plus questions; all six participate (pp. 6–7).

Rubric (20 marks, p. 7): problem/architecture/research 3; EC2/VPC/IAM 4; EBS/S3/persistence/recovery 4; Docker/deployment 4; CLI/observability/reliability/cost 2; testing/reproducibility/documentation 2; individual understanding/contribution/oral defense 1. A/B are compulsory, not separately graded. Exactly six students must contribute and understand beyond their roles (pp. 1–2).

Research (p. 5): at least three genuine decisions, each comparing at least two feasible options, criteria, one reliable source, evidence labeled measured/estimated/opinion, selection and limitations, at most one page each. At least one actual measurement or experiment is required. The repository contains four ADRs, a research synthesis and a measured image comparison; their scope and limitations are audited in the [integrated matrix](member-6/REQUIREMENTS_AND_TEST_MATRIX.md).

## Learner Lab and security (p. 8)

Only authorized lab accounts; regions `us-east-1`/`us-west-2`; monitor displayed lab credit. Sessions last up to four hours and EC2 stops; EBS/S3 persist and public IP may change. IAM user/role/policy creation and Billing/Cost Explorer are restricted: use available LabInstanceProfile/LabRole and document policy; temporary local lab credentials only, never commit; use Pricing Calculator and credit display. Short-lived presigned URLs expire with lab credentials. If CloudWatch is blocked use EC2 status, Docker stats/ps/logs. Other blocked operations need error evidence and instructor-approved alternatives. Public IPv4, idle Elastic IP, EBS, snapshots, versions and transfer can cost money; no chargeable infrastructure without approval. Use synthetic data and credit sources/AI; optional extensions never replace core requirements.
