# M2 handoff: compute and networking

- **Ownership:** EC2/VPC/network configuration and as-built documentation in M2's agreed infrastructure paths; coordinate shared `docs/architecture.*`, `docs/security-design.md` and `docs/requirements-traceability.md` before editing. Do not treat the proposed diagram as deployed.
- **Dependencies/inputs:** approved lab access, `us-east-1` or other permitted region/AZ and instance type; proposed VPC `10.0.0.0/16`, public `10.0.1.0/24`, private `10.0.2.0/24`, Linux EC2, approved demo source CIDRs and authorized SSH CIDR. Confirm team/instructor approval and cost.
- **Tasks/output:** create/document VPC, public IGW default route and private local-only route, security groups, one EC2 and bootstrap. Permit demo HTTP :80 only to approved sources, SSH :22 only to authorized sources, and no DB :5432 ingress. Coordinate safe admin access with M4; do not expose the loopback admin service. No NAT or second EC2 is required by the proposed core design.
- **Tests/evidence:** record region/AZ, resource IDs, AMI, rules and traffic paths; demonstrate at least one allowed path and two blocked paths with dated commands and outcomes. Record lab errors and instructor-approved alternatives, plus an as-built diagram.
- **Acceptance:** M6 independently reproduces allowed/blocked tests; M3 confirms same-AZ EBS and role, M4 confirms deployment and admin boundary. Actual resources and approvals are pending.

Integration baseline for app/contracts: `0f9bc6318785b3723850fc0115f7a95212e7e54c`; Phase 06 report baseline: `aec99361482d4c56977dd600504a251a5cb30487`. Use the final verified Phase 07 branch head from delivery, after team review, as the candidate integration revision.
