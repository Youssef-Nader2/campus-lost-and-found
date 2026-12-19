# M6 — Testing and documentation

## Responsibilities

Own expected-versus-observed results, evidence provenance, reproducibility, report integrity and the final individual-record checklist. Present the difference between historical recovery, Phase 03 live evidence and final local regression checks.

## Live demonstration

[Rubric matrix](../FINAL_RUBRIC_MATRIX.md) · [Phase 03 report](../PHASE_03_LIVE_REHEARSAL_REPORT.md) · [Closeout evidence](../../../evidence/milestone-c/phase-03/closeout.txt). Independently reload the synthetic fixture after recovery, compare API state, image hash and readiness, and show the separate read-only stopped-state verification.

## Questions and model answers

**Why do screenshots alone not prove integration?** A screenshot shows presentation at one point. Correlate the browser POST/GET statuses, exact DB row state, signed photo retrieval, before/after data hashes and the running OCI revision.

**Which checks were still historical at final closeout?** The sample snapshot restore and isolated logical restore were carried forward with their dates and scopes. Phase 03 re-read the retained snapshot and completed current storage, recovery and closeout checks.

**Cross-area — Why is successful STS from a workstation insufficient for LabRole?** It identifies the operator's profile. The rubric requires app-container provenance, so read the SDK provider and STS assumed role from inside the deployed runtime and use that same session for both AWS calls.

## What-if troubleshooting

Health is green but the photo is missing. Reproduce with the known synthetic record, verify its stored photo reference, distinguish API status from signed photo fetch status, and compare the hash only after a successful HTTPS GET.

## Design justification

Defend layered tests over screenshot-only validation: route status, guest configuration, app state, stored identity, post-recreation comparison and independent closeout provide different evidence for the same claim.

## Contribution confirmation

`05f7920` local audit, `f06500b` integrated evidence/report, `a4f7eae` delivery verification, merged through `54b9af4`. Confirm the tests and documentation the student personally reproduced or reviewed.

Record one independent explanation, one successful live step and one cross-area answer with reviewer and date. [Master runbook](../MASTER_DEMO_RUNBOOK.md) · [Contribution record](../../../CONTRIBUTIONS.md)
