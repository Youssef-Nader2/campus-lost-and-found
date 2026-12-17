# Screenshot checklist

Save the files as `azure-bonus/evidence/screenshots/NN-name.png`. Before committing or submitting, **redact** the subscription ID, tenant name, e-mail, your public IP, SAS signatures and the full DNS name. Blur them, or crop them out.

| # | File name | When | What must be visible | Grading item |
|---|---|---|---|---|
| 01 | `01-preflight.png` | after `00-preflight.sh` | Region OK, VM size available, quota table | VM |
| 02 | `02-resource-group.png` | Portal → resource group → Overview | All resources of the bonus in one group | Docs |
| 03 | `03-vnet-subnets.png` | Portal → VNet → Subnets | `snet-public` and `snet-private`, both with an NSG | Network |
| 04 | `04-nsg-public-rules.png` | Portal → `nsg-…-public` → Inbound rules | 100 SSH from admin /32, 110 TCP 8080, 4000 Deny all | Network |
| 05 | `05-nsg-private-rules.png` | Portal → `nsg-…-private` → Inbound rules | 443 from the public subnet only, deny all | Network |
| 06 | `06-ip-flow-verify.png` | terminal, `10-verify.sh` | Allow for admin on 22/8080; Deny for other IP and for 5432/8001 | Network |
| 07 | `07-vm-overview.png` | Portal → VM → Overview | Size Standard_B2als_v2, Ubuntu 24.04, region, Trusted Launch, identity on | VM |
| 08 | `08-docker-ps.png` | terminal, `02`/`04` output or `stack.sh status` | `app` and `db` containers healthy, port 8080 | VM |
| 09 | `09-app-browser-home.png` | browser at `http://<dns>:8080/` | Board page loaded from Azure (address bar visible, DNS partly blurred) | VM |
| 10 | `10-app-browser-report.png` | browser | A synthetic report created on Azure, with a photo | VM |
| 11 | `11-data-disk-attached.png` | Portal → VM → Disks | OS disk + data disk at LUN 0 | Storage |
| 12 | `12-datadisk-mounted.png` | terminal, `03-data-disk.sh` | `lsblk`/`df -h /datadisk`, fstab line with `UUID=` | Storage |
| 13 | `13-snapshot.png` | Portal → Snapshots, or `09 … status` | Incremental snapshot of the data disk | Storage |
| 14 | `14-restore-before-after.png` | browser, before and after `09 … restore` | Report made after the snapshot is gone; earlier reports still there | Storage |
| 15 | `15-restore-terminal.png` | terminal | Detach → "start refused" (fail closed) → new disk from snapshot → marker file → healthy | Storage |
| 16 | `16-storage-security.png` | Portal → storage account → Configuration and Networking | Shared key access disabled, anonymous access disabled, TLS 1.2, selected networks | Storage/Security |
| 17 | `17-blob-containers.png` | Portal → Containers | `uploads` and `backups`, access level Private | Storage |
| 18 | `18-blob-upload-download.png` | terminal, `07-blob-sas.sh` | Upload, list, download, SHA-256 match | Storage |
| 19 | `19-sas-browser.png` | browser with the SAS URL | File content shown (blur `sig=`) | Storage |
| 20 | `20-sas-tests.png` | terminal | Read 200, anonymous denied, write 403, other blob 403, HTTP rejected; then revoke gives 403 | Storage |
| 21 | `21-private-endpoint.png` | Portal → Private endpoint, or `05` output | Private IP in `snet-private`, `getent hosts` from the VM shows 10.20.2.x | Network/Storage |
| 22 | `22-rbac-before.png` | terminal, `06-rbac.sh` | Owner denied blob data access before the data role | RBAC |
| 23 | `23-rbac-assignments.png` | Portal → storage account → Access control (IAM) → Role assignments, and the `backups` container's IAM | Account-scope assignment for you, container-scope assignment for the VM identity | RBAC |
| 24 | `24-vm-backup-tests.png` | terminal, `08-vm-backup.sh` | 3 × PUT 201, then all `[PASS]` denied tests | RBAC |
| 25 | `25-cli-commands.png` | terminal or `.state/commands.log` | Several `az` commands from different services | CLI |
| 26 | `26-auto-shutdown-cost.png` | Portal → VM → Auto-shutdown, and Cost Management | Schedule on; cost so far | Cost |
| 27 | `27-cleanup.png` | terminal, `99-cleanup.sh` | Resource group deleted | Cost |
