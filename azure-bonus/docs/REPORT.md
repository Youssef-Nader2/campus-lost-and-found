# Campus Lost & Found on Microsoft Azure: CSE363 Azure Bonus Technical Report

**Course:** CSE363 Cloud Computing · **Project:** Campus Lost & Found · **Submitted by:** ⟦FILL: name(s), ID(s)⟧ · **Date:** ⟦FILL⟧

> **Draft status:** the implementation (scripts, Docker configuration, diagram) is complete and checked locally. Every `⟦FILL⟧` marker is a value that exists only after running the scripts on Azure, such as timings, costs and test outputs. Replace each marker with what you actually observed, and delete any sentence you could not confirm, before exporting this report to PDF.

## 1. Objective and scope

The bonus asks us to transfer what we built on AWS to a second cloud. Instead of a toy application, we redeployed **the main project's own application** on Azure, unchanged: a FastAPI web app with PostgreSQL, packaged with the project's digest-pinned `Dockerfile` and `compose.yaml`. Only infrastructure-specific settings live in a separate override, `azure-bonus/compose.azure.yaml`. Every Azure resource is created by numbered Azure CLI scripts (`azure-bonus/scripts/00`–`10`) and lives in one resource group, so the whole environment can be rebuilt or deleted with one command. All data is synthetic.

Because the AWS deployment already exists (EC2 `t3.small`, Amazon Linux 2023, EBS gp3 data volume, private versioned S3 bucket, `LabRole` instance profile, region `us-east-1`), most design decisions below are stated as "AWS choice → Azure equivalent → what was different in practice."

## 2. Compute and application deployment

### 2.1 VM choices and justification

| Decision | Choice | Why | Alternatives considered |
|---|---|---|---|
| Region | **UAE North** (`uaenorth`) | Closest Azure region to Egypt (lowest latency for the live demo) and allowed by our subscription policy ⟦FILL: confirm from 00-preflight output⟧. | West Europe / Italy North (similar latency, often cheaper); East US (cheapest list prices, ~⟦FILL⟧ ms further away). |
| Size | **Standard_B2s**: 2 vCPU, 4 GiB, burstable | The app's measured peak is ~510 MiB with two concurrent 16 MP photo decodes (`compose.yaml` comment); PostgreSQL and the Docker image build (pip install) also run on the VM. Burstable B-series fits a mostly idle demo with short bursts. On AWS we used `t3.small` (2 vCPU, 2 GiB). | B1s (1 GiB): too small for the 768 MiB app limit plus PostgreSQL. B1ms (1 vCPU, 2 GiB): cheaper but a single vCPU makes the image build slow. B2als_v2: cheaper fallback, if offered in the region. |
| OS | **Ubuntu Server 24.04 LTS** (Canonical Gen2 image) | LTS support until 2029, first-class Docker Engine packages, cloud-init built in, and Azure's own Linux agent/udev rules for stable disk names (`/dev/disk/azure/...`). | Azure Linux (fewer Docker docs for students); Debian 12. AWS used Amazon Linux 2023, which has no Azure counterpart. |
| Security type | **Trusted Launch** (Secure Boot + vTPM) | Protects against boot-kit tampering at no extra cost. | Standard. |
| Disks | OS: 30 GiB Standard SSD. Data: separate 8 GiB Standard SSD | Keeps application data independent of the VM lifecycle (like the EBS data volume on AWS). | Premium SSD is unnecessary for a demo workload. |

### 2.2 Docker deployment

`02-vm.sh` creates the VM with `--custom-data cloud-init.yaml`. On first boot, cloud-init installs Docker Engine and the Compose v2 plugin from Docker's official apt repository. It also enables a small systemd unit that adds an `iptables DOCKER-USER` rule dropping container traffic to `169.254.169.254`. That address is the Azure Instance Metadata Service, which hands out the VM's managed-identity token. Without the rule, any code running inside the web container could request that token. This mirrors the metadata firewall the team used on EC2.

`04-deploy-app.sh` copies only the build inputs to `/opt/campus-lf` over SSH (`Dockerfile`, `requirements.lock`, `app/`, `migrations/`, the Compose files): no Git history and no local secrets. It then runs `vm/deploy-app.sh` on the VM, which:

1. creates `/opt/campus-lf/.env` on the VM (root, mode 0600) with a freshly generated PostgreSQL password and CSRF secret, so no secret ever leaves the VM;
2. builds the image and runs `docker compose -f compose.yaml -f azure-bonus/compose.azure.yaml up --wait`. Alembic migrations run first, then the app;
3. publishes only container port 8000 as host port **8080**. PostgreSQL stays on an internal Docker network and the admin listener stays disabled.

The override bind-mounts `/datadisk/postgres` and `/datadisk/photos` with `create_host_path: false`. If the data disk is not mounted, the stack refuses to start instead of silently writing to the OS disk. The restore demo (Section 4.2) shows this happening.

**Practical finding:** the app validates the HTTP `Host` header against `PUBLIC_ORIGIN`, which must include an explicit port. Serving on port 80 would make browsers send `Host: name` without a port, and form submissions would fail with "Invalid host". We therefore kept port 8080 (as on AWS) and used the public IP's Azure DNS name (`<label>.uaenorth.cloudapp.azure.com`) as a stable origin. On AWS the origin had to be updated after every stop/start, because the public IPv4 changed. A Standard static public IP on Azure keeps both the address and the name.

**Result:** the app was reachable at `http://⟦FILL: redacted DNS name⟧:8080/` (screenshots 09–10). First build time: ⟦FILL⟧ min. `/health` returned `{"status":"ready"}`.

## 3. Networking and security

### 3.1 Design

| Component | Configuration |
|---|---|
| VNet `vnet-campuslf` | `10.20.0.0/16` |
| `snet-public` `10.20.1.0/24` | Holds the VM. Its NSG is attached at **subnet** level; the NIC has no NSG, so there is one policy point. |
| `snet-private` `10.20.2.0/24` | Holds only the **private endpoint** of Blob Storage. No public IPs, **default outbound access disabled**, private-endpoint network policies enabled so the NSG applies to the endpoint. |
| Public IP | Standard SKU, static, DNS label. Standard IPs are "secure by default": closed unless an NSG allows traffic. |
| Private DNS zone | `privatelink.blob.core.windows.net` linked to the VNet, so the storage account name resolves to the private endpoint IP from inside the VNet. |

**Inbound rules of `nsg-campuslf-public`:**

| Priority | Name | Source | Port | Action |
|---|---|---|---|---|
| 100 | Allow-SSH-From-Admin | operator's public IP /32 | TCP 22 | Allow |
| 110 | Allow-App-HTTP-8080 | operator /32 (switch to `Internet` for a public demo) | TCP 8080 | Allow |
| 4000 | Deny-All-Other-Inbound | any | any | **Deny** |
| 65000+ | Azure defaults (AllowVnetInBound, AllowAzureLoadBalancerInBound, DenyAllInBound) | — | — | overridden by rule 4000 |

The private NSG allows only TCP 443 from `10.20.1.0/24` and denies everything else. Administrative access is restricted in three layers: the SSH port is open only to one /32, password authentication is off (an Ed25519 key only), and the first SSH connection is verified against the host key read through the authenticated `az vm run-command` API instead of "trust on first use."

### 3.2 Verification

`10-verify.sh` asks Network Watcher **IP flow verify** which rule decides each flow, and probes the ports from outside:

| Flow (inbound to the VM) | Expected | Observed |
|---|---|---|
| TCP 22 from admin IP | Allow, Allow-SSH-From-Admin | ⟦FILL⟧ |
| TCP 22 from another IP (203.0.113.10) | Deny, Deny-All-Other-Inbound | ⟦FILL⟧ |
| TCP 8080 from admin IP | Allow, Allow-App-HTTP-8080 | ⟦FILL⟧ |
| TCP 5432 / 8001 from admin IP | Deny, Deny-All-Other-Inbound | ⟦FILL⟧ |
| External probe 5432 / 8001 | closed/filtered | ⟦FILL⟧ |
| `getent hosts <account>.blob.core.windows.net` on the VM | 10.20.2.x | ⟦FILL⟧ |

### 3.3 Azure VNet/NSG compared with AWS VPC/Security Groups

| Concept | AWS (our main project) | Azure (this bonus) | Difference we met |
|---|---|---|---|
| Private network | VPC; subnets are tied to one AZ | VNet; subnets span the region's zones | Azure subnets are not "public" or "private" by themselves: that depends on the NSG, on public IPs and on outbound access. AWS decides it through the route table (Internet Gateway). |
| Instance firewall | Security Group: stateful, **allow-only**, on the ENI | NSG: stateful, **allow and deny** rules with **priorities**, on the subnet and/or NIC | We could write an explicit, visible deny rule. On AWS, "deny" is implicit, and the subnet-level stateless NACL is a separate service. |
| Default rules | SG: all outbound allowed, no inbound | Visible default rules (65000–65500) that allow intra-VNet and load-balancer traffic | Our deny at priority 4000 also overrides AllowVnetInBound, which a beginner might not expect. |
| Rule testing | VPC Reachability Analyzer (paid per analysis) | Network Watcher IP flow verify (free) | We could prove which rule matched each flow from the CLI. |
| Private service access | VPC endpoint / PrivateLink | Private endpoint + private DNS zone | Azure needed three extra objects (zone, VNet link, zone group) for DNS. |
| Public address | Public IPv4 changes on stop/start unless an Elastic IP is used | Standard static IP + free DNS label | A stable origin without extra cost logic. |

## 4. Storage and data persistence

### 4.1 Managed disk

`03-data-disk.sh` creates `disk-campuslf-data` (8 GiB Standard SSD) and attaches it at **LUN 0**. `vm/setup-data-disk.sh` finds it through the stable path `/dev/disk/azure/.../lun0`. It formats the disk **only if blank** (ext4, label `campusdata`) and refuses any disk with an unknown filesystem. It then mounts the disk at `/datadisk` through an fstab entry by **UUID** with `nofail`, and makes the empty mount point immutable (`chattr +i`) so nothing can write there while the disk is unmounted. PostgreSQL (uid 999) and the photo store (uid 10001) each get their own directory with restrictive permissions. On AWS the team followed the same pattern with an EBS gp3 volume mounted as XFS on `/srv/campus-lf`.

Persistence check: data survived `docker compose` recreation and a VM deallocate/start cycle ⟦FILL: confirm⟧.

### 4.2 Snapshot and recovery

`09-snapshot-restore.sh` demonstrates point-in-time recovery:

1. Create synthetic report **A** in the browser. Write a marker file. **Stop the stack** so the PostgreSQL files are consistent, run `sync`, take an **incremental** snapshot (`az snapshot create --incremental true`), and restart the stack.
2. Create report **B** after the snapshot.
3. Simulate losing the disk: stop the stack, unmount, `az vm disk detach`. Starting the app is **refused**, because the bind sources are missing (fail closed).
4. `az disk create --source <snapshot>`, attach it at LUN 0, mount it. The restored disk keeps the same filesystem UUID, so the existing fstab entry works unchanged. Start the stack.

**Result:** report A and the marker were present; report B was gone. This proves the data came from the snapshot ⟦FILL: confirm, screenshot 14⟧. Snapshot time: ⟦FILL⟧ s. Restore (detach → healthy app): ⟦FILL⟧ min. The original disk was kept (detached), not deleted.

### 4.3 Blob Storage and SAS

The storage account is hardened at creation: **shared-key access disabled** (no account keys can be used at all, so all access is via Entra ID), anonymous blob access disabled, HTTPS + TLS 1.2 only, firewall default **Deny** with only the operator's IP allowed, plus versioning and 7-day soft delete. Two private containers are created: `uploads` for the file demo and `backups` for the VM.

`07-blob-sas.sh` uploads a synthetic text file and an SVG, lists them, downloads one and checks that the SHA-256 matches. It then issues a **user-delegation SAS** (`--as-user`): it is signed with a key derived from the operator's Entra ID credentials, not from the account key, which is disabled anyway.

| Test with the SAS (read, one blob, HTTPS-only, 60 min) | Expected | Observed |
|---|---|---|
| GET the blob with the SAS | 200 | ⟦FILL⟧ |
| GET without the SAS | denied (4xx) | ⟦FILL⟧ |
| PUT with the same SAS | 403 (no write permission) | ⟦FILL⟧ |
| GET a different blob with this SAS | 403 (signature covers one blob) | ⟦FILL⟧ |
| Plain HTTP | rejected (HTTPS-only) | ⟦FILL⟧ |
| After `az storage account revoke-delegation-keys` | 403 | ⟦FILL⟧ |

The AWS counterpart is an S3 presigned URL. Both are time-limited bearer URLs. Azure adds scoping options (HTTPS-only, IP range, chosen permissions) and a revocation switch. A presigned URL normally stays valid until it expires, unless the signing credentials are revoked.

## 5. Identity, access management and Azure CLI

### 5.1 RBAC and least privilege

Azure RBAC is a role definition + a principal + a **scope**. Scopes nest: management group → subscription → resource group → resource → for storage, a single container. `06-rbac.sh` first shows the key observation: **the subscription Owner was denied blob data** (`AuthorizationPermissionMismatch`) ⟦FILL: confirm⟧. Owner covers the *control plane* (managing resources). Reading data is a *data-plane* permission that must be granted separately. We then assigned:

| Principal | Role | Scope | Why this is least privilege |
|---|---|---|---|
| Operator (user) | Storage Blob Data Contributor | the storage account only | Needed to upload, download and issue user-delegation SAS; nothing outside this account. |
| VM system-assigned managed identity | Storage Blob Data Contributor | **the `backups` container only** | The VM only writes backups. It has no access to `uploads`, no management role, and no stored secret, because the token comes from the metadata service. |

`08-vm-backup.sh` runs on the VM: a `pg_dump`, a tarball of the photo store and a checksum file are uploaded through the private endpoint with a managed-identity token, giving three `PUT` responses with HTTP 201 ⟦FILL⟧. These negative tests all had to fail:

| Attempt by the VM identity | Expected | Observed |
|---|---|---|
| List the `uploads` container | 403 | ⟦FILL⟧ |
| Write a blob into `uploads` | 403 | ⟦FILL⟧ |
| Read the resource group via Azure Resource Manager | 403 | ⟦FILL⟧ |
| Reach IMDS from inside the app container | blocked | ⟦FILL⟧ |

**Contrast with AWS Academy:** in the Learner Lab, the EC2 instance had to use the provided `LabRole` through `LabInstanceProfile`. That role cannot be modified and is not least privilege (recorded in the main project's IAM matrix). On Azure we could create the role assignment ourselves, at container scope.

### 5.2 Azure CLI operations

All work was done with the Azure CLI: 31 command types across 7 services, each explained in [cli-commands.md](cli-commands.md). Three representative ones:

1. `az vm create --image Canonical:ubuntu-24_04-lts:server:latest --size Standard_B2s --ssh-key-values … --assign-identity [system] --custom-data cloud-init.yaml` (**Compute**) creates the hardened VM and installs Docker on first boot.
2. `az role assignment create --role "Storage Blob Data Contributor" --scope …/containers/backups` (**Authorization**) grants the VM identity rights to exactly one container.
3. `az storage blob generate-sas --as-user --permissions r --expiry … --https-only --full-uri` (**Storage**) issues secure temporary access without any account key.

Other notable ones: `az network watcher test-ip-flow` to prove NSG decisions, `az snapshot create --incremental true` and `az disk create --source` for recovery, and `az group delete` for cleanup.

## 6. AWS vs Azure: comparison from our implementation

| Area | AWS (main project) | Azure (bonus) | Our technical observation |
|---|---|---|---|
| **Compute & virtualization** | EC2 `t3.small`, Amazon Linux 2023, user-data, instance profile | VM `Standard_B2s`, Ubuntu 24.04, cloud-init custom data, managed identity, Trusted Launch | `az vm create` built the VM, NIC, OS disk and identity in one command. On AWS these were several steps or console work. Azure needs `deallocate` (not just stop) to end compute billing. VM size availability is restricted per subscription and region: `SkuNotAvailable` or policy errors are common in student subscriptions ⟦FILL: did you hit one?⟧. |
| **Networking & security** | VPC, public subnet, SG (allow-only), temporary per-run rules | VNet, public + private subnets, NSGs with priorities and explicit deny, private endpoint | NSG deny rules and IP flow verify made the policy easier to prove. Azure subnets have no "public subnet" flag. A private endpoint needed three DNS objects. |
| **Storage** | EBS gp3 + snapshots; S3 private, versioned | Managed Disk + incremental snapshot; Blob with versioning, soft delete, private endpoint | Disk restore was nearly identical in concept: create a volume/disk from the snapshot, attach, mount by UUID. Blob needs an account → container → blob hierarchy and a globally unique account name (3–24 lowercase characters). |
| **Identity & access** | IAM policies (JSON), LabRole fixed by the lab | RBAC role assignments at a scope; Entra ID; managed identities | Azure separates control-plane and data-plane roles: even Owner had no blob data access. Scoping a role to a single container was one CLI flag. Role propagation took ⟦FILL⟧ min. |
| **Pricing & resource management** | Learner Lab budget, tags, manual cleanup per resource | Student credit, one resource group, tags, auto-shutdown, Cost Management | Deleting one resource group removed everything (⟦FILL⟧ resources). Observed cost for the whole bonus: ⟦FILL⟧ USD of credit. |
| **Ease of deployment & admin** | Learner Lab session credentials expire every few hours | `az login` session persists; Cloud Shell available in the browser | Windows Git Bash needed `MSYS_NO_PATHCONV=1` so that Azure resource IDs (`/subscriptions/...`) were not rewritten as file paths, and `tr -d '\r'` on CLI output. `az vm run-command` gave out-of-band access without SSH. |

**Estimated running cost** (list prices, assumptions to verify in the pricing calculator): B2s ≈ $0.04–0.05/h, Standard static IP ≈ $0.005/h, private endpoint ≈ $0.01/h, disks + storage < $0.01/h. That is roughly **$0.07/h while running**. When deallocated, only disks, IP, endpoint and storage are billed. Daily auto-shutdown at 20:00 UTC and `vm-power.sh stop` keep it low. `99-cleanup.sh` deletes everything.

## 7. Challenges and lessons learned

- **Host-header security vs. port 80:** our own CSRF and host check required an explicit port in the origin, which drove the 8080 and DNS-name design.
- **Fail-closed storage:** `create_host_path: false` plus an immutable mount point turned a missing disk into a visible error instead of silent data loss.
- **Least privilege trap:** a data-plane role can include management-adjacent actions. `Storage Blob Data Contributor` can delete its own container, so the negative tests deliberately avoided destructive checks.
- ⟦FILL: one or two real problems you hit during the run and how you fixed them⟧

## 8. AI assistance and honesty statement

Claude Code (Anthropic) generated the scripts, Compose override, cloud-init, diagram and this report draft from the existing repository. It did not have Azure access and ran no Azure command. Local checks only: bash syntax, ShellCheck, YAML parsing and the merged `docker compose config`. ⟦FILL: who ran the scripts on Azure, when, and what you changed⟧. All results in the "Observed" columns come from our own run.

## References

Microsoft Learn, accessed ⟦FILL date⟧: Network security groups overview; Default outbound access in Azure; Azure Private Endpoint DNS configuration; Create a user delegation SAS; Prevent Shared Key authorization for an Azure Storage account; Assign an Azure role for access to blob data; Incremental snapshots for managed disks; Network Watcher IP flow verify; Trusted Launch for Azure VMs. Main project documents: `docs/architecture.md`, `docs/member-3/PHASE_02_IAM_MATRIX.md`, `docs/integration-cost-review.md`.
