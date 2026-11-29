# Integration review: preliminary cost cross-check

**Indicative planning scenario, not a quote or invoice.** Checked 2026-11-29, USD, `us-east-1`, no AWS resources created. The [proposal](proposal.md) retains its conservative EC2 + IPv4 subtotals; this supplement explores the missing storage components. Rates, units, billing periods, taxes, aggregate transfers and lab permissions require M5's current calculator/account verification before submission. No free-tier eligibility or credit is assumed.

Assume one on-demand Linux `t3.small` and one in-use public IPv4 for 30 or 720 hours, 8 GiB root and 10 GiB gp3 data retained the **whole 30-day month**, 2 GiB-month of billed incremental snapshots, 1 GB-month S3 Standard **including versions**, 1,000 PUT, 5,000 GET and 1 GB internet egress. No extra provisioned performance, NAT or other optional services are included. A stopped instance does not delete EBS, snapshots or S3 objects.

| Component | Assumed rate / derivation | 30 h | 720 h |
|---|---|---:|---:|
| EC2 | $0.0209/h × hours | $0.627 | $15.048 |
| IPv4 in use | $0.005/h × hours | $0.150 | $3.600 |
| gp3 root + data, 30 days | **Illustrative** $0.08/GiB-month × 18 GiB | $1.440 | $1.440 |
| Incremental snapshots | **Illustrative** $0.05/GiB-month × 2 GiB-month | $0.100 | $0.100 |
| S3 Standard storage | $0.023/GB-month × 1 GB-month | $0.023 | $0.023 |
| S3 PUT requests | $0.005/1,000 × 1,000 | $0.005 | $0.005 |
| S3 GET requests | $0.0004/1,000 × 5,000 | $0.002 | $0.002 |
| **Illustrative subtotal** | Sum of above assumptions | **$2.347** | **$20.218** |
| Internet egress and taxes | 1 GB × applicable egress rate + applicable tax | **Unpriced** | **Unpriced** |

The subtotal is **not a complete total or upper bound**. EBS gp3 and snapshot values above are illustrative rates from AWS examples, not an independently queried current regional price-list quote; actual snapshot billing depends on retained changed blocks. For 1 GB egress, an AWS aggregate allowance may apply, but eligibility and other account traffic are unknown, so the charge is not assumed to be zero. IPv4 is assumed billed only during instance hours; a retained address may incur additional charges. AWS pricing and eligible discounts can change.

Sources opened 2026-11-29: [AWS T3 instance prices](https://aws.amazon.com/ec2/instance-types/t3/) and [VPC IPv4 pricing](https://aws.amazon.com/vpc/pricing/); AWS's [us-east-1 gp3 cost example](https://docs.aws.amazon.com/solutions/latest/cloud-migration-factory-on-aws/cost.html) and [EBS snapshot example](https://aws.amazon.com/ebs/pricing/); the public [S3 us-east-1 Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonS3/current/us-east-1/index.json), publication `2026-11-27T22:33:27Z`, for S3 Standard storage and request rates; and [EC2 data transfer pricing](https://aws.amazon.com/ec2/pricing/on-demand/). No AWS account operation, paid resource, personal credential or instructor approval was used. M5 must verify current regional gp3/snapshot/transfer rates and complete the proposal estimate.
