# Azure bonus: Campus Lost & Found on Microsoft Azure

This folder holds the optional CSE363 Azure bonus (5 marks). It redeploys the main project's own Docker application (FastAPI + PostgreSQL, synthetic data only) on Microsoft Azure. It covers the five graded parts:

| Grading item (1 mark each) | Where it is done | Evidence |
|---|---|---|
| VM & Docker deployment | `02-vm.sh`, `04-deploy-app.sh`, `compose.azure.yaml`, `vm/` | App in the browser through the VM's DNS name |
| Networking & security | `01-network.sh`, `10-verify.sh` | VNet with public/private subnets, two NSGs, IP-flow-verify results |
| Storage, persistence & recovery | `03-data-disk.sh`, `05`–`09` | Data disk mounted, snapshot then restore, Blob upload/download, SAS |
| RBAC & Azure CLI | `06-rbac.sh`, `08-vm-backup.sh`, [docs/cli-commands.md](docs/cli-commands.md) | Scoped role assignments, allowed and denied tests, explained commands |
| Comparative analysis & documentation | [docs/REPORT.md](docs/REPORT.md), [docs/architecture.svg](docs/architecture.svg) | Report, diagram, screenshots, demo video |

> **Status:** scripts `00` to `10` and `vm-power.sh` ran successfully on Azure (UAE North, Azure for Students) on 17 December 2026. Results are in [docs/REPORT.md](docs/REPORT.md) and the redacted screenshots in [evidence/screenshots](evidence/screenshots). Still open: the names and the final cost in the report (`⟦FILL⟧`), the demo video, and `99-cleanup.sh` after it.

![Architecture](docs/architecture.png)

## What gets created

All resources go into one resource group, `rg-<prefix>-azure-bonus`, in one region:

- **Network:** VNet `10.20.0.0/16` with `snet-public` (VM) and `snet-private` (Blob private endpoint, no default outbound access). Each subnet has its own NSG: SSH only from your IP, the app port 8080, and an explicit deny-all.
- **Compute:** Ubuntu 24.04 LTS `Standard_B2als_v2` VM with key-only SSH, Trusted Launch, a system-assigned managed identity and daily auto-shutdown. A Standard static public IP with a DNS name.
- **Storage:** an 8 GiB Standard SSD managed data disk at `/datadisk` (PostgreSQL files and photos), plus incremental snapshots and a restored disk. A storage account with shared keys and anonymous access disabled, firewall on, and `uploads` and `backups` containers.
- **Identity:** `Storage Blob Data Contributor` for you on the account, and for the VM identity on the `backups` container only.

## Cost and safety rules

- Use an **Azure for Students** subscription (free credit) or the teaching team's approved alternative. The course rules require instructor authorization for chargeable resources. Confirm that the bonus covers it before running.
- Cost while running is **about US$0.07 per hour** (VM, IP, disks, private endpoint). Deallocated, it is still **about US$0.50 per day**, mostly for the endpoint and the IP, so run the cleanup soon after the demo. These are list prices for UAE North, read on 17 December 2026; check the [Azure pricing calculator](https://azure.microsoft.com/pricing/calculator/) for your region.
- Run `./azure-bonus/scripts/vm-power.sh stop` between sessions. Auto-shutdown runs daily at 20:00 UTC as a safety net.
- **When the video and screenshots are done, run `99-cleanup.sh`.** It deletes the whole resource group.
- Never commit `config.env`, `.state/`, SAS URLs, subscription IDs, IP addresses or keys. Redact screenshots before adding them.

## Prerequisites

Pick one:

- **Windows (Git Bash):** install the Azure CLI (`winget install -e --id Microsoft.AzureCLI`), reopen Git Bash, then run `az login`. Git Bash already has `ssh`, `curl`, `tar` and `openssl`.
- **Azure Cloud Shell (Bash):** `az` is preinstalled and signed in. Upload or clone the repository first.

## Run it, step by step

Run each script from the repository root and take the screenshots listed in [docs/screenshots-checklist.md](docs/screenshots-checklist.md) as you go.

```bash
cp azure-bonus/config.example.env azure-bonus/config.env   # then edit LOCATION if needed
az login

./azure-bonus/scripts/00-preflight.sh        # checks only: region, VM size, quota, your IP, SSH key
./azure-bonus/scripts/01-network.sh          # RG, VNet, 2 subnets, 2 NSGs
./azure-bonus/scripts/02-vm.sh               # public IP + DNS, VM, auto-shutdown, host key pinning (~5 min)
./azure-bonus/scripts/03-data-disk.sh        # managed disk -> LUN 0 -> /datadisk
./azure-bonus/scripts/04-deploy-app.sh       # copy source, docker build, compose up (~5 min first time)
#   open the printed http://<name>.<region>.cloudapp.azure.com:8080/ and create 1-2 synthetic reports
./azure-bonus/scripts/05-storage-account.sh  # storage account, containers, private endpoint
./azure-bonus/scripts/06-rbac.sh             # least-privilege role assignments
./azure-bonus/scripts/07-blob-sas.sh         # upload/download, user-delegation SAS tests
#   open the SAS URL from azure-bonus/.state/sas-url.txt in the browser (screenshot), then:
./azure-bonus/scripts/07-blob-sas.sh revoke
./azure-bonus/scripts/08-vm-backup.sh        # VM -> Blob backup with managed identity + denied tests
./azure-bonus/scripts/09-snapshot-restore.sh snapshot
#   create ONE MORE report in the browser (it should disappear after the restore)
./azure-bonus/scripts/09-snapshot-restore.sh restore
./azure-bonus/scripts/10-verify.sh           # evidence: inventory, NSG decisions, ports, roles
./azure-bonus/scripts/vm-power.sh stop       # between sessions
./azure-bonus/scripts/99-cleanup.sh          # at the very end
```

Every script stops at the first error. It is safe to re-run a script after fixing the cause, because existing resources are detected and reused.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `RequestDisallowedByPolicy` or "location not allowed" | Student subscriptions allow only some regions. Preflight prints them; set `LOCATION` in `config.env`. |
| `SkuNotAvailable` | Try another B-series v2 size or another allowed region, then re-run `00-preflight.sh`. `Standard_B2s` was blocked in all five regions of our student subscription. |
| SSH times out | Your public IP changed. Re-run `00-preflight.sh` (clear `ADMIN_IP` in `.state/state.env`) then `01-network.sh`. |
| `403 Invalid host` on the report form | Open the app with the DNS name printed by `04-deploy-app.sh`, not the bare IP. |
| `AuthorizationPermissionMismatch` right after `06-rbac.sh` | Role assignments take up to ~10 minutes to apply. Wait and re-run. |
| Storage calls fail from Cloud Shell | Cloud Shell has a different IP than `ADMIN_IP`; add it with `az storage account network-rule add`. |

## Files

```
azure-bonus/
  config.example.env       settings template (copy to config.env)
  compose.azure.yaml       Compose override: data on /datadisk, port 8080, restart policy
  scripts/                 numbered az CLI scripts run from your computer
  vm/                      cloud-init and scripts that run on the VM
  docs/REPORT.md           technical report draft (fill in after the run)
  docs/architecture.*      diagram (SVG/PNG + Mermaid source)
  docs/cli-commands.md     every az command and its purpose
  docs/demo-script.md      5-8 minute video plan
  docs/screenshots-checklist.md
  evidence/screenshots/    put your redacted screenshots here
```
