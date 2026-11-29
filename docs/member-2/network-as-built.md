# Network as built — 29 November 2026

**Status: network configuration created and independently described.** Scope is the user's authorized Phase 02 only. Profile `campus-lab`, region `us-east-1`, AZ `us-east-1a`. User confirmed course/instructor and team approval, sufficient lab credit/session time, and that the profile points to the approved lab; exact balances and expiry time were not recorded. Both subnets share one AZ: this design is not highly available. M3 must use the eventual EC2 AZ for its EBS data volume.

| Actual project resource | Project-only ID | Observed configuration |
| --- | --- | --- |
| `campus-lf-vpc` | `vpc-075df67be0e2755b0` | `10.0.0.0/16`, available; DNS support and DNS hostnames enabled |
| `campus-lf-public` | `subnet-0aa3f7f9b6ed2c83c` | `10.0.1.0/24`, available, `us-east-1a`; auto-public IPv4 disabled |
| `campus-lf-private` | `subnet-019de7cbf7eb50ef5` | `10.0.2.0/24`, available, `us-east-1a`; auto-public IPv4 disabled |
| `campus-lf-igw` | `igw-0fd7e26c421b78335` | Available attachment to the project VPC |
| `campus-lf-public-rt` | `rtb-0fb2ad01ee259f7cc` | Active VPC local route and active `0.0.0.0/0` route to the project IGW; explicit association `rtbassoc-0ee24e755ddcf29b0` to public subnet |
| `campus-lf-private-rt` | `rtb-0e82d247d2c2ce1ac` | Active VPC local route only; explicit association `rtbassoc-0634cd48cd99b65f4` to private subnet |

AWS automatically created the project's main route table `rtb-0db41e449e0c32fec`, default security group `sg-059bbcaaa7c8a7e54`, and default network ACL `acl-07bee7d7e8d7f8856`. The main route table remains local-only. These are inherent VPC resources, not custom security groups or rules created by the script. No SG ingress edit was made. The six explicitly created resources have their requested `Name`, `Project=CampusLostAndFound`, `ManagedBy=Member2`, `Phase=02`, `Environment=learner-lab` and `RunId=m2p02-60eadb64d10c` tags; these tags were independently validated.

Both subnets have IPv4 auto-assignment disabled. **M2/M4 handoff:** a later authorized Phase 03 launch must explicitly request a public IPv4 for an instance if required. A public subnet route alone does not make an instance reachable: address, security group, network ACL and service must also permit the path. No instance, public IP, NAT gateway, deployment, SSH access or demo ingress was created. The independent checks found zero project instances, zero project NAT gateways and zero project-tagged Elastic IPs. This does not prove the absence of unrelated or untagged account resources. The existing default VPC was not targeted; aggregate inventory changes match one VPC, two subnets, one IGW, three route tables (including inherent main), and one inherent SG, but unrelated resource content was not independently compared.

[Actual inventory](../../evidence/member-2/phase-02/post-inventory.json), [validation results and exact describe arguments](../../evidence/member-2/phase-02/post-validation.json), and [project manifest and write/wait command journal](../../evidence/member-2/phase-02/project-manifest.json) contain only project identifiers; the repository was verified private. The writable recovery manifest is also kept outside the worktree. Do not copy identifiers to a public repository without review. The [diagram](network-diagram-as-built.mmd) is Mermaid source; no renderer was available for this phase.

Course assignment pp. 3 and 8 require a public/private custom VPC when allowed, permit `us-east-1`, and say NAT is not required; the confirmed blueprint p. 3 proposes the selected CIDRs. See official [VPC routing and IGW documentation](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Internet_Gateway.html). Configuration evidence is partial R2 evidence only; R1 and actual R2 allowed/blocked path tests remain pending. User approval here does not authorize later EC2, storage, deployment or public traffic.
