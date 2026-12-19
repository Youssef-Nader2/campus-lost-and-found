#!/usr/bin/env bash
# Create a separate Azure Managed Disk, attach it to the VM at LUN 0, then
# format (only if blank) and mount it at /datadisk for PostgreSQL and photos.
source "$(dirname "$0")/lib.sh"
require_login
require_state VM_IP

log "Managed data disk $DATA_DISK ($DATA_DISK_SIZE_GB GiB, $DISK_SKU)"
exists disk show -g "$RG" -n "$DATA_DISK" \
  || run az disk create -g "$RG" -n "$DATA_DISK" -l "$LOCATION" \
       --size-gb "$DATA_DISK_SIZE_GB" --sku "$DISK_SKU" --tags "${TAGS[@]}" -o none

log "Attach $DATA_DISK_ACTIVE to $VM at LUN 0"
attached="$(azv vm show -g "$RG" -n "$VM" --query "storageProfile.dataDisks[?lun==\`0\`].name | [0]")"
if [[ -z "$attached" ]]; then
  run az vm disk attach -g "$RG" --vm-name "$VM" --name "$DATA_DISK_ACTIVE" --lun 0 --caching None -o none
elif [[ "$attached" != "$DATA_DISK_ACTIVE" ]]; then
  die "LUN 0 already holds $attached, expected $DATA_DISK_ACTIVE"
fi
run az vm show -g "$RG" -n "$VM" \
  --query "storageProfile.dataDisks[].{lun:lun, name:name, sizeGb:diskSizeGb, caching:caching}" -o table

log "Format (only if blank) and mount inside the VM"
ssh_vm_script "$BONUS_DIR/vm/setup-data-disk.sh" 0

log "Data disk ready. Next: ./azure-bonus/scripts/04-deploy-app.sh"
