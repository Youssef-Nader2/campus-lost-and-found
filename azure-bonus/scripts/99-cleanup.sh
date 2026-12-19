#!/usr/bin/env bash
# Delete EVERYTHING created for the Azure bonus by deleting its resource group.
# Run this after the demo video and screenshots are finished.
source "$(dirname "$0")/lib.sh"
require_login

if ! exists group show -n "$RG"; then
  ok "Resource group $RG does not exist; nothing to delete."
  exit 0
fi

log "Resources that will be permanently deleted"
run az resource list -g "$RG" --query "sort_by([], &type)[].{name:name, type:type}" -o table
echo
echo "This deletes the VM, disks, snapshots, storage account (all blobs), network and IP."
confirm_word "$RG" "This cannot be undone."

run az group delete -n "$RG" --yes
ok "Resource group $RG deleted."
echo "Network Watcher (NetworkWatcherRG) is free and may be shared; it is left in place."
echo "Local files kept: $SSH_KEY, $KNOWN_HOSTS and $STATE_DIR (delete them manually if you wish)."
rm -f "$STATE_DIR/sas-url.txt"
