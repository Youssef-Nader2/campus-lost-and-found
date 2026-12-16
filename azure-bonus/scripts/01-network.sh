#!/usr/bin/env bash
# Resource group, VNet with a public and a private subnet, and one NSG per subnet.
source "$(dirname "$0")/lib.sh"
require_login
require_state ADMIN_IP

log "Resource group $RG in $LOCATION"
run az group create -n "$RG" -l "$LOCATION" --tags "${TAGS[@]}" -o table

case "$APP_ACCESS" in
  admin) APP_SOURCE="$ADMIN_IP/32" ;;
  Internet) APP_SOURCE="Internet" ;;
  *) die "APP_ACCESS must be admin or Internet" ;;
esac

log "NSG for the public subnet: SSH from your IP only, app port $APP_PORT, deny everything else"
exists network nsg show -g "$RG" -n "$NSG_PUBLIC" \
  || run az network nsg create -g "$RG" -n "$NSG_PUBLIC" -l "$LOCATION" --tags "${TAGS[@]}" -o none
run az network nsg rule create -g "$RG" --nsg-name "$NSG_PUBLIC" -n Allow-SSH-From-Admin \
  --priority 100 --direction Inbound --access Allow --protocol Tcp \
  --source-address-prefixes "$ADMIN_IP/32" --source-port-ranges '*' \
  --destination-address-prefixes "$PUBLIC_SUBNET_CIDR" --destination-port-ranges 22 \
  --description "Administrative SSH only from the operator's /32" -o none
run az network nsg rule create -g "$RG" --nsg-name "$NSG_PUBLIC" -n Allow-App-HTTP-8080 \
  --priority 110 --direction Inbound --access Allow --protocol Tcp \
  --source-address-prefixes "$APP_SOURCE" --source-port-ranges '*' \
  --destination-address-prefixes "$PUBLIC_SUBNET_CIDR" --destination-port-ranges "$APP_PORT" \
  --description "Campus Lost & Found web app (Docker published port)" -o none
run az network nsg rule create -g "$RG" --nsg-name "$NSG_PUBLIC" -n Deny-All-Other-Inbound \
  --priority 4000 --direction Inbound --access Deny --protocol '*' \
  --source-address-prefixes '*' --source-port-ranges '*' \
  --destination-address-prefixes '*' --destination-port-ranges '*' \
  --description "Explicit deny: PostgreSQL 5432, admin 8001 and everything else stay closed" -o none

log "NSG for the private subnet: HTTPS from inside the VNet only"
exists network nsg show -g "$RG" -n "$NSG_PRIVATE" \
  || run az network nsg create -g "$RG" -n "$NSG_PRIVATE" -l "$LOCATION" --tags "${TAGS[@]}" -o none
run az network nsg rule create -g "$RG" --nsg-name "$NSG_PRIVATE" -n Allow-HTTPS-From-Public-Subnet \
  --priority 100 --direction Inbound --access Allow --protocol Tcp \
  --source-address-prefixes "$PUBLIC_SUBNET_CIDR" --source-port-ranges '*' \
  --destination-address-prefixes "$PRIVATE_SUBNET_CIDR" --destination-port-ranges 443 \
  --description "App VM to the Blob private endpoint" -o none
run az network nsg rule create -g "$RG" --nsg-name "$NSG_PRIVATE" -n Deny-All-Other-Inbound \
  --priority 4000 --direction Inbound --access Deny --protocol '*' \
  --source-address-prefixes '*' --source-port-ranges '*' \
  --destination-address-prefixes '*' --destination-port-ranges '*' \
  --description "Nothing else may reach the private subnet" -o none

log "Virtual network $VNET ($VNET_CIDR)"
exists network vnet show -g "$RG" -n "$VNET" \
  || run az network vnet create -g "$RG" -n "$VNET" -l "$LOCATION" \
       --address-prefixes "$VNET_CIDR" --tags "${TAGS[@]}" -o none

if ! exists network vnet subnet show -g "$RG" --vnet-name "$VNET" -n "$SUBNET_PUBLIC"; then
  run az network vnet subnet create -g "$RG" --vnet-name "$VNET" -n "$SUBNET_PUBLIC" \
    --address-prefixes "$PUBLIC_SUBNET_CIDR" --network-security-group "$NSG_PUBLIC" -o none
fi

if ! exists network vnet subnet show -g "$RG" --vnet-name "$VNET" -n "$SUBNET_PRIVATE"; then
  # --default-outbound false makes it a true private subnet: no implicit internet egress.
  # --private-endpoint-network-policies Enabled makes the NSG apply to the private endpoint.
  if ! run az network vnet subnet create -g "$RG" --vnet-name "$VNET" -n "$SUBNET_PRIVATE" \
      --address-prefixes "$PRIVATE_SUBNET_CIDR" --network-security-group "$NSG_PRIVATE" \
      --private-endpoint-network-policies Enabled --default-outbound false -o none; then
    warn "This Azure CLI version rejected --default-outbound; creating the subnet without it."
    run az network vnet subnet create -g "$RG" --vnet-name "$VNET" -n "$SUBNET_PRIVATE" \
      --address-prefixes "$PRIVATE_SUBNET_CIDR" --network-security-group "$NSG_PRIVATE" \
      --private-endpoint-network-policies Enabled -o none
  fi
fi

log "Result"
run az network vnet subnet list -g "$RG" --vnet-name "$VNET" \
  --query "[].{subnet:name, prefix:addressPrefix, nsg:networkSecurityGroup.id, defaultOutbound:defaultOutboundAccess}" -o table
for nsg in "$NSG_PUBLIC" "$NSG_PRIVATE"; do
  run az network nsg rule list -g "$RG" --nsg-name "$nsg" \
    --query "sort_by([], &priority)[].{name:name, priority:priority, access:access, protocol:protocol, source:sourceAddressPrefix, ports:destinationPortRange}" -o table
done
log "Network ready. Next: ./azure-bonus/scripts/02-vm.sh"
