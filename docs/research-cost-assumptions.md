# Member 5 AWS cost review

**Pricing checked:** 2026-12-01. **Region:** `us-east-1`. **Currency:** USD. These are planning calculations, not an invoice, lab-credit balance, or promise of final charges. See the [live operations report](member-5/PHASE_02_REPORT.md) for the verified resource and cleanup state.

## Observed inventory and account billing

- Existing Linux `t3.small`; no instance was created for this review.
- Two retained encrypted gp3 volumes, 8 GiB each (root and data). The data volume remains attached to the stopped instance.
- One completed encrypted snapshot sourced from the 8 GiB data volume. Exact billable snapshot block bytes were not exposed by the available inventory read, so snapshot costs below use a clearly labeled full-volume scenario.
- One private, encrypted, versioned S3 bucket with 8 object versions totaling 723,342 bytes. This is the sum of version sizes, using the Standard storage rate for the estimate.
- One ephemeral public IPv4 while the instance is running; it is released when this instance stops. No Elastic IP, NAT gateway, or load balancer was created.
- Cost Explorer returned **$0.1178298847 account-wide** for query window `Start=2026-11-01`, `End=2026-12-01`. It cannot be attributed to this project and is not presented as a final invoice. Lab credits, adjustments, tax and billing lag may differ.

## Published rates and scenarios

Rates are the published examples for Linux `t3.small`, gp3 storage, an in-use public IPv4 and S3 Standard. Actual billing depends on AWS account terms and usage. AWS bills EC2/IPv4 by time in use, EBS by provisioned capacity, and snapshots by stored changed blocks.

| Component | Rate/input | 2-hour demo | 30-day running scenario |
|---|---:|---:|---:|
| Linux `t3.small` | $0.0209/hour | $0.0418 | $15.048 |
| In-use public IPv4 | $0.005/hour | $0.0100 | $3.600 |
| Root + data gp3 | 16 GB × $0.08/GB-month | retained-storage charge separate | $1.280 |
| Snapshot storage | Scenario: 8 GB × $0.05/GB-month | separate | $0.400 |
| S3 Standard storage | 0.000723 GB × $0.023/GB-month | separate | $0.0000166 |
| S3 requests | Example only: 1,000 PUT/LIST and 5,000 GET | separate | $0.007 |
| **Compute + IPv4 for demo** | excludes retained storage and requests | **$0.0518** | — |
| **Running scenario subtotal** | excludes data transfer, tax, discounts and excess CPU credits | — | **$20.3350/month** |

The **stopped-storage scenario** is approximately **$1.6800/month**: $1.28 gp3 + $0.40 illustrative full-volume snapshot + $0.0000166 S3. It excludes any future requests and transfer. No public IPv4 is retained by this stopped instance. Snapshot billing can be lower because only stored changed blocks are billed; the 8 GB scenario is not an observed snapshot byte count.

The two-hour demo compute/IP figure is `2 × ($0.0209 + $0.005)`. A 30-day running estimate is `720 × ($0.0209 + $0.005) + 16 × $0.08 + 8 × $0.05 + 0.000723 × $0.023 + $0.007`. The storage/request assumptions continue across the period whether compute is on or off.

Outbound transfer is not measured and is excluded; regional egress, aggregate free allowances, taxes and lab credits may change the charge. `t3.small` CPU-credit behavior can add charges when configured for unlimited mode. The instance used basic CloudWatch monitoring; no paid alarm, detailed monitoring, custom metric, NAT or load balancer was enabled. S3 versions remain billable until separately and explicitly cleaned up.

## Official pricing references

- [Amazon EC2 T3 pricing](https://aws.amazon.com/ec2/instance-types/t3/)
- [Amazon VPC public IPv4 pricing](https://aws.amazon.com/vpc/pricing/)
- [Amazon EBS gp3 and snapshot pricing](https://aws.amazon.com/ebs/pricing/)
- [Amazon S3 pricing](https://aws.amazon.com/s3/pricing/)
