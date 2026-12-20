#!/usr/bin/env bash
# Read-only checks plus local setup: tools, sign-in, region, VM size, quota,
# admin IP, SSH key and a random suffix for globally unique names.
# Creates no Azure resource (it only registers resource providers).
source "$(dirname "$0")/lib.sh"

log "Local tools"
for tool in az ssh ssh-keygen curl tar openssl; do
  command -v "$tool" >/dev/null 2>&1 || die "$tool is not installed or not on PATH"
  ok "$tool found"
done
az version --query '"azure-cli"' -o tsv | tr -d '\r' | sed 's/^/Azure CLI version: /'

log "Azure sign-in and subscription"
require_login
run az account show --query "{subscription:name, state:state, user:user.name, tenant:tenantDisplayName}" -o table
SUBSCRIPTION_ID="$(azv account show --query id)"
save_state SUBSCRIPTION_ID "$SUBSCRIPTION_ID"
USER_OBJECT_ID="$(azv ad signed-in-user show --query id)"
save_state USER_OBJECT_ID "$USER_OBJECT_ID"
roles="$(azv role assignment list --assignee "$USER_OBJECT_ID" --all --include-inherited \
  --query "[?scope=='/subscriptions/$SUBSCRIPTION_ID'].roleDefinitionName" | tr '\n' ' ')"
echo "Your roles on this subscription: ${roles:-none found}"
if [[ "$roles" != *Owner* && "$roles" != *"User Access Administrator"* ]]; then
  warn "You need Owner (or Contributor + User Access Administrator) to create role assignments in 06-rbac.sh."
fi

log "Resource providers"
for ns in Microsoft.Compute Microsoft.Network Microsoft.Storage Microsoft.DevTestLab; do
  state="$(azv provider show --namespace "$ns" --query registrationState)"
  if [[ "$state" != "Registered" ]]; then
    run az provider register --namespace "$ns" --wait
  fi
  ok "$ns registered"
done

log "Region $LOCATION"
[[ -n "$(azv account list-locations --query "[?name=='$LOCATION'].name")" ]] \
  || die "Unknown region $LOCATION"
allowed="$(az policy assignment list --query "[].parameters.listOfAllowedLocations.value" -o tsv 2>/dev/null | tr -d '\r' | tr '\t\n' '  ' || true)"
if [[ -n "${allowed// /}" ]]; then
  echo "Allowed-locations policy on this subscription: $allowed"
  [[ " $allowed " == *" $LOCATION "* ]] || die "$LOCATION is not allowed by policy. Pick one of the regions above in config.env."
fi
ok "$LOCATION can be used"

log "VM size $VM_SIZE in $LOCATION"
# Count only region-wide blocks. Student subscriptions often also carry a "Zone"
# restriction, which does not matter here: 02-vm.sh does not pick a zone.
sku="$(azv vm list-skus -l "$LOCATION" --size "$VM_SIZE" --resource-type virtualMachines \
  --query "[?name=='$VM_SIZE'] | [0].{name:name, restricted:length(restrictions[?type=='Location'])}")"
[[ -n "$sku" ]] || die "$VM_SIZE is not offered in $LOCATION. Try Standard_B2als_v2 or another region."
read -r _ restricted <<<"$sku"
[[ "$restricted" == "0" ]] || die "$VM_SIZE is restricted for this subscription in $LOCATION (SkuNotAvailable). Change VM_SIZE or LOCATION."
ok "$VM_SIZE is available"
run az vm list-usage -l "$LOCATION" \
  --query "[?localName=='Total Regional vCPUs' || localName=='Standard BS Family vCPUs'].{quota:localName, used:currentValue, limit:limit}" -o table

log "Administrator IP for SSH"
if [[ -z "${ADMIN_IP:-}" ]]; then
  ADMIN_IP="$(curl -fsS --max-time 10 https://api.ipify.org | tr -d '\r\n')"
fi
[[ "$ADMIN_IP" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]] || die "Could not determine an IPv4 address; set ADMIN_IP in config.env"
save_state ADMIN_IP "$ADMIN_IP"
ok "SSH and the storage firewall will allow only $ADMIN_IP/32"

log "SSH key"
if [[ ! -f "$SSH_KEY" ]]; then
  mkdir -p "$(dirname "$SSH_KEY")"
  run ssh-keygen -q -t ed25519 -N "" -C "campus-lf-azure-bonus" -f "$SSH_KEY"
fi
[[ -f "$SSH_KEY.pub" ]] || die "Public key $SSH_KEY.pub is missing"
ok "Using $SSH_KEY.pub ($(ssh-keygen -lf "$SSH_KEY.pub" | awk '{print $2}'))"

log "Unique suffix"
if [[ -z "${SUFFIX:-}" ]]; then
  save_state SUFFIX "$(openssl rand -hex 3)"
fi
save_state STORAGE_ACCOUNT "st${PREFIX}${SUFFIX}"
save_state DNS_LABEL "${PREFIX}-${SUFFIX}"
ok "Storage account will be $STORAGE_ACCOUNT, DNS label $DNS_LABEL"

log "Preflight passed. Next: ./azure-bonus/scripts/01-network.sh"
