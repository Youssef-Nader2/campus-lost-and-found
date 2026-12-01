# Preliminary cost assumptions

**Planning scenario, not an invoice or lab credit.** Proposed `us-east-1`, USD; published prices checked 2026-12-01. Instance availability, actual resource sizes/usage, taxes, discounts, transfer, retained object versions, and lab restrictions remain unverified. Assume Linux on-demand `t3.small`, one in-use public IPv4 address for the same hours as EC2, no NAT gateway, 8 GB gp3 root plus 10 GB gp3 data retained for the entire 30-day month, 2 GB-month of incremental snapshot storage, 1 GB-month of S3 Standard objects **including retained versions**, 1,000 PUT and 5,000 GET, and 1 GB outbound internet transfer. No extra gp3 IOPS/throughput, additional snapshots or other services are assumed. These are synthetic usage assumptions, not measurements.

| Component | 30 hours EC2 + 30-day retained storage | 720 hours EC2 + 30-day retained storage |
|---|---:|---:|
| Linux `t3.small` | 30 × $0.0209/h = $0.627 | 720 × $0.0209/h = $15.048 |
| Public IPv4 in use | 30 × $0.005/h = $0.150 | 720 × $0.005/h = $3.600 |
| Root + data gp3 | 18 GB-month × $0.08 = $1.440 | $1.440 |
| Standard incremental snapshot storage | 2 GB-month × $0.05 = $0.100 | $0.100 |
| S3 Standard storage | 1 GB-month × $0.023 = $0.023 | $0.023 |
| S3 requests | 1,000 PUT × $0.005/1K + 5,000 GET × $0.0004/1K = $0.007 | $0.007 |
| **Scenario subtotal before transfer, taxes, discounts, or extra usage** | **$2.347** | **$20.218** |
| Outbound transfer | 1 GB × applicable current regional rate; not included | Same assumption |

The scenario subtotals are **not complete monthly totals or upper bounds** and do not describe current project usage. AWS lists $0.0209/hour for Linux `t3.small` on its [T3 pricing page](https://aws.amazon.com/ec2/instance-types/t3/), $0.005/hour per in-use public IPv4 on [VPC pricing](https://aws.amazon.com/vpc/pricing/), gp3 capacity pricing on [EBS pricing](https://aws.amazon.com/ebs/pricing/), and standard snapshot storage at $0.05/GB-month in its [snapshot pricing documentation](https://docs.aws.amazon.com/ebs/latest/userguide/snapshot-archive-pricing.html). [S3 pricing](https://aws.amazon.com/s3/pricing/) varies by region, storage class, request type, and retained versions; the sample Standard and request rates above are planning inputs only. The 1 GB transfer assumption, taxes, billing adjustments, free tier, and any T3 unlimited CPU-credit charge are excluded. The configured `campus-lab` session returned `ExpiredToken`, so no current bill, resource inventory, or AWS Pricing Calculator estimate could be confirmed.

Stopping EC2 does not delete EBS, snapshots or S3 objects, so those remain billable for their retention period. Public IP charges depend on whether an address remains allocated/in use; this scenario assumes one address is billed only for the stated hours. No free-tier eligibility, zero lab cost, credit amount, current balance, or account permission is assumed. A current calculator total and cost-cleanup recommendation remain pending a valid lab session and verified usage; no AWS resource was created for this estimate.

The [integration cost cross-check](integration-cost-review.md) adds verified S3 price-list entries and illustrative EBS/snapshot scenarios while leaving transfer, taxes and the final total pending.
