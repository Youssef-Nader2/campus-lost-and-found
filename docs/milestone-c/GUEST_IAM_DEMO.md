# One-command IAM demonstration

From the existing trusted EC2 terminal, run the command below. If reconnecting after an EC2 stop/start, look up the current address privately and connect using the saved host identity. [AWS connection procedure](../../README.md#member-5-aws-operations)

```bash
sudo campus-lf-iam-demo
```

Expected result for the current deployment and retained synthetic photo:

| Output line | Explanation |
| --- | --- |
| `Runtime identity: LabRole … provider=iam-role` | Boto3 obtained temporary credentials from EC2 instance metadata inside the app container. STS verified the assumed-role session for this instance. |
| `Allowed action: PASS … HeadObject … HTTP 200` | The signed request successfully read the existing synthetic PNG's metadata. S3 authorizes this operation via `s3:GetObject`. |
| `Denied action: PASS … iam:GetPolicy … HTTP 403 … AccessDenied` | The same runtime session made a signed, read-only request for an attached policy's metadata. AWS refused that request. The denial is the expected outcome. |
| `Overall IAM demo: PASS` | The actual allowed and denied checks both passed. A credential, connectivity, or target failure makes the command return a nonzero exit. |

The demo runs the existing verified Python probe in the running app container. It looks up the retained synthetic photo key from PostgreSQL. It uses the app's EC2-issued credentials at runtime and emits sanitized observations. The documented LabRole is broad; the demonstrated denial applies to the tested request. [Original IAM verification](PHASE_01_IAM_VERIFICATION.md)

## Operator setup and repeat checks

Run these on the Windows operator workstation from the review checkout with the existing `campus-lab` profile, private manifest and trusted SSH material. The installer requires the exact active guarded session and uses its existing scoped access.

```powershell
pwsh -NoProfile -File .\scripts\install-aws-iam-demo.ps1
pwsh -NoProfile -File .\scripts\install-aws-iam-demo.ps1 -VerifyOnly
```

The first command reads the private resource manifest and lists the existing customer-managed policy attachments on LabRole. It installs the command at `/usr/bin/campus-lf-iam-demo` with root ownership and mode `0755`, and the original probe and resource selectors in root-only `/etc/campus-lf-iam-demo` with file mode `0600`. Selectors contain resource identifiers. The installer authenticates with the workstation profile and transfers only the probe, command and selectors over strict SSH. The second command invokes the installed command without reinstalling. Refresh the install if the approved selectors change.

## Live persistence result

On December 19, 2026 UTC, the installed command passed at 22:26:24. EC2 reached `stopped` at 22:27:49 and restarted within the same guarded run. At 22:31:07, both EC2 status checks and HTTP application readiness passed. The guest boot identity changed, the three installed file checksums matched, and the same scoped ingress rules remained in place. At 22:31:15, the installed command ran without reinstalling and again returned LabRole via `iam-role`, S3 HTTP 200, IAM HTTP 403 `AccessDenied`, and overall PASS. The deployment was left running for manual verification.

## Guarded cleanup after manual verification

Close any manually opened SSH or admin tunnel, then use the existing guarded closeout from the operator workstation:

```powershell
pwsh -NoProfile -File .\scripts\stop-aws.ps1 '-Confirm:$false'
pwsh -NoProfile -File .\scripts\verify-aws-iam.ps1 -PreflightOnly
pwsh -NoProfile -File .\scripts\check-aws.ps1
```

Expect stopped EC2, the saved SSH-only ingress and retained encrypted EBS, snapshot and private versioned S3. The installed command stays on the instance for its next guarded start. [Final runbook](MASTER_DEMO_RUNBOOK.md)
