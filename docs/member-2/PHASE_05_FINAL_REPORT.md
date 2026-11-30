# Member 2 Phase 05 — final audit and handoffs

**Audit outcome: PARTIAL.** Phase 05 documentation, evidence reconciliation and local verification are complete on the Member 2 branch. Member 2's bounded infrastructure work has successful Phase 03/04 evidence, but project-level acceptance is incomplete: there is no EC2 application endpoint, M3 storage/IAM work remains, M4 deployment remains, and M5/M6 integrated testing remains. This report does not declare the overall assignment complete.

## Scope and baseline

- Repository: `campus-lost-and-found`, linked worktree `member2-phase01-40a58a7e3f12`, branch `member-2/aws-compute-networking`, remote `origin`.
- Starting revision: `b9bf2f27d04d0a4f34f9d84e0c23183d0218dc75`; worktree was clean and the branch tracked its remote before this audit.
- The official CSE363 assignment brief and the project blueprint were available locally and reviewed. The brief defines R1–R8/T1–T8; the blueprint assigns IAM/storage to M3, deployment to M4, operations/cost to M5 and independent acceptance to M6. The blueprint is proposed design context, not implementation evidence.
- `origin/main` was fetched for comparison. At fetch time, the Member 2 branch was 20 commits ahead and 0 behind its merge base; no merge was performed. This is a graph comparison, not evidence of integration approval.
- Existing Phase 01/02 reports, all committed Phase 03 recovery/attempt reports and sanitized result JSON files were preserved. The successful results linked below exist. Three transient Markdown attempt reports mentioned in earlier chat were not present in this worktree; their available sanitized attempt/preflight JSON remains, and this audit does not recreate the missing reports.
- An optional Phase 05 read-only AWS check was invoked once, but its response was truncated before a usable result was retained. No further AWS query was made. Therefore no fresh current-state claim is made. Phase 05 performed no AWS write, start, stop, rule change or deployment.

## Actual Member 2 architecture and outcome

Phase 01 was read-only planning and preflight. Phase 02 created a custom `10.0.0.0/16` VPC, public `10.0.1.0/24` and private `10.0.2.0/24` subnets in `us-east-1a`, an attached IGW, separate explicitly associated route tables, an IGW default route only for the public subnet, and a local-only private route. No NAT gateway was created; the private subnet is empty. Subnet public IPv4 auto-assignment is disabled.

Phase 03 validated one existing `t3.small` Amazon Linux 2023 x86-64 instance in `us-east-1a`, in the public subnet, with an encrypted 8 GiB gp3 root disk. IMDSv2 was required, Docker was installed/enabled/active, and `docker ps` succeeded with no project containers. A host fingerprint from the signed-in EC2 console was validated before strict SSH. The instance-profile field was empty. No app, HTTP endpoint or database was deployed.

Phase 04 rechecked the VPC/subnet/IGW/routes, absence of project NAT/EIP, strict SSH/runtime validation, SG configuration denial of TCP 5432/8001, and temporary positive-control listeners. The actual external probes to ports 5432 and 8001 both **TIMEOUT**. The positive controls and SG configuration provide context; timeout alone does not prove filtering, and these probes do not demonstrate database or admin isolation. Cleanup removed the temporary listeners and EIC ingress, restored the original approved SSH rule, stopped the EC2 instance and retained the root volume.

The Phase 04 result records `instance_stopped=true`, `original_ssh_source_restored=true`, temporary listeners removed, and root volume preserved at `2026-11-30T11:43:35.063410Z`. This timestamp is the historical result capture, not a current AWS read. Stopped EC2 does not eliminate ongoing EBS storage cost. Earlier cost figures are historical illustrations and not billing records; no current price, credit, or spend total is asserted.

See [EC2 as-built](ec2-as-built.md), [network as-built](network-as-built.md), [diagram](network-diagram-as-built.mmd), and [sanitized evidence index](evidence-index.md).

## Requirements and tests

The [evidence index](evidence-index.md) maps each R1–R8 and T1–T8 to a status and owner. In brief: R1 infrastructure portion and R2 configuration are evidenced; app reachability is pending. R3–R5 remain with M3. R6 is pending actual M4 Compose deployment and quality evidence. R7 is partial supporting CLI evidence pending M5's cross-service operation/script demonstration. R8 is partial for M2's health and cleanup only. T1–T5 and application recovery remain pending; T6 has one successful strict SSH path, two timed-out probes and SG configuration evidence, but no unauthorized-source SSH or IAM matrix; T7 and T8 remain partial pending M5/M6.

The Phase 03–04 report recorded 74 passing Member 2 regression tests. Phase 05 reran the suite with the same command and again passed all 74 tests. Python compilation, bootstrap shell syntax, Windows PowerShell 5.1 parser validation and relative links in the changed documents also passed. The repository has no installed Mermaid renderer (`mmdc`/`dot` were unavailable), so the source is retained without a rendered artifact. Remaining final checks are listed below.

## Troubleshooting chronology and learning

Earlier Phase 03 attempts failed or timed out during health and manual identity handoff. The handoff diagnosis found malformed JSON, a missing `browser_session_closed` property and a fingerprint token that did not match the runner's accepted format; the runner rejected it before host-key scanning. The runner was not the cause. A PowerShell 5.1 helper was added and tested with synthetic valid/invalid inputs. The final successful run used the correct handoff, strict host-key pinning, bounded validation, and immediate cleanup. Earlier reports/results remain preserved and are not relabeled as successful.

Key operational lessons: use a trusted console source for the host key, require strict SSH host checking, validate paths and tags before action, keep temporary access bounded and restore the original rule, record probe outcomes literally, and do not infer service isolation from a timeout. A stopped instance can still retain billable storage.

## Handoffs and unresolved acceptance

- **M3:** use the existing instance and subnet identified by private manifest/tags; decide profile policy; attach a dedicated same-AZ data volume, verify mount and database persistence, perform consistent snapshot/restore, and implement private versioned S3 only with actual lab permissions and team coordination. Do not treat the root volume as the data volume.
- **M4:** deploy the approved application/Compose stack on the existing instance; coordinate M3 storage/S3 first; obtain approval for any public HTTP path; keep 5432 and 8001 unpublished; preserve host key, loopback, origin and CSRF protections and solve admin transport without weakening them.
- **M5:** independently estimate current costs, include retained EBS, validate monitoring/metrics/logs, create the required reusable cross-service CLI demonstration and perform a scoped recovery/cleanup drill. Do not claim a bill from historical estimate data.
- **M6:** independently test the deployed public workflow, app/DB cooperation, persistence, S3/version/access, snapshot restoration, permitted/blocked paths, CLI script and failure recovery. Record real outputs and explicitly retain unresolved items.

See [M2 runbook](network-recovery-and-cleanup.md), [M3](../handoffs/member-3.md), [M4](../handoffs/member-4.md), [M5](../handoffs/member-5.md) and [M6](../handoffs/member-6.md). Exact project identifiers and the private credential/journal paths stay outside these handoffs; use approved private manifests and verify ownership tags. No secrets should move through Git or chat.

## Disclosure and contribution

ChatGPT/Codex assisted Member 2 with planning, AWS tooling, implementation/debugging, regression checks, evidence reconciliation and documentation. The student performed the signed-in EC2 console fingerprint handoff and remains responsible for reviewing and understanding the work. Individual names and independent team review remain to be confirmed; no participation by M3–M6 is inferred. See [AI assistance](../../AI_ASSISTANCE.md) and [contribution log](../../CONTRIBUTIONS.md).

## Final checks and delivery

Results below describe the actual Phase 05 execution. The report does not contain its own final commit hash.

| Check | Command or method | Result |
| --- | --- | --- |
| Member 2 regression suite | `py -B -m unittest discover -s infra/member-2 -p 'test_*.py'` | PASS — 74 tests passed (0.863 seconds); includes synthetic fingerprint schema/format and rejection tests. |
| Python compilation | `py -B -m py_compile` against all top-level `infra/member-2/*.py` files | PASS |
| Bootstrap shell syntax | `bash -n infra/member-2/bootstrap-al2023.sh` | PASS |
| PowerShell syntax | Windows PowerShell 5.1 parser for `infra/member-2/write-phase03-fingerprint.ps1` | PASS |
| Evidence links | Relative-link check across changed Markdown | PASS after correcting the Phase 05 index paths and Phase 04 helper link. |
| Mermaid diagram | `mmdc` and `dot` availability checked | No renderer installed; no SVG/PNG generated. Mermaid source updated and retained. |
| Privacy and whitespace | Staged-file scan for credentials, fingerprints, source `/32`, AWS resource IDs, account-like values and absolute user paths; `git diff --cached --check` | PASS — no sensitive-pattern matches; no whitespace errors. |
| AWS mutation | Not performed in Phase 05 | Confirmed none |

### Git delivery and pull request

- Branch: `member-2/aws-compute-networking`; base: `main`. `origin/main` did not advance beyond the recorded merge base; the branch was 20 commits ahead before this audit's documentation commit and 0 commits behind. No merge was performed.
- Phase 05 documentation commit `71c248c1b98f24aa4b2382337675dc4293fb3a5d` was pushed normally. Immediately after push, `git ls-remote` matched the remote branch head to that local commit. This final report-status update was pushed in a later commit and the remote branch head matched local `HEAD` at delivery. This document intentionally omits its own final commit hash; it is provided in the terminal response.
- No PR existed for this branch (`gh pr list --state all` returned an empty list). Creation was blocked: the shell policy rejected `gh pr create`, and the connected GitHub PR tool returned GitHub API 404 `Not Found` for the private repository. No PR URL exists; no PR was created. The push remains on the Member 2 branch for review.

Ready-to-use PR title: `Member 2: AWS network and EC2 handoffs`

Ready-to-use PR description:

> Reconciles Member 2 Phase 01–04 evidence and records the successful Phase 03/04 results with timestamps and limitations. Adds the R1–R8/T1–T8 evidence matrix, updated as-built records and Mermaid diagram, a safe operator runbook, M3–M6 handoffs, and updates the README, AI assistance declaration and contribution log. Prior failure evidence remains preserved. The EC2 stopped state is historical; Phase 05 performed no AWS writes or restart.
>
> Verification: 74 Member 2 tests passed; Python compilation, Bash syntax, Windows PowerShell 5.1 parsing, staged Markdown links, staged-file privacy scan and whitespace checks passed. No Mermaid renderer was installed, so no rendered image is included.
>
> This PR does not claim overall project completion. EC2 application deployment, IAM, separate data EBS/snapshot, private S3, full cross-service CLI demonstration, monitoring/cost review and integrated T1–T8 acceptance remain with M3–M6.
