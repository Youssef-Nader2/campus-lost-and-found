# Member 2 final report

## Summary

Member 2 completed the approved AWS network foundation and bounded EC2 bootstrap/validation for the Campus Lost & Found project. The verified run configured a custom VPC with separate public/private subnets and route tables, bootstrapped one existing EC2 instance, validated trusted SSH and Docker readiness, ran controlled network checks, then removed temporary test access and stopped the instance while preserving its encrypted root disk. No application was deployed. The EC2 stopped state is historical evidence captured on 2026-11-30, not a fresh status claim.

**Member 2 project acceptance is PARTIAL.** Network configuration and the recorded Phase 03/04 tasks passed, but R1 has no deployed application endpoint; R3–R5 storage/IAM acceptance, full R6 deployment, R7's complete cross-service CLI demo, R8's application monitoring/cost evidence, and integrated T1–T8 acceptance remain open with M3–M6. The exact matrix and evidence pointers are in the [Phase 05 final audit](member-2/PHASE_05_FINAL_REPORT.md) and [evidence index](member-2/evidence-index.md).

## Delivered records

- [As-built EC2 status](member-2/ec2-as-built.md) and [network status](member-2/network-as-built.md)
- [As-built Mermaid diagram](member-2/network-diagram-as-built.mmd)
- [Phase 03–04 report](reports/member-2/PHASE_04_REPORT.md) and sanitized [Phase 03 result](../evidence/member-2/phase-03/direct-console/phase03-result-5364c448ba30.json) / [Phase 04 result](../evidence/member-2/phase-03/direct-console/phase04-result-e295a81c994f.json)
- [Operator runbook and recovery guidance](member-2/network-recovery-and-cleanup.md)
- [M3 handoff](handoffs/member-3.md), [M4 handoff](handoffs/member-4.md), [M5 handoff](handoffs/member-5.md), [M6 handoff](handoffs/member-6.md)

The EC2 root volume remains chargeable while the instance is stopped. Cost numbers in earlier records are illustrative estimates, not current pricing or a billing statement. Read the [Phase 05 report](member-2/PHASE_05_FINAL_REPORT.md) for commands, local check results, evidence timestamps, limitations, PR and push status.
