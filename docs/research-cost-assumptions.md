# Preliminary cost assumptions

**Estimated inputs, not an invoice:** proposed AWS `us-east-1`, USD, 2026-11-29, no deployed resources. M5 must validate actual permitted instance types, regional rates, usage, taxes and lab credit with the instructor. Rates may change. Assume a `t3.small` Linux on-demand EC2 instance (eligibility unverified), 8 GiB gp3 root and a separate 10 GiB gp3 data volume, provisioned for a full 30-day month, 2 GiB-month of incremental snapshots, 1 GB-month S3 standard storage including all versions, 1,000 PUT and 5,000 GET requests, and 1 GB internet egress. These are illustrative assumptions, not observed usage. Snapshot billed storage and S3 versions depend on actual data and retention. No NAT gateway is included; charges apply if one is added. EBS volumes and snapshots continue billing when an instance is stopped until deleted; address usage depends on allocation and state.

| Usage | Classroom: 30 hours | Continuous: 720 hours |
|---|---:|---:|
| EC2 | 30 × unknown regional hourly rate | 720 × unknown regional hourly rate |
| Public IPv4 assumed in use for same hours | 30 × $0.005 = $0.15 | 720 × $0.005 = $3.60 |
| EBS capacity | 18 GiB-month × unknown gp3 rate, plus any extra provisioned IOPS/throughput | Same assumption |
| Snapshots | 2 GiB-month × unknown snapshot rate | Same assumption |
| S3 | 1 GB-month × unknown storage rate + 1,000 PUT × unknown PUT rate + 5,000 GET × unknown GET rate | Same assumption |
| Egress | 1 GB × unknown applicable transfer rate | Same assumption |

The in-use public IPv4 rate is an example verified on [Amazon VPC Pricing](https://aws.amazon.com/vpc/pricing/), AWS, accessed 2026-11-29. It is not a total: all other rates remain unknown rather than guessed. Check applicable tiers, units, IPv4 release behavior, minimums, data transfer direction and account-specific terms. Pricing model sources: [EC2 On-Demand Instance Pricing](https://aws.amazon.com/ec2/pricing/on-demand/), [Amazon EBS Pricing](https://aws.amazon.com/ebs/pricing/), [Amazon S3 Pricing](https://aws.amazon.com/s3/pricing/) and [AWS Fargate Pricing](https://aws.amazon.com/fargate/pricing/), AWS, all accessed 2026-11-29. No free-tier or free-lab assumption is made. M5 should build a complete calculator estimate and cleanup plan after approval.
