# M1 — Architecture and research

## Responsibilities

Own the problem framing, two user workflows, architecture, alternatives and integration story. The M1 branch contains the requirements, database foundation, FastAPI API, local UI and image experiment. Distinguish these branch artifacts from the student's personal implementation and review.

## Live demonstration

[Architecture and workflow](../../architecture.md) · [EC2 decision](../../adr/001-compute-selection.md) · [Image experiment](../../research-summary.md) · [Final as-built diagram](../../member-6/aws-as-built.png). Open the operator-approved site and show HTTP 200 on `/health`. Trace the create and retrieve flows, then hand off to M2.

## Questions and model answers

**Why a single EC2 host with Compose?** It met the lab's EC2 and multi-container requirements, supported controlled host/EBS access, and kept operations small. ECS/Fargate can reduce host maintenance at the cost of more service integration. The single host and AZ are failure domains.

**What persists and where?** Rows and metadata live in PostgreSQL on the EBS filesystem. Uploaded PNG bytes live in private S3, with the row retaining its object key. Different storage and access semantics justify the split.

**Cross-area — What proves the DB stays off the internet?** Read live SG ingress for 5432, inspect the DB's empty Docker host port bindings, and show DB-backed app health. The timeout is a separate reachability observation.

## What-if troubleshooting

Search yields unexpected reports. Reproduce the same keyword, kind and category. Check requested values and the returned fixture, compare an unrelated category, and inspect application logs without showing report data. A healthy endpoint alone does not establish filter correctness.

## Design justification

Use ADR 001 for EC2 versus managed compute and ADR 003 for the measured slim image comparison. Explain the controlled 1.59 GB versus 306 MB comparison and why it is distinct from the later release build.

## Contribution confirmation

`16bff15` architecture/requirements, `99c46a8` DB foundation, `57eea5a` API, `46b0762` UI/storage, `e1cf802` image experiment, merged through `4ecf7af`. Confirm which decisions, measurements, edits and reviews the student personally performed.

Record one independent explanation, one successful live step and one cross-area answer with reviewer and date. [Master runbook](../MASTER_DEMO_RUNBOOK.md) · [Contribution record](../../../CONTRIBUTIONS.md)
