# Phase 03 EC2 as built — partial validation

On 2026-11-29, one authorized project EC2 instance was created and independently confirmed **stopped**. No application was deployed. Project-only IDs below are recorded in a verified private repository; account IDs, addresses and keys are excluded.

| Resource | Actual observation |
| --- | --- |
| Instance | `i-016a84a09432e5e7b`, `t3.small`, Amazon-owned AL2023 x86-64 image `ami-0ba6f88277b01a779`, `us-east-1a`, project public subnet; stopped |
| Root volume | `vol-0bd5ccf59cf0e03cb`, 8 GiB encrypted gp3, delete-on-termination enabled; attached and retained while stopped |
| Security group | `sg-01622f275d00e010d`, project-owned; sole inbound rule TCP 22 from the privately approved current `/32`; default outbound IPv4 permitted for package bootstrap |
| Metadata and profile | IMDSv2 required, endpoint enabled and hop limit 1 verified while running; no instance profile attached; T3 standard CPU credits verified |
| Addressing | An ephemeral public IPv4 was observed while running; no public IPv4 was present after stop. The actual address and approved source are not recorded here. A later start can receive a different address. |

The instance, root volume and SG carry the expected project/phase/run ownership tags. Both EC2 system and instance health checks passed while running. Independent post-stop reads found exactly one non-terminated instance in the project VPC, one root volume mapping, no project NAT gateway or project-tagged EIP, and no attached instance profile. These scoped checks do not establish global account state. See [sanitized independent inventory](../../evidence/member-2/phase-03/recovery/final-inventory.json) for project-only IDs, checks and actual API outcomes.

**Bootstrap and SSH remain unverified.** On 2026-11-29, fresh cached and latest AWS CLI console reads were inspected in JSON and text forms. The logs contain a cloud-init completion marker but no trusted host fingerprint or host public key. The CLI JSON parser was verified against AWS's decoded-output behavior; no raw log was retained. The project user data matches the local bootstrap script, but execution and Docker status are not established. The last successful live state read independently confirmed the instance stopped; a later post-push read was blocked by `ExpiredToken`, with no restart or AWS write after the successful check. Serial Console account access and simulated IAM permission are available as a candidate read-only boot-log path while running; no session or restart was attempted because this follow-up lacked fresh dashboard values and explicit restart authorization. See [bootstrap validation](ec2-bootstrap-validation.md), the [trusted SSH evidence](../../evidence/member-2/phase-03/trusted-ssh/investigation.json), and the [completion report](../reports/member-2/PHASE_03_COMPLETION_REPORT.md). R1 remains partial; R2 and T1–T8 still require their assigned future acceptance tests.

The instance was provisioned in the [Phase 02 public subnet](network-as-built.md) with an ephemeral IPv4 explicitly requested because subnet auto-assignment is disabled. M3 owns any later LabRole/profile decision and separate same-AZ data EBS; M4 owns Compose/application deployment and later service ingress. No role, data EBS, S3, public app ingress, NAT or EIP was created in this phase.
