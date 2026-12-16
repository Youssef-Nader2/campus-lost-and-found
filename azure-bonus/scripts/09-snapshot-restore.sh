#!/usr/bin/env bash
# Disk snapshot and point-in-time recovery of the application data disk.
#   ./09-snapshot-restore.sh snapshot   consistent incremental snapshot of the data disk
#   ./09-snapshot-restore.sh restore    simulate disk loss, rebuild the disk from the snapshot
#   ./09-snapshot-restore.sh status     list disks and snapshots
# Demo flow: create report A in the browser -> snapshot -> create report B ->
# restore -> report A is back and report B is gone (the data really came from
# the snapshot). The original disk is detached and kept, never deleted.
source "$(dirname "$0")/lib.sh"
require_login
require_state VM_IP

STACK="sudo bash $REMOTE_DIR/azure-bonus/vm/stack.sh"

status() {
  run az disk list -g "$RG" --query "[].{disk:name, sizeGb:diskSizeGB, sku:sku.name, state:diskState, source:creationData.sourceResourceId}" -o table
  run az snapshot list -g "$RG" --query "[].{snapshot:name, incremental:incremental, sizeGb:diskSizeGB, created:timeCreated, state:provisioningState}" -o table
}

case "${1:-status}" in
snapshot)
  log "Write a recovery marker on the data disk"
  run ssh_vm "echo \"snapshot taken $(date -u +%Y-%m-%dT%H:%M:%SZ)\" | sudo tee /datadisk/recovery-marker.txt"
  log "Stop the stack so PostgreSQL files are consistent, then flush to disk"
  run ssh_vm "$STACK stop && sync"
  SNAPSHOT="snap-${PREFIX}-data-$(date -u +%Y%m%d-%H%M%S)"
  DISK_ID="$(azv disk show -g "$RG" -n "$DATA_DISK_ACTIVE" --query id)"
  run az snapshot create -g "$RG" -n "$SNAPSHOT" -l "$LOCATION" --source "$DISK_ID" \
    --incremental true --tags "${TAGS[@]}" -o none
  for _ in $(seq 1 60); do
    pct="$(azv snapshot show -g "$RG" -n "$SNAPSHOT" --query "completionPercent")"
    [[ -z "$pct" || "$pct" == "100.0" || "$pct" == "100" ]] && break
    echo "Snapshot copy $pct%"; sleep 10
  done
  save_state SNAPSHOT "$SNAPSHOT"
  log "Restart the stack"
  run ssh_vm "$STACK start"
  status
  log "Snapshot $SNAPSHOT done. Now create a NEW report in the browser (it should vanish after restore), then run: $0 restore"
  ;;

restore)
  require_state SNAPSHOT
  RESTORED="disk-${PREFIX}-data-restored-$(date -u +%H%M%S)"
  echo "This stops the app, detaches $DATA_DISK_ACTIVE (kept, not deleted) and attaches"
  echo "a new disk $RESTORED created from snapshot $SNAPSHOT."
  confirm_word RESTORE "Proceed?"

  log "Simulate losing the data disk: stop the app, unmount and detach the disk"
  run ssh_vm "$STACK stop && sudo umount /datadisk"
  run az vm disk detach -g "$RG" --vm-name "$VM" --name "$DATA_DISK_ACTIVE" -o none
  log "The app now refuses to start (fail closed: no data disk)"
  ssh_vm "$STACK start" || ok "Start refused as expected"

  log "Create a new managed disk from the snapshot and attach it at LUN 0"
  run az disk create -g "$RG" -n "$RESTORED" -l "$LOCATION" --source "$SNAPSHOT" --sku "$DISK_SKU" --tags "${TAGS[@]}" -o none
  run az vm disk attach -g "$RG" --vm-name "$VM" --name "$RESTORED" --lun 0 --caching None -o none
  save_state DATA_DISK_ACTIVE "$RESTORED"

  log "Mount the restored disk (same filesystem UUID, so no reformat) and start the app"
  ssh_vm_script "$BONUS_DIR/vm/setup-data-disk.sh" 0
  run ssh_vm "cat /datadisk/recovery-marker.txt"
  run ssh_vm "$STACK start"
  status
  log "Restored. Refresh $( [[ -n "${VM_FQDN:-}" ]] && echo "http://$VM_FQDN:$APP_PORT/" ): reports from before the snapshot are back; the one created after it is gone."
  ;;

status) status ;;
*) die "usage: $0 snapshot|restore|status" ;;
esac
