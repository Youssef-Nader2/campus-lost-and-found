# Campus Lost & Found on Microsoft Azure

**CSE363 Cloud Computing, Azure bonus technical report** · Submitted by: Mahmoud Mohamed Fathy (23101475), Youssef Adel Boshra (23101513), Ahmed Yasser Ibrahim (23101551), Mohamed Mostafa Awad (23101594), Marawan Khaled (23101599), Youssef Nader Atia (23101519) · 17 December 2026, updated 19 December

## 1. Objective and result

Our main project runs on AWS. For this bonus we moved **the same application, with no code changes**, to Azure: a FastAPI web app and PostgreSQL in Docker Compose. Only the infrastructure is new. It is created by numbered Azure CLI scripts (`azure-bonus/scripts/00` to `10`), all in one resource group, with synthetic data only. We ran it twice, each time on an Azure for Students subscription. **Run 1** (17–18 December 2026, UAE North) produced the measurements and the screenshots: screenshot numbers refer to `azure-bonus/evidence/screenshots/`. **Run 2** (19 December 2026, France Central) used a second team member's subscription, ran the same scripts `00` to `10` unchanged, and is the deployment shown in the demo video. Section 2 explains why the region changed. The AWS facts come from our project records.

![Azure resources and how they connect](architecture.png)

## 2. Compute and application deployment

| Decision | Choice | Why |
|---|---|---|
| Region | **Run 1: UAE North. Run 2: France Central** | Student subscriptions carry an allowed-locations policy, and it differed between our two accounts. Run 1's allowed UAE North, Italy North, Spain Central, Germany West Central and Switzerland North; we chose UAE North, the closest to Egypt (54 ms to connect). Run 2's allowed only Switzerland North, Italy North, France Central, Spain Central and Poland Central. Italy North rejected the daily auto-shutdown schedule (`LocationNotAvailableForResourceType`), so we deleted that resource group and used France Central, which supports it (about 150 ms to connect). |
| VM size | **Standard_B2als_v2** (2 vCPU, 4 GiB, burstable) | Our first choice, `Standard_B2s`, was blocked in all five regions of Run 1's subscription, so both runs used the B-series v2 size. The app may use up to 768 MiB, and PostgreSQL and the image build share the VM, so 4 GiB leaves room. Idle use was 65 MiB for the app and 29 MiB for the database. List price: $0.0451 per hour in UAE North, $0.0425 in France Central. |
| Operating system | **Ubuntu Server 24.04 LTS** | Long-term support, Docker's official packages, and cloud-init for first-boot setup. Our AWS instance uses Amazon Linux 2023, which is AWS's own distribution. |
| Security | SSH key only, Trusted Launch, managed identity | No passwords, Secure Boot and vTPM, and no stored cloud credentials. |

On first boot, cloud-init installs Docker Engine and Compose. The deploy script copies only the build inputs over SSH, generates the database password and CSRF secret on the VM (file mode 0600), builds the image, runs the migrations and starts the app. Creating the VM took 73 seconds. The first deployment, including the image build, took 83 seconds.

**Result:** the app opened in a browser through the VM's DNS name on port 8080 (screenshots 09 and 10), with both containers healthy (08). We kept port 8080 because the app compares the browser's address with its configured origin, which includes the port.

![The app running on Azure, with photos served from the managed disk](../evidence/screenshots/09-app-browser-home.png)

## 3. Networking and security

The VNet `10.20.0.0/16` has two subnets. **`snet-public`** (`10.20.1.0/24`) holds the VM. **`snet-private`** (`10.20.2.0/24`) holds only the private endpoint for Blob Storage; it has no public IP and its default outbound access is turned off. Each subnet has its own Network Security Group (screenshots 03 to 05).

![Inbound rules of the public subnet's NSG (our own address is hidden)](../evidence/screenshots/04-nsg-public-rules.png)

We checked the rules with Network Watcher's IP flow verify, and by probing the ports from our computer (06):

| Inbound traffic to the VM | Result | Rule that decided |
|---|---|---|
| SSH 22 from our IP | Allowed | Allow-SSH-From-Admin (100) |
| App 8080 from our IP | Allowed | Allow-App-HTTP-8080 (110) |
| SSH 22 or app 8080 from another internet address | Denied | Deny-All-Other-Inbound (4000) |
| PostgreSQL 5432 or admin 8001, even from our IP | Denied; ports closed | Deny-All-Other-Inbound (4000) |

Administrative access has three layers: SSH is open to one address only, it accepts only our key, and the VM's host key was read through Azure's authenticated Run Command before the first connection. Limiting access by address has a practical cost: the next day our home connection had a new public IP, so the firewall refused us too. The rule must be updated whenever that happens.

| Concept | AWS (main project) | Azure (this bonus) |
|---|---|---|
| Private network | VPC; our two subnets are in one Availability Zone | VNet; a subnet is not tied to one zone |
| What makes a subnet public | A route to an Internet Gateway in its route table | Public IPs, NSG rules and outbound settings; we created no route table or gateway |
| Firewall | Security Group on the instance: allow rules only | NSG on the subnet: allow **and deny** rules, checked by priority |
| Private access to storage | The app uses S3's public endpoint with the instance role | Private endpoint plus a private DNS zone, so Blob has the address 10.20.2.4 inside the VNet |

## 4. Storage, persistence and recovery

**Managed disk.** A separate 8 GiB disk is attached at LUN 0 and mounted at `/datadisk` by filesystem UUID (11, 12). It holds the PostgreSQL files and the photos. The setup script formats a disk only if it is blank: a second run kept the existing filesystem. We compared a fingerprint of all 10 reports before and after the first two tests:

| Persistence test | Result |
|---|---|
| Delete and recreate both containers | Same 10 reports, same fingerprint |
| Stop (deallocate) the VM, then start it | Same 10 reports and same address; app healthy 54 seconds after the start command |
| Leave it running for 34 hours | Both containers healthy with no restarts; still 10 reports, 7 with photos |

Mounting by UUID mattered in practice. After the restart Linux named the disk `/dev/sda` instead of `/dev/sdb`, and it was still mounted in the right place.

**Snapshot and recovery.** We created report A, stopped the app so the database files were consistent, took an incremental snapshot, and then created report B. Next we detached the data disk to simulate losing it. The app **refused to start** without its disk, instead of silently writing to the OS disk. We built a new disk from the snapshot, attached it and started the app. Report A was back, report B was gone, and all 7 photos opened (13, 14a, 14b, 15). The snapshot command took 17 seconds and the full restore 54 seconds. The original disk was kept.

| Before the restore: reports A and B | After the restore: only report A |
|---|---|
| ![](../evidence/screenshots/14a-restore-before.png) | ![](../evidence/screenshots/14b-restore-after.png) |

**Blob Storage and SAS.** The storage account accepts only Entra ID sign-in: account keys and anonymous access are disabled, and its firewall allows only our IP and the private endpoint (16a, 16b). We uploaded two files, downloaded one and confirmed a matching SHA-256 (18). Then we issued a user delegation SAS: read-only, one file, HTTPS only, valid for 60 minutes (19, 20).

| Request | Result |
|---|---|
| Read the file with the SAS | 200, content shown |
| Read it without the SAS | 409, refused |
| Write with the same SAS | 403 |
| Read a different file with the same SAS | 403 |
| Use plain HTTP | 400, refused |
| Read again after revoking the delegation keys | 403 |

## 5. Access management and Azure CLI

An Azure role assignment joins a **who**, a **role** and a **scope**. Before any data role was assigned, our own account, the subscription **Owner, was refused** when listing the files (22). Owner manages resources; reading the data inside them is a separate permission. We then made two narrow assignments (23a, 23b):

| Who | Role | Scope |
|---|---|---|
| Our account | Storage Blob Data Contributor | This storage account only |
| The VM's managed identity | Storage Blob Data Contributor | The `backups` container only |

The VM backs up the database and photos to `backups` with its managed identity, so no key is stored anywhere. Three uploads returned 201, and four forbidden actions failed as intended (24): listing `uploads` (403), writing to `uploads` (403), reading the resource group (403), and reaching the metadata service from inside the app container (blocked).

All resources were created with the Azure CLI. [cli-commands.md](cli-commands.md) explains each command, and screenshot 25 shows them from our log. Three examples from three services:

1. `az vm create` (Compute) creates the VM with its network card, OS disk and managed identity.
2. `az storage blob generate-sas --as-user` (Storage) issues the temporary link without any account key.
3. `az role assignment create --scope .../containers/backups` (Authorization) limits the VM to one container.

## 6. AWS and Azure compared, from our implementation

| Area | What we observed |
|---|---|
| **Compute** | Both gave us a small burstable Linux VM, and the same Dockerfile and base Compose file ran on both. Availability differed: our student subscription blocked the first Azure size in every allowed region, while the Learner Lab gave us the `t3.small` we had planned. Azure also has to be *deallocated* to stop the compute charge. |
| **Networking** | Azure's explicit deny rule and IP flow verify made the policy easy to prove, because the tool names the rule that decided. In AWS the public/private split is clearer, because the route table shows it. Azure's private endpoint needed extra DNS objects, and missing one broke name resolution (Section 7). |
| **Storage** | Disk recovery follows the same steps on both: snapshot, new volume, attach, mount by UUID. On AWS we verified a sample file from a restored volume; on Azure we restored the whole running application. For temporary links, S3 presigned URLs and Azure SAS both refused unsigned requests. The delegation SAS could also be cancelled early with one command, which we tested. |
| **Identity** | This was the biggest difference. In the Learner Lab we had to use the provided `LabRole`: seven attached policies, three of which we were not allowed to read, and more permissions than the app needs. On Azure we wrote our own assignment, limited to one container, and it was working within a minute. |
| **Metadata service** | On AWS the app container must reach it to get S3 credentials, so our firewall allows that one container. On Azure the backup runs on the VM itself, so we blocked every container. |
| **Pricing and resources** | Per hour, the Azure VM ($0.0451 in UAE North, $0.0425 in France Central, 4 GiB) lists at about twice our AWS instance ($0.0209, 2 GiB, us-east-1), with twice the memory. One resource group holds everything, so a single command deletes it; on AWS we tracked resources one by one by tag and ID. |
| **Ease of use** | From creating the first Azure resource to a healthy app took under six minutes. Learner Lab credentials expire and interrupted our AWS checks more than once; the Azure sign-in lasted for the whole session. Azure's command output was less consistent, as Section 7 shows. |

**A limit of this comparison:** on AWS the app stores photos directly in S3. It has no Azure Blob mode, so on Azure the photos stay on the managed disk and Blob holds backups and shared files.

**Cost.** At list prices our setup costs about **$0.066 per hour**, or $1.58 a day, while running. Azure Cost Management then showed what we were really charged:

| Service | 17 December, the first full day |
|---|---|
| Virtual machine | $1.08 |
| Private endpoint and public IP | $0.35 |
| Disks and storage | $0.16 |
| Private DNS zone | $0.02 |
| **Total** | **$1.61** |

The estimate and the charge differ by 3 cents. The total recorded by midday on 18 December was $1.95, all paid from student credit. With the VM stopped, the setup still costs about $0.50 a day, mostly for the endpoint and the IP. Run 1 first used a daily auto-shutdown (26), then turned it off so the app stayed available; Run 2 kept it on (20:00 UTC) for the whole recording. Both resource groups are deleted with `99-cleanup.sh` after the demo. Run 1 was charged $1.95 by midday on 18 December. Run 2 lasted a few hours on 19 December; at the list price above we estimate it at about $1, also from student credit.

## 7. Problems we met and fixed

- **The VM size was blocked.** `Standard_B2s` was unavailable everywhere we could deploy. Our check script then rejected the replacement too, because it counted a limit on choosing availability zones, which we do not use. We corrected the check.
- **The backup ended early but reported success.** The script reached the VM through standard input, and the database dump command consumed the rest of it. A local test with a fake storage endpoint showed that nothing was uploaded. Giving that command an empty input fixed it, and the real backup then worked. Lesson: check the result, not only the exit code.
- **The VM could not find the storage account.** For one command, the CLI answers "success" with an empty result when the object does not exist, so our script skipped creating the DNS link. We now check the actual list.
- **The region we picked could not take the shutdown schedule** (Run 2). The policy allowed Italy North, but auto-shutdown is not offered there. Deleting one resource group and re-running the idempotent scripts in France Central took a few minutes. Lesson: check every service the design needs in a region, not only the VM size.
- **Azure sometimes answered "not found" right after a create** (Run 2). In France Central, reading an NSG, VNet, VM or public IP seconds after creating it failed several times, although the resource existed. Because every script reuses what already exists, re-running the same script finished the job.
- **A check failed only on Windows.** `curl` could not write to `/dev/null` in Git Bash with the path settings the Azure CLI needs, which stopped the script after a successful deployment.

## 8. AI assistance

Claude Code (Anthropic) wrote the scripts, the Compose override, the diagram and the first draft of this report. On 17 December 2026 (Run 1) and 19 December 2026 (Run 2) a team member signed in to Azure and approved the deployment. Claude Code then ran the scripts in those sessions, diagnosed and fixed the problems in Section 7, captured the screenshots and filled in the measured results. The team is responsible for reviewing this report and for understanding the work it describes. Details are in `AI_ASSISTANCE.md`.

## References

- Microsoft Learn: [Network security groups](https://learn.microsoft.com/en-us/azure/virtual-network/network-security-groups-overview), [IP flow verify](https://learn.microsoft.com/en-us/azure/network-watcher/ip-flow-verify-overview), [Private endpoint DNS](https://learn.microsoft.com/en-us/azure/private-link/private-endpoint-dns), [User delegation SAS](https://learn.microsoft.com/en-us/rest/api/storageservices/create-user-delegation-sas), [Roles for blob data](https://learn.microsoft.com/en-us/azure/storage/blobs/assign-azure-role-data-access), [Incremental snapshots](https://learn.microsoft.com/en-us/azure/virtual-machines/disks-incremental-snapshots).
- Prices: [Azure Retail Prices API](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices), UAE North, read on 17 December 2026, and France Central, read on 19 December 2026. Charges: Azure Cost Management for our resource group, read on 18 December 2026.
- Our AWS records: `docs/member-2/network-as-built.md`, `docs/member-3/PHASE_02_IAM_MATRIX.md`, `docs/member-3/PHASE_05_FINAL_REPORT.md`, `docs/integration-cost-review.md`, and the S3 checks in `docs/aws-release/AWS_REDEPLOYMENT_REPORT.md` (branch `codex/aws-release-preflight`).
