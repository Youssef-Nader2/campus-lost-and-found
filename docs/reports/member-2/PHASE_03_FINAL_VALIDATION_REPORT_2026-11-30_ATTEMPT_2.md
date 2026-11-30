# Member 2 Phase 03 Runner Repair and Execution — 2026-11-30 (Attempt 2)

**Outcome: BLOCKED before live AWS preflight.** The runner fixes and regression suite passed. No AWS mutation or live validation was performed in this attempt, and Phase 04 was not started.

## Scope and authorization

This attempt followed the latest instruction to repair the existing Member 2 runner, execute regression tests, and continue the already approved bounded work on the existing instance only. The existing instance, security group, and root volume were not changed by this attempt. No new AWS resources, IAM changes, application deployment, or Phase 05 work were performed.

## Runner changes

- Added stage-specific exact ingress validation for the saved baseline, temporary student source, two-rule EIC-active state, and cleanup. It validates protocol, ports, source type, prefix-list identity, description and rule IDs, independent of rule ordering.
- Added retry reconciliation against the private journal and fresh group-level rule list before any new write. It only recovers the journaled source and EIC states; unexpected rules fail closed.
- A targeted `InvalidSecurityGroupRuleId.NotFound` now counts as rule absence only after a fresh group-level list confirms the ID is absent.
- Cleanup verification now performs independent group and instance reads after attempted cleanup. Journal, evidence, or report-writing errors are caught after cleanup and cannot skip rule restoration or the stop attempt.
- Limited each phase to a 15-minute deadline. Phase 04 uses short-lived, non-sensitive TCP listeners with a 90-second guest timeout as a positive control when both ports are initially unused; it records the source and timeout for external probes and removes the listener before stopping.
- Phase 03 evidence names are unique per attempt, preserving the previous attempt's artifacts.

## Local validation

Commands run from the Member 2 worktree:

```text
python -m unittest -v test_direct_console_runner
python -m unittest discover -s infra/member-2 -p 'test*.py'
python -m py_compile infra/member-2/direct_console_runner.py infra/member-2/test_direct_console_runner.py
git diff --check
```

Results: focused direct-console tests **11 passed**; full Member 2 suite **65 passed**; Python compilation **passed**; whitespace check **passed**. The new mock coverage includes the exact two-rule state in either order, wrong/missing/extra ingress, group-level NotFound reconciliation, journaled retry cleanup, a mocked Phase 03 start-to-browser-handoff-to-strict-SSH-to-cleanup path, report exceptions, and mocked Phase 04 positive-control probes and cleanup. These are simulated tests and are not evidence of live AWS or guest success.

## Live execution status

The official AWS MCP namespace available in this session exposed these tools: `mcp__aws__aws___get_regional_availability`, `mcp__aws__aws___get_tasks`, `mcp__aws__aws___list_regions`, `mcp__aws__aws___read_documentation`, `mcp__aws__aws___retrieve_skill`, and `mcp__aws__aws___search_documentation`. No resource execution or `run_script` tool was available. Because the prompt requires AWS MCP for the AWS work, no AWS CLI fallback was used.

- Fresh `campus-lab` identity and credentials: **NOT CHECKED**.
- Current instance, security group, and root volume state: **NOT CHECKED in this attempt**.
- Phase 03 live preflight/start/guest validation: **BLOCKED before preflight**.
- Phase 04: **NOT STARTED**.
- AWS writes in this attempt: **NONE**.
- Cleanup in this attempt: **NOT REQUIRED**, because this attempt made no AWS writes or starts.

The previous attempt report recorded a stopped instance, restored baseline SSH ingress, absent temporary EIC ingress, and retained encrypted gp3 root volume at that time. That is historical evidence only; it does not establish the current state. See [Attempt 1 report](PHASE_03_FINAL_VALIDATION_REPORT_2026-11-30_ATTEMPT_1.md).

## Next action

Continue in a session where the official AWS MCP resource execution tool is exposed. First recheck credentials and reconcile the exact existing resources read-only; then proceed with the authorized bounded retry only if that fresh state and credentials pass. No additional approval or budget reading is needed for the already authorized scope.

OpenAI Codex assisted with the runner changes, regression tests and this report. No other team contributions are claimed.
