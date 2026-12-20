# Azure CLI commands used, and why

Every command below is run by the scripts in `azure-bonus/scripts/`. Each run is also appended to `azure-bonus/.state/commands.log` (git-ignored). The table covers seven Azure services: Resource Manager, Virtual Network, Compute (VM and disks), Storage, Private Link/DNS, Authorization (RBAC) and Network Watcher. The bonus asks for at least three commands across two services.

| # | Command (shortened) | Service | Purpose | Script |
|---|---|---|---|---|
| 1 | `az login`, `az account show` | Entra ID / ARM | Sign in and confirm which subscription will be billed. | 00 |
| 2 | `az vm list-skus -l <region> --size Standard_B2als_v2` | Compute | Check that the VM size is offered and not restricted for this subscription before creating anything. | 00 |
| 3 | `az vm list-usage -l <region>` | Compute | Show the vCPU quota already used and the limit. | 00 |
| 4 | `az provider register --namespace Microsoft.Network` | ARM | Enable the resource providers the subscription needs. | 00 |
| 5 | `az group create -n rg-campuslf-azure-bonus` | ARM | One resource group (with tags) for every resource, so cost tracking and cleanup take one command. | 01 |
| 6 | `az network nsg create` / `az network nsg rule create` | Virtual Network | Create the subnet firewalls. Rules: SSH 22 from the admin /32 only, app 8080, explicit deny of everything else. | 01 |
| 7 | `az network vnet create` / `az network vnet subnet create` | Virtual Network | Create the 10.20.0.0/16 VNet, the public subnet (VM) and the private subnet (private endpoint, no default outbound access), each with its NSG. | 01 |
| 8 | `az network public-ip create --sku Standard --allocation-method Static --dns-name` | Virtual Network | Stable public address and DNS name for the browser and for `PUBLIC_ORIGIN`. | 02 |
| 9 | `az vm create --image Ubuntu 24.04 --size Standard_B2als_v2 --ssh-key-values --assign-identity [system] --custom-data cloud-init.yaml --security-type TrustedLaunch` | Compute | Create the Linux VM with key-only SSH, a managed identity, Secure Boot/vTPM, and Docker installed by cloud-init on first boot. | 02 |
| 10 | `az vm auto-shutdown --time 2000` | Compute / DevTest Labs | Deallocate the VM every evening so a forgotten VM stops costing compute. | 02 |
| 11 | `az vm run-command invoke --scripts "cat /etc/ssh/ssh_host_ed25519_key.pub"` | Compute | Read the VM's SSH host key through the authenticated Azure control plane, so the first SSH connection is verified and not trusted blindly. | 02 |
| 12 | `az disk create --size-gb 8 --sku StandardSSD_LRS` | Compute (Managed Disks) | Create the persistent data disk, separate from the OS disk. | 03 |
| 13 | `az vm disk attach --lun 0` | Compute | Attach the data disk to the VM. Inside the VM it is formatted (only if blank) and mounted at `/datadisk`. | 03 |
| 14 | `az storage account create --allow-shared-key-access false --allow-blob-public-access false --min-tls-version TLS1_2 --default-action Deny` | Storage | Create a locked-down storage account: Entra ID auth only, no anonymous access, firewall on. | 05 |
| 15 | `az storage account network-rule add --ip-address <admin>` | Storage | Let only the operator's IP reach the account over the internet. | 05 |
| 16 | `az storage account blob-service-properties update --enable-versioning --enable-delete-retention` | Storage | Keep earlier versions and deleted blobs for 7 days. | 05 |
| 17 | `az storage container-rm create --public-access off` | Storage (ARM) | Create the private `uploads` and `backups` containers. | 05 |
| 18 | `az network private-endpoint create --group-id blob` + `az network private-dns zone/link/dns-zone-group create` | Private Link / DNS | Give Blob Storage a private IP in the private subnet, and make the account name resolve to it inside the VNet. | 05 |
| 19 | `az role definition list --name "Storage Blob Data Contributor"` | Authorization | Show exactly which data actions the role grants. | 06 |
| 20 | `az role assignment create --role "Storage Blob Data Contributor" --scope <account or container>` | Authorization (RBAC) | Least-privilege grants: the operator on the account; the VM identity on the `backups` container only. | 06 |
| 21 | `az role assignment list --assignee <id> --all` | Authorization | Show the assignments and their narrow scopes as evidence. | 06, 10 |
| 22 | `az storage blob upload / list / download --auth-mode login` | Storage | Upload, list and retrieve files using Entra ID instead of account keys. | 07 |
| 23 | `az storage blob generate-sas --as-user --permissions r --expiry +60m --https-only --full-uri` | Storage | Issue a user-delegation SAS: read-only, one blob, HTTPS-only, valid 60 minutes, signed with Entra credentials. | 07 |
| 24 | `az storage account revoke-delegation-keys` | Storage | Revoke every user-delegation SAS at once. This is the "kill switch". | 07 |
| 25 | `az snapshot create --source <disk> --incremental true` | Compute (Snapshots) | Point-in-time copy of the data disk, billed only on changed data. | 09 |
| 26 | `az vm disk detach` | Compute | Simulate losing the data disk. | 09 |
| 27 | `az disk create --source <snapshot>` | Compute | Rebuild a disk from the snapshot (the recovery step). | 09 |
| 28 | `az network watcher test-ip-flow --vm --direction Inbound --local <ip:port> --remote <ip:port>` | Network Watcher | Ask Azure which NSG rule allows or denies a given flow. This is evidence that 22/8080 are open only to the admin and 5432/8001 are denied. | 10 |
| 29 | `az resource list -g <rg>` | ARM | Inventory of everything that was created. | 10, 99 |
| 30 | `az vm deallocate` / `az vm start` | Compute | Stop paying for compute between work sessions (`az vm stop` alone keeps billing). | vm-power |
| 31 | `az group delete -n <rg>` | ARM | Delete every resource of the bonus in one step. | 99 |

## Minimum set for the "three CLI operations" requirement

For the report and demo, these three are enough, across three services:

1. `az vm create ...` (Compute): creates the VM.
2. `az storage blob generate-sas --as-user ...` (Storage): temporary secure access.
3. `az role assignment create --scope <container> ...` (Authorization): least-privilege access.
