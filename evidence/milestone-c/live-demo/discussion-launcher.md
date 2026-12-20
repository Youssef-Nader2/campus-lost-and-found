# Discussion launcher acceptance

Live validation on December 20, 2026 UTC from the current operator workstation.

| Scenario | Observed result |
| --- | --- |
| Running guarded instance with existing strict tunnel | Adopted the verified loopback tunnel and recorded its PID and start time. Website HTTP 200 ready and admin HTTP 401 Basic challenge passed. |
| Repeat on running session | Same guard start time, tunnel PID and process start time, and exact set of ingress rule IDs. |
| Guarded warm cleanup | Recorded tunnel closed, EC2 stopped and exact saved SSH-only ingress independently verified. |
| Cold launch | Opened one guarded session with EC2 Instance Connect access, verified the EBS guard and app/DB health, created and recorded one strict SSH tunnel, and observed website HTTP 200 and admin HTTP 401 Basic challenge. |
| Repeat after cold launch | Same guard, tunnel process identity and ingress IDs. |
| Final cleanup | At 00:20:53 UTC independently observed stopped EC2 and the saved SSH-only ingress. Port 18001 and the run record were absent. Exact encrypted EBS attachment, completed snapshot, and private versioned S3 with default SSE-S3 and public access blocked were rechecked. |

The current network was used for the live scenarios. University Wi-Fi and the hotspot still require physical tests. Optional browser opening was not exercised. PowerShell 7 and 5.1 parsing, five focused tunnel rejection cases, 18 regression tests, and local documentation links passed.
