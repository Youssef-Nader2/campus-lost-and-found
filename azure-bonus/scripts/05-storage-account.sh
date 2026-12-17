#!/usr/bin/env bash
# Locked-down Storage Account (no shared keys, no anonymous access, TLS 1.2,
# firewall default-deny), two private Blob containers, versioning + soft delete,
# and a private endpoint in the private subnet so the VM reaches Blob privately.
source "$(dirname "$0")/lib.sh"
require_login
require_state STORAGE_ACCOUNT ADMIN_IP

log "Storage account $STORAGE_ACCOUNT"
if ! exists storage account show -g "$RG" -n "$STORAGE_ACCOUNT"; then
  run az storage account create -g "$RG" -n "$STORAGE_ACCOUNT" -l "$LOCATION" \
    --kind StorageV2 --sku Standard_LRS --access-tier Hot \
    --https-only true --min-tls-version TLS1_2 \
    --allow-blob-public-access false --allow-shared-key-access false \
    --public-network-access Enabled --default-action Deny --bypass None \
    --tags "${TAGS[@]}" -o none
fi
SA_ID="$(azv storage account show -g "$RG" -n "$STORAGE_ACCOUNT" --query id)"
save_state STORAGE_ACCOUNT_ID "$SA_ID"

log "Storage firewall: allow only $ADMIN_IP from the internet"
run az storage account network-rule add -g "$RG" --account-name "$STORAGE_ACCOUNT" --ip-address "$ADMIN_IP" -o none

log "Blob versioning and 7-day soft delete (recovery from accidental overwrite/delete)"
run az storage account blob-service-properties update -g "$RG" --account-name "$STORAGE_ACCOUNT" \
  --enable-versioning true --enable-delete-retention true --delete-retention-days 7 \
  --enable-container-delete-retention true --container-delete-retention-days 7 -o none

log "Private containers: $CONTAINER_UPLOADS (files demo) and $CONTAINER_BACKUPS (VM backups)"
for container in "$CONTAINER_UPLOADS" "$CONTAINER_BACKUPS"; do
  # container-rm goes through Azure Resource Manager, so it works before any data-plane role exists.
  exists storage container-rm show -g "$RG" --storage-account "$STORAGE_ACCOUNT" -n "$container" \
    || run az storage container-rm create -g "$RG" --storage-account "$STORAGE_ACCOUNT" -n "$container" --public-access off -o none
done

log "Private endpoint for Blob in $SUBNET_PRIVATE"
PE="pe-${STORAGE_ACCOUNT}-blob"
exists network private-endpoint show -g "$RG" -n "$PE" \
  || run az network private-endpoint create -g "$RG" -n "$PE" -l "$LOCATION" \
       --vnet-name "$VNET" --subnet "$SUBNET_PRIVATE" \
       --private-connection-resource-id "$SA_ID" --group-id blob \
       --connection-name "conn-${STORAGE_ACCOUNT}-blob" --tags "${TAGS[@]}" -o none
exists network private-dns zone show -g "$RG" -n "$PRIVATE_DNS_ZONE" \
  || run az network private-dns zone create -g "$RG" -n "$PRIVATE_DNS_ZONE" --tags "${TAGS[@]}" -o none
exists network private-dns link vnet show -g "$RG" -z "$PRIVATE_DNS_ZONE" -n "link-$VNET" \
  || run az network private-dns link vnet create -g "$RG" -z "$PRIVATE_DNS_ZONE" -n "link-$VNET" \
       --virtual-network "$VNET" --registration-enabled false -o none
# Check the list: "dns-zone-group show" exits 0 with {} when the group is missing
# (Azure CLI 2.94), so exists() would skip the create and leave the VM without DNS.
[[ -n "$(azv network private-endpoint dns-zone-group list -g "$RG" --endpoint-name "$PE" --query "[?name=='default'].name")" ]] \
  || run az network private-endpoint dns-zone-group create -g "$RG" --endpoint-name "$PE" -n default \
       --private-dns-zone "$PRIVATE_DNS_ZONE" --zone-name blob -o none

log "Result"
run az storage account show -g "$RG" -n "$STORAGE_ACCOUNT" \
  --query "{name:name, sku:sku.name, httpsOnly:enableHttpsTrafficOnly, minTls:minimumTlsVersion, anonymousBlob:allowBlobPublicAccess, sharedKey:allowSharedKeyAccess, firewallDefault:networkRuleSet.defaultAction}" -o table
run az network private-endpoint show -g "$RG" -n "$PE" \
  --query "{endpoint:name, state:privateLinkServiceConnections[0].privateLinkServiceConnectionState.status}" -o table
PE_NIC_ID="$(azv network private-endpoint show -g "$RG" -n "$PE" --query "networkInterfaces[0].id")"
PE_IP="$(azv network nic show --ids "$PE_NIC_ID" --query "ipConfigurations[0].privateIPAddress")"
save_state PE_IP "$PE_IP"
ok "Private endpoint IP in $SUBNET_PRIVATE: $PE_IP"
echo "DNS answer inside the VNet (should be the private IP above):"
run ssh_vm "getent hosts $STORAGE_ACCOUNT.blob.core.windows.net"
log "Storage ready. Next: ./azure-bonus/scripts/06-rbac.sh"
