#!/usr/bin/env bash
# Back up the app (database dump + photos) from the VM to Blob Storage with the
# VM's managed identity, over the private endpoint, and run negative RBAC tests.
source "$(dirname "$0")/lib.sh"
require_login
require_state STORAGE_ACCOUNT SUBSCRIPTION_ID VM_IP

log "Run the backup and least-privilege tests on the VM"
ssh_vm_script "$BONUS_DIR/vm/backup-to-blob.sh" \
  "$STORAGE_ACCOUNT" "$CONTAINER_BACKUPS" "$CONTAINER_UPLOADS" "$SUBSCRIPTION_ID" "$RG" \
  || die "One or more checks failed (see [FAIL] lines). RBAC changes can take a few minutes; re-run if 06-rbac.sh was just run."

log "Backups as seen from your account"
run az storage blob list --account-name "$STORAGE_ACCOUNT" -c "$CONTAINER_BACKUPS" --auth-mode login \
  --query "[].{name:name, bytes:properties.contentLength, modified:properties.lastModified}" -o table
log "Next: ./azure-bonus/scripts/09-snapshot-restore.sh snapshot"
