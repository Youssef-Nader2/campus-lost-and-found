#!/usr/bin/env bash
# Static public IP with a DNS name, Ubuntu 24.04 LTS VM in the public subnet
# (SSH key only, system-assigned managed identity, Trusted Launch), daily
# auto-shutdown, and SSH host-key pinning through the Azure control plane.
source "$(dirname "$0")/lib.sh"
require_login
require_state DNS_LABEL ADMIN_IP

log "Static Standard public IP $PIP (DNS label $DNS_LABEL)"
exists network public-ip show -g "$RG" -n "$PIP" \
  || run az network public-ip create -g "$RG" -n "$PIP" -l "$LOCATION" \
       --sku Standard --allocation-method Static --version IPv4 \
       --dns-name "$DNS_LABEL" --tags "${TAGS[@]}" -o none

log "Virtual machine $VM ($VM_SIZE, $VM_IMAGE)"
if ! exists vm show -g "$RG" -n "$VM"; then
  # --nsg "" : no NIC-level NSG; the subnet NSG from 01-network.sh is the single policy point.
  run az vm create -g "$RG" -n "$VM" -l "$LOCATION" \
    --image "$VM_IMAGE" --size "$VM_SIZE" \
    --admin-username "$ADMIN_USERNAME" --authentication-type ssh \
    --ssh-key-values "$(native_path "$SSH_KEY.pub")" \
    --vnet-name "$VNET" --subnet "$SUBNET_PUBLIC" \
    --public-ip-address "$PIP" --nsg "" \
    --os-disk-name "$OS_DISK" --os-disk-size-gb 30 --storage-sku StandardSSD_LRS \
    --security-type TrustedLaunch --enable-secure-boot true --enable-vtpm true \
    --assign-identity '[system]' \
    --custom-data "$(native_path "$BONUS_DIR/vm/cloud-init.yaml")" \
    --tags "${TAGS[@]}" -o table
fi
save_state VM_PRINCIPAL_ID "$(azv vm show -g "$RG" -n "$VM" --query identity.principalId)"
save_state VM_IP "$(vm_ip)"
save_state VM_FQDN "$(vm_fqdn)"
ok "VM identity principal: $VM_PRINCIPAL_ID"
ok "Public address: $VM_FQDN ($VM_IP)"

log "Daily auto-shutdown at $AUTO_SHUTDOWN_UTC UTC (cost guard)"
run az vm auto-shutdown -g "$RG" -n "$VM" --time "$AUTO_SHUTDOWN_UTC" -o none

log "Pin the SSH host key (read through Azure Run Command, not trusted on first use)"
hostkey="$(az vm run-command invoke -g "$RG" -n "$VM" --command-id RunShellScript \
  --scripts "cat /etc/ssh/ssh_host_ed25519_key.pub" --query "value[0].message" -o tsv \
  | tr -d '\r' | grep -oE 'ssh-ed25519 [A-Za-z0-9+/=]+' | head -n1)"
[[ -n "$hostkey" ]] || die "Could not read the VM host key"
mkdir -p "$(dirname "$KNOWN_HOSTS")"
printf '%s,%s %s\n' "$VM_FQDN" "$VM_IP" "$hostkey" >"$KNOWN_HOSTS"
chmod 600 "$KNOWN_HOSTS" 2>/dev/null || true
ok "Host key pinned: $(printf '%s\n' "$VM_IP $hostkey" | ssh-keygen -lf - | awk '{print $2}')"

log "Wait for cloud-init (Docker installation) to finish"
for attempt in $(seq 1 20); do
  if ssh_vm true 2>/dev/null; then break; fi
  [[ $attempt -lt 20 ]] || die "SSH did not become reachable from $ADMIN_IP"
  sleep 10
done
# Exit code 2 means "done with recoverable warnings"; the Docker check below is what matters.
run ssh_vm "cloud-init status --wait >/dev/null || true; cloud-init status --long | head -n 4"
run ssh_vm "lsb_release -ds; docker --version; docker compose version; systemctl is-active campus-imds-guard"

run az vm show -g "$RG" -n "$VM" -d \
  --query "{name:name, size:hardwareProfile.vmSize, os:storageProfile.imageReference.sku, power:powerState, publicIp:publicIps, privateIp:privateIps, fqdn:fqdns, identity:identity.type, securityType:securityProfile.securityType}" -o table
log "VM ready. Next: ./azure-bonus/scripts/03-data-disk.sh"
