#!/usr/bin/env bash
# Evidence pass: inventory, NSG effective decisions (IP flow verify), external
# port probes, app health, disks, role assignments and blobs. Saves a copy of the
# output under azure-bonus/.state/ (redact IPs/IDs before putting it in a report).
source "$(dirname "$0")/lib.sh"
require_login
require_state VM_IP VM_FQDN ADMIN_IP

OUT="$STATE_DIR/verify-$(date -u +%Y%m%dT%H%M%SZ).txt"
exec > >(tee "$OUT") 2>&1

log "All resources in $RG"
run az resource list -g "$RG" --query "sort_by([], &type)[].{name:name, type:type, location:location}" -o table

log "VM"
run az vm show -g "$RG" -n "$VM" -d --query "{size:hardwareProfile.vmSize, power:powerState, privateIp:privateIps, fqdn:fqdns}" -o table

log "NSG decisions with Network Watcher IP flow verify"
PRIVATE_IP="$(azv vm show -g "$RG" -n "$VM" -d --query privateIps)"
# Network Watcher is free and is normally auto-enabled per region; enable it if missing.
if [[ -z "$(azv network watcher list --query "[?location=='$LOCATION'].name")" ]]; then
  run az network watcher configure -g NetworkWatcherRG -l "$LOCATION" --enabled true -o none
fi
flow() {  # description port remote-ip
  local result
  result="$(azv network watcher test-ip-flow -g "$RG" --vm "$VM" --direction Inbound --protocol TCP \
    --local "$PRIVATE_IP:$2" --remote "$3:50000" --query "[access, ruleName]" | tr '\n' ' ')"
  printf '%-48s %s\n' "$1" "$result"
}
OTHER_IP="203.0.113.10"   # documentation-only address standing in for "anyone else"
flow "SSH 22 from the admin IP"            22   "$ADMIN_IP"
flow "SSH 22 from another internet IP"     22   "$OTHER_IP"
flow "App 8080 from the admin IP"          8080 "$ADMIN_IP"
flow "App 8080 from another internet IP"   8080 "$OTHER_IP"
flow "PostgreSQL 5432 from the admin IP"   5432 "$ADMIN_IP"
flow "Admin 8001 from the admin IP"        8001 "$ADMIN_IP"

log "Probe the public IP from this computer"
for port in 22 8080 5432 8001; do
  if timeout 5 bash -c "</dev/tcp/$VM_IP/$port" 2>/dev/null; then r=open; else r="closed/filtered"; fi
  printf 'TCP %-5s %s\n' "$port" "$r"
done
curl -fsS --max-time 5 "http://$VM_FQDN:$APP_PORT/health" && echo

log "Inside the VM: mounts, containers, published ports"
run ssh_vm "df -h /datadisk; sudo bash $REMOTE_DIR/azure-bonus/vm/stack.sh status; sudo ss -ltn | grep -E ':(8080|5432|8001)\b' || true"

log "Disks and snapshots"
run az disk list -g "$RG" --query "[].{disk:name, sizeGb:diskSizeGB, sku:sku.name, state:diskState}" -o table
run az snapshot list -g "$RG" --query "[].{snapshot:name, incremental:incremental, created:timeCreated}" -o table

if [[ -n "${STORAGE_ACCOUNT_ID:-}" ]]; then
  log "Role assignments on the storage account and below"
  run az role assignment list --all \
    --query "[?contains(scope, '$STORAGE_ACCOUNT')].{principal:principalName, type:principalType, role:roleDefinitionName, scope:scope}" -o table
  log "Blobs"
  for c in "$CONTAINER_UPLOADS" "$CONTAINER_BACKUPS"; do
    run az storage blob list --account-name "$STORAGE_ACCOUNT" -c "$c" --auth-mode login --query "[].name" -o tsv || true
  done
fi
log "Saved to $OUT"
