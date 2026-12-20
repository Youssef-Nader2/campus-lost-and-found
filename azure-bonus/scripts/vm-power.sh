#!/usr/bin/env bash
# Save money between work sessions.
#   ./vm-power.sh stop     deallocate the VM (compute billing stops; disks, IP still billed)
#   ./vm-power.sh start    start it again; the app containers restart automatically
#   ./vm-power.sh status
source "$(dirname "$0")/lib.sh"
require_login

case "${1:-status}" in
  stop)  run az vm deallocate -g "$RG" -n "$VM" ;;
  start)
    run az vm start -g "$RG" -n "$VM"
    for _ in $(seq 1 30); do ssh_vm true 2>/dev/null && break; sleep 5; done
    run ssh_vm "sudo bash $REMOTE_DIR/azure-bonus/vm/stack.sh health"
    echo "App: http://$(vm_fqdn):$APP_PORT/"
    ;;
  status) ;;
  *) die "usage: $0 start|stop|status" ;;
esac
run az vm show -g "$RG" -n "$VM" -d --query "{vm:name, power:powerState}" -o table
