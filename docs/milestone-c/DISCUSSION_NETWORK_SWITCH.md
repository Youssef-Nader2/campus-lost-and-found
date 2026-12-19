# Discussion network switch

Use the same operator workstation and private guard record on home Wi-Fi, university Wi-Fi and your mobile hotspot. The current public IPv4 is resolved at runtime. Keep the prior SSH or admin tunnel closed when changing networks.

## Start or switch

If the project is stopped, open one guarded window with browser EC2 Instance Connect enabled. Add `-StartAdmin` only if you will demonstrate the loopback-tunneled admin panel.

```powershell
pwsh -NoProfile -File .\scripts\start-aws.ps1 -EnableInstanceConnect -StartAdmin '-Confirm:$false'
```

If the project is already running under the guard, join the next network, finish its captive-portal sign-in if required, then run:

```powershell
pwsh -NoProfile -File .\scripts\switch-aws-network.ps1 -EnableInstanceConnect
```

The switch scopes temporary direct SSH and web access to the workstation's current IPv4 /32, removes the stale temporary sources, and retains the original SSH rule and optional AWS prefix. The script verifies the resulting ingress set and attempts HTTP 8080 `/health`. It leaves the instance running. If AWS ingress passes but this network blocks 8080, try the hotspot and repeat the same switch command. If the local CLI profile has expired, refresh the existing Learner Lab profile privately before retrying.

1. Open the current private demo address on port 8080. Expect HTTP 200 and `ready` on `/health`.
2. In the AWS EC2 console, select the existing project instance in **US East (N. Virginia)**, choose **Connect → EC2 Instance Connect**, select public IPv4, and use the manifest's SSH user. Choose **SSM Session Manager** as the browser fallback. The EC2 Instance Connect browser reaches the regional proxy over HTTPS/WebSocket on 443. The AWS proxy reaches TCP/22 from AWS's managed IPv4 prefix list. A network may still filter the browser connection. [AWS EC2 Instance Connect prerequisites](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-connect-prerequisites.html)
3. At the guest prompt, run `sudo campus-lf-iam-demo`. Expect LabRole via `iam-role`, S3 HeadObject HTTP 200, IAM GetPolicy HTTP 403 `AccessDenied`, and overall PASS. For direct SSH and the admin tunnel, use the existing strict host-key procedure with the current EC2 address. Reopen the tunnel on local loopback port 18001. Session Manager provides a terminal when available; it does not test reachability of the website or the local SSH tunnel. [Trusted SSH and admin tunnel](../../README.md#member-5-aws-operations) · [Guest IAM demo](GUEST_IAM_DEMO.md)

## Close the window

Close your own browser shell and any SSH tunnel. On the guard workstation:

```powershell
pwsh -NoProfile -File .\scripts\stop-aws.ps1 '-Confirm:$false'
pwsh -NoProfile -File .\scripts\verify-aws-iam.ps1 -PreflightOnly
```

The guarded stop removes the exact logged temporary rule IDs, including the optional prefix-list rule. Confirm the stopped state and saved SSH-only baseline. If the guard originally reused an already running instance, use `-StopPreexistingInstance` for an authorized stop of that instance. The original baseline and storage resources are retained.

## Verification on December 19, 2026 UTC

| Item | Result |
| --- | --- |
| Browser EC2 Instance Connect | AWS-owned `com.amazonaws.us-east-1.ec2-instance-connect` IPv4 prefix verified on TCP/22. The temporary rule was originally absent. The existing AL2023 guest's EC2 Instance Connect package and SSH key helper were active. The signed-in EC2 console opened an `ec2-user` shell over public IPv4 after the rule was added. |
| Browser Session Manager | The managed node reported Online. The console opened a Session Manager shell. The diagnostic shell was terminated and a preexisting session was left in place. |
| Website, strict SSH and IAM | HTTP 8080 returned 200 ready. Trusted ED25519 SSH worked, and the existing IAM demonstration passed over that SSH path. |
| Admin and DB boundary | A strict SSH loopback admin tunnel returned HTTP 401 without credentials. Direct internet TCP probes to 5432 and 8001 timed out. Neither port had an ingress rule. The diagnostic tunnel was closed and the admin service returned to its prior inactive state. |
| Guarded rule lifecycle | The existing session successfully enabled the exact AWS prefix rule. Live cleanup removed only that rule; the original and operator rules retained their IDs. The rule was then re-enabled and recorded for continued manual rehearsal. |
| Change of operator address | The switch logic passed local tests for a different public IPv4, an unchanged-address retry, and return to the original SSH address. The live run verified the current network and its temporary rules. |
| University Wi-Fi and mobile hotspot | Require physical testing from this laptop. On each network, rerun the switch and test HTTP 8080, browser EC2 Instance Connect, browser Session Manager, and strict SSH/tunnel if using those paths. AWS rule verification does not establish that a specific local network permits these connections. |
