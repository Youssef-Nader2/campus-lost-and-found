#!/usr/bin/env bash
# Demo-video helper: runs the terminal parts of the Azure bonus demo one at a time.
# Press Enter to run the next command; read your lines while the output appears.
# Run from the repository root:   ./azure-bonus/demo-run.sh
source "$(dirname "$0")/scripts/lib.sh"
require_login
require_state VM_FQDN

step() {
  printf '\n\033[1;35m### %s\033[0m\n' "$1"
  read -r -p "[Enter] to run: $2 " _
  eval "$2"
}

URL="http://$VM_FQDN:$APP_PORT/"

step "1. VM + Docker: containers on the VM" \
  "ssh_vm 'sudo bash $REMOTE_DIR/azure-bonus/vm/stack.sh status'"
step "1. VM + Docker: health check from this computer" \
  "curl -s ${URL}health; echo"
echo "Open in the browser now: $URL  (create one synthetic report with a photo)"

step "2. Networking: NSG decisions and port probe" \
  "./azure-bonus/scripts/10-verify.sh 2>&1 | sed -n '/IP flow verify/,/Inside the VM/p'"

step "3. Storage: data disk mounted inside the VM" \
  "ssh_vm 'df -h /datadisk; lsblk -o NAME,SIZE,MOUNTPOINT | grep -v loop'"
step "3. Storage: take the snapshot" \
  "./azure-bonus/scripts/09-snapshot-restore.sh snapshot"
echo "Now create ONE more report in the browser (it must disappear after the restore)."
step "3. Storage: restore the data disk from the snapshot (~2 min, speed up in editing)" \
  "./azure-bonus/scripts/09-snapshot-restore.sh restore"
echo "Refresh the browser: the last report is gone, the earlier ones are back."

step "4. Blob + SAS: upload, download, user-delegation SAS tests" \
  "./azure-bonus/scripts/07-blob-sas.sh"
echo "Open the SAS URL from azure-bonus/.state/sas-url.txt in the browser (blur the sig=...)."
step "4. Blob + SAS: revoke the SAS" \
  "./azure-bonus/scripts/07-blob-sas.sh revoke"

step "5. RBAC: VM managed identity backup + denied tests" \
  "./azure-bonus/scripts/08-vm-backup.sh"
step "5. RBAC: role assignments and their scopes" \
  "az role assignment list --all --query \"[?contains(scope, '$STORAGE_ACCOUNT')].{role:roleDefinitionName, principalType:principalType, scope:scope}\" -o table"

step "6. Wrap-up: auto-shutdown schedule" \
  "az resource show -g $RG -n shutdown-computevm-$VM --resource-type Microsoft.DevTestLab/schedules --query '{status:properties.status, time:properties.dailyRecurrence.time, tz:properties.timeZoneId}' -o table"
echo "Last: say you will run ./azure-bonus/scripts/99-cleanup.sh after the recording (do NOT run it on camera unless you are finished)."
