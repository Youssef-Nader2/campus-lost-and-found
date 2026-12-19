# M4 — Docker and deployment

## Responsibilities

Own the image, Compose dependencies, migration/health semantics, synthetic browser run and controlled container recreation. Show app and DB as the two serving containers and the exited successful migration as a one-shot job.

## Live demonstration

[Dockerfile](../../../Dockerfile) · [Compose base](../../../compose.yaml) · [AWS mounts](../../../compose.aws.yaml) · [Guarded launcher](../../../scripts/deploy/start_aws_compose.py) · [Commands](../FINAL_DEMO_COMMANDS.md). Run the scoped Compose ps and log reads, demonstrate create/search/photo and the tunneled admin edit, then show the recorded 502 and recovery.

## Questions and model answers

**How did you prove recreation rather than service restart?** App and DB container IDs changed, migration exited zero, both new services were healthy, and the original PostgreSQL system ID, XFS UUID, bind source, seven preexisting rows, resolved fixture and PNG hash matched.

**Which runtime improvements can you defend?** A multi-stage image and an unprivileged runtime user reduce transferred artifacts and privileged execution. Compose health checks make readiness observable and log rotation limits local disk use.

**Cross-area — What costs continue with EC2 stopped?** Allocated gp3 storage, retained snapshot blocks and S3 versions remain chargeable. The dated cost table separates these from running compute and in-use IPv4.

## What-if troubleshooting

If HTTP 502 occurs, inspect app status and logs, Nginx upstream errors and whether PostgreSQL remains healthy. The rehearsed fault was an intentional app stop. Use the guarded systemd procedure and confirm recovery through readiness and the original fixture.

## Design justification

Compare operator-driven systemd recovery with an always-restarting container policy. The guarded flow checks storage and startup dependencies before service returns. The trade-off is that recovery needs an operator and incurs downtime.

## Contribution confirmation

`9a8b2fa` Docker setup, `4da2c20` metadata guard compatibility, `1a585bb` persistence/tunnel, `6eb819e` closeout, merged through `a11741c`. Confirm individual implementation, console activity, and manual/live tests.

Record one independent explanation, one successful live step and one cross-area answer with reviewer and date. [Master runbook](../MASTER_DEMO_RUNBOOK.md) · [Contribution record](../../../CONTRIBUTIONS.md)
