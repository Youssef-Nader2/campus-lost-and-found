#!/usr/bin/env bash
# Azure RBAC with least privilege:
#  1. Show that even a subscription Owner cannot read blob data (control plane
#     and data plane are separate in Azure RBAC).
#  2. Operator (you): Storage Blob Data Contributor on this one storage account.
#  3. VM managed identity: Storage Blob Data Contributor on the "backups"
#     container only; no role on the uploads container, the account or the RG.
source "$(dirname "$0")/lib.sh"
require_login
require_state STORAGE_ACCOUNT STORAGE_ACCOUNT_ID USER_OBJECT_ID VM_PRINCIPAL_ID

ROLE="Storage Blob Data Contributor"
BACKUPS_SCOPE="$STORAGE_ACCOUNT_ID/blobServices/default/containers/$CONTAINER_BACKUPS"

log "What the built-in role allows (data actions only, no management actions)"
run az role definition list --name "$ROLE" \
  --query "[0].{role:roleName, actions:join(', ', permissions[0].actions), dataActions:join(', ', permissions[0].dataActions)}" -o yaml

log "Before any data role: your Owner/Contributor role does NOT grant blob data access"
if az storage blob list --account-name "$STORAGE_ACCOUNT" -c "$CONTAINER_UPLOADS" --auth-mode login -o none 2>"$STATE_DIR/denied.txt"; then
  warn "Access already works (a data role may already be assigned)."
else
  grep -oE 'AuthorizationPermissionMismatch|AuthorizationFailure|This request is not authorized[^.]*' "$STATE_DIR/denied.txt" | head -n1 \
    | sed 's/^/Denied as expected: /' || cat "$STATE_DIR/denied.txt"
fi

assign() {  # principal-id principal-type scope
  local existing
  existing="$(azv role assignment list --assignee "$1" --role "$ROLE" --scope "$3" --query "[0].id")"
  if [[ -z "$existing" ]]; then
    run az role assignment create --assignee-object-id "$1" --assignee-principal-type "$2" \
      --role "$ROLE" --scope "$3" -o none
  else
    ok "Assignment already exists at $3"
  fi
}

log "Assign $ROLE to you, scoped to the storage account only"
assign "$USER_OBJECT_ID" User "$STORAGE_ACCOUNT_ID"

log "Assign $ROLE to the VM's managed identity, scoped to the $CONTAINER_BACKUPS container only"
assign "$VM_PRINCIPAL_ID" ServicePrincipal "$BACKUPS_SCOPE"

log "Role assignments (note the narrow scopes)"
for principal in "$USER_OBJECT_ID" "$VM_PRINCIPAL_ID"; do
  run az role assignment list --assignee "$principal" --all \
    --query "[?contains(scope, '$STORAGE_ACCOUNT')].{principal:principalName, type:principalType, role:roleDefinitionName, scope:scope}" -o table
done

log "Wait for RBAC propagation (can take a few minutes)"
for attempt in $(seq 1 30); do
  # Listing blobs needs the data action; listing containers alone would also work for Owner.
  if az storage blob list --account-name "$STORAGE_ACCOUNT" -c "$CONTAINER_UPLOADS" --auth-mode login -o none 2>/dev/null; then
    ok "Data-plane access works with Microsoft Entra ID (no account keys)"
    break
  fi
  [[ $attempt -lt 30 ]] || die "Role assignment did not propagate after 10 minutes; re-run this script."
  sleep 20
done
run az storage container list --account-name "$STORAGE_ACCOUNT" --auth-mode login --query "[].name" -o table
log "RBAC ready. Next: ./azure-bonus/scripts/07-blob-sas.sh"
