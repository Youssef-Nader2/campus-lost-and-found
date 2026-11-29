# ADR 001: EC2 or ECS on Fargate?

- **Question:** Where should the project's containers run?
- **Status/date/scope:** Selected for local design, 2026-11-29; instructor approval and lab feasibility pending. Assignment R1/R2/R6, future T1/T2/T6.
- **Criteria:** assignment compliance, control, operations, networking/storage, scaling, recovery and cost.

| Alternative | Benefits | Costs and limits |
|---|---|---|
| One Linux EC2 + Docker Compose | Direct OS/Docker and EBS control; fits required EC2/Compose demonstration. | Team patches and operates host, protects SSH, manages backups and recovery. One instance is a single point of failure. |
| ECS orchestration + Fargate compute | ECS schedules containers; Fargate runs tasks without managing EC2 clusters, and can scale tasks. | Requires task, network, IAM and storage design; cost is based on allocated task resources/duration. Does not by itself demonstrate required EC2/Compose stack. Lab availability is unverified. |

ECS is orchestration; Fargate is one capacity option. AWS documents its server-management model and per-task network/IAM configuration in [Architect for AWS Fargate for Amazon ECS](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/AWS_Fargate.html), Amazon Web Services (AWS), accessed 2026-11-29. ECS can also use EBS with service-specific lifecycle and constraints: [Use Amazon EBS volumes with Amazon ECS](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/ebs-volumes.html), AWS, accessed 2026-11-29. Fargate pricing has vCPU, memory and other applicable dimensions: [AWS Fargate Pricing](https://aws.amazon.com/fargate/pricing/), AWS, accessed 2026-11-29.

**Engineering judgment:** retain one EC2 with two cooperating Compose services because the course explicitly requires actual EC2 and Compose evidence. No availability claim is made about ECS/Fargate in the Learner Lab, and no HA is implied. No local runtime comparison or cloud cost measurement has been performed. Reconsider managed tasks if a real service needs operational delegation or horizontal scaling and permissions, workload, persistent storage, recovery and costs have been validated. **Handoff:** M2 network/EC2, M4 packaging, M5 cost, M6 T1/T2/T6 evidence.
