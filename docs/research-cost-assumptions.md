# Preliminary cost assumptions

**Planning estimate, not an invoice or lab credit.** Proposed `us-east-1`, USD; sources checked 2026-11-29. Instance availability, rates, tax, actual utilization and lab restrictions need M5/instructor confirmation. Assume Linux on-demand `t3.small`, one in-use public IPv4 address for the same hours as EC2, no NAT gateway, 8 GiB gp3 root plus 10 GiB gp3 data retained for the entire 30-day month, 2 GiB-month of incremental snapshot storage, 1 GB-month of S3 Standard objects **including retained versions**, 1,000 PUT and 5,000 GET, and 1 GB outbound internet transfer. No extra gp3 IOPS/throughput, additional snapshots or other services are assumed. These are synthetic usage assumptions, not measurements.

| Component | Rate / 30 hours EC2 | Rate / 720 hours EC2 |
|---|---:|---:|
| Linux `t3.small` | 30 × $0.0209/h = $0.627 | 720 × $0.0209/h = $15.048 |
| Public IPv4 in use | 30 × $0.005/h = $0.150 | 720 × $0.005/h = $3.600 |
| **Priced subtotal only** | **$0.777** | **$18.648** |
| Root + data gp3 | 18 GiB-month × regional rate (unverified) | Same 30-day retention |
| Snapshots | 2 GiB-month × regional snapshot rate (unverified) | Same retention assumption |
| S3 storage and version growth | 1 GB-month × regional S3 rate (unverified) | Same assumption |
| S3 requests | 1,000 PUT × regional PUT rate + 5,000 GET × regional GET rate (unverified) | Same assumption |
| Outbound transfer | 1 GB × applicable regional egress rate (unverified) | Same assumption |

The priced subtotals omit storage, snapshots, S3, transfer and taxes and are **not complete monthly totals or upper bounds**. AWS's [T3 instance page](https://aws.amazon.com/ec2/instance-types/t3/) lists $0.0209/hour for Linux `t3.small` in Northern Virginia, and [VPC pricing](https://aws.amazon.com/vpc/pricing/) lists $0.005/hour for an in-use public IPv4. AWS [EBS pricing](https://aws.amazon.com/ebs/pricing/) illustrates $0.08 per GB-month in a region, but this example alone does not verify the current `us-east-1` rate; $1.44 for 18 GB-month would be illustrative only. Consult [S3 pricing](https://aws.amazon.com/s3/pricing/) for applicable storage, requests and transfer, including retained versions. All sources accessed 2026-11-29.

Stopping EC2 does not delete EBS, snapshots or S3 objects, so those remain billable for their retention period. Public IP charges depend on whether an address remains allocated/in use; the table assumes it is billed only for the stated hours. No free-tier eligibility, zero lab cost, credit amount, or account permission is assumed. Member 5 must use the current regional pricing calculator and verified usage to complete totals and cleanup guidance; no AWS resource was created for this estimate.

The [integration cost cross-check](integration-cost-review.md) adds verified S3 price-list entries and illustrative EBS/snapshot scenarios while leaving transfer, taxes and the final total pending.
