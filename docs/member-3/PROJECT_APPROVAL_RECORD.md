# Project approval record and course brief reconciliation

Recorded: 2026-11-30

## Approval status

The user explicitly stated in this conversation that the instructor and entire team approved the project proposal, architecture, and all AWS resources required by the official CSE363 assignment for Members 1–6. The confirmed scope includes EC2, VPC, IAM, EBS, snapshots, S3, Docker deployment, monitoring, and testing. The user also authorized this Member 3 Phase 03 execution window, including the existing instance, the separate data volume already provisioned for this phase, bounded guest access, validation, cleanup, commit, and push.

This record documents the user's statement. No separate instructor email or signed approval document was inspected in this worktree. Earlier proposal and phase documents that say approval pending describe the state when they were written and are superseded by this confirmation. Approval does not mean implementation acceptance tests have passed.

## Course requirement that governs the IAM choice

The official CSE363 assignment, pages 4–6, makes EBS persistence and instructor approval part of the project requirements. Page 8 describes the pre-provisioned LabInstanceProfile/LabRole as the AWS Academy alternative when creating a custom role or policy is restricted. The course brief therefore does not require a new narrowly scoped role solely to proceed with this assignment alternative.

The existing LabRole is broader than the application's intended S3 access. Its policy limitations, three policy documents that were not readable, and prior IAM simulator findings remain documented. LabRole was not modified. The existing LabInstanceProfile was associated with the project EC2 instance and the association was verified with fresh AWS CLI reads. This does not establish least privilege or live application S3 allow/deny behavior; R3/T6 evidence remains incomplete.

## Scope and limits

This approval record does not claim that the production application, PostgreSQL, private versioned S3, snapshots, container persistence, monitoring, or integrated acceptance have been deployed. Member 3 Phase 03 provides a real encrypted EBS mount, UUID-based persistence, and a synthetic file persistence check across an EC2 stop/start. Snapshot/restore and database/container persistence remain later work.

See the [updated proposal PDF](../../output/pdf/Campus_Lost_and_Found_Proposal_Updated.pdf), [Phase 03 report](PHASE_03_REPORT.md), and [Phase 02 reconciliation](PHASE_02_REPORT.md#course-brief-and-approval-reconciliation).