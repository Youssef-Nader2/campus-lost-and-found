# Member 2 Phase 02 network tooling

`network.py` uses AWS CLI v2 and Python 3. Its default mode is read-only: it checks the expected `voclabs` role, available AZ, project tag/name collisions and existing CIDR overlap. The profile and region are fixed to `campus-lab` and `us-east-1`; inherited AWS environment settings are removed, metadata fallback and configured endpoint overrides are disabled. It never prompts for or embeds credentials. Run from the repository root:

```powershell
python infra/member-2/network.py
python infra/member-2/validate.py
python -m unittest discover -s infra/member-2 -p test_validate.py -v
```

The separate apply mode is `python infra/member-2/network.py --apply --confirm-network-only`. Use it **only** after current course/instructor/team authorization, lab credit/session and account confirmation, and a reviewed clear plan. It creates only the network described in Phase 02, including `Name`, `Project`, `ManagedBy`, `Phase`, `Environment` and a unique non-secret `RunId` tags at creation. It requires successful VPC and internet-gateway dry-run checks but cannot prove later operations will be permitted. It enables DNS, disables subnet public-IP auto-assignment, and creates explicit public/private associations. It does not create instances, EIPs, NAT, security groups or ingress rules, nor does it delete anything.

By default, the project-only manifest and successful/failed write-command arguments are stored outside the worktree in sibling directory `member2-phase02-local/manifest.json`. To choose another local-only directory, supply `--state-dir <outside-worktree-directory>`. Repository privacy was verified for this phase, so a project-only sanitized copy is in [evidence](../../evidence/member-2/phase-02/project-manifest.json); it must not be copied to a public repository without review. The existing manifest blocks a second apply; any failure, timeout or interrupted response must be reconciled by inspecting the unique RunId, tags, AWS resources and journal before manually proceeding. Never blindly rerun or automatically roll back. The [recovery plan](../../docs/member-2/network-recovery-and-cleanup.md) requires separate deletion authorization.

The validator independently queries AWS using manifest project IDs and writes sanitized check results under `evidence/member-2/phase-02/`. It checks configured routes, associations, tags and forbidden project resources; it does not perform network connectivity or deployed app tests. The unit tests use synthetic fixtures only. The local manifest and validated state are not a backup or permission to make future changes. An absent manifest or incomplete apply stops validation and requires manual reconciliation.

Inputs are intentionally fixed for this phase: VPC `10.0.0.0/16`, public `10.0.1.0/24`, private `10.0.2.0/24`, and AZ `us-east-1a`. Reuse in a different account, region, AZ or CIDR requires a reviewed code change and new authorization, not an implicit fallback.

The duplicate checks are conservative, but they are not an account-wide distributed lock: avoid concurrent operators and recheck the current state immediately before any separately authorized future apply.
