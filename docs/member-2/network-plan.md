# Proposed network and ownership

**Status: proposed only.** The plan supports the Member 1 R1/R2 architecture and the M2 handoff without changing shared contracts. Its layout is in [network-diagram.mmd](network-diagram.mmd). Resource creation and demo exposure require separate authorization and applicable team/instructor approval.

| Component | Proposed configuration |
| --- | --- |
| Region and zone | `us-east-1`, `us-east-1a`; recheck offering, capacity and restrictions |
| Custom VPC | `10.0.0.0/16`, DNS support and hostnames as needed |
| Public subnet | `10.0.1.0/24` in selected zone; associate an explicit public route table |
| Private subnet | `10.0.2.0/24` in selected zone; associate an explicit private route table |
| Internet | Attach one internet gateway to the custom VPC. Public table has the VPC local route and `0.0.0.0/0` to that gateway. Private table has the VPC local route and no direct internet route. No NAT gateway is planned. |
| Compute | One Linux EC2 instance in the public subnet; assign a public IPv4 only when required. Do not create an instance merely to populate the private subnet. |
| Storage | M3 plans a same-AZ EBS data volume and S3 integration. PostgreSQL stays on internal Docker networking; do not publish its port. |

An internet gateway route makes a subnet public, but an IPv4 internet connection also needs a public IPv4 address, appropriate security-group rules, network ACLs, and a listening service. Route tables select a path; stateful security groups allow or deny traffic for the attached interface. The private subnet has no direct route to the gateway and cannot reach the internet through this proposed design. See [AWS internet gateway documentation](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Internet_Gateway.html).

Proposed instance security group, to be applied only after authorization:

| Inbound | Source and conditions |
| --- | --- |
| TCP 22 | Student's approved current public `/32` only; confirm privately and never publish the actual address. No unrestricted SSH. |
| TCP 80 | Approved synthetic-demo source CIDRs only, and only after the demo release gate. The actual approved CIDRs are pending. |
| TCP 5432 and 8001 | No public inbound rule. PostgreSQL remains internal; the admin service binds to loopback. |
| TCP 8000 | No independent public inbound rule. M4 must confirm the reviewed host-to-container port mapping from approved HTTP port 80 to the application. |

Egress must support the approved bootstrap, DNS and any required AWS endpoints; document the actual rules and tighten them as feasible. A loopback-only admin endpoint requires a separately approved secure transport, such as a carefully scoped SSH tunnel, before remote administration; do not expose Basic authentication publicly. An automatically assigned public IP can change after a stop/start, so refresh any approved demo endpoint and source allowlist as needed. Network tests and deployed app endpoint tests remain pending until actual resources are authorized and built.
