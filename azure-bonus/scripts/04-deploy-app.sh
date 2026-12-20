#!/usr/bin/env bash
# Copy the main project's source to the VM over SSH, build the Docker image there
# and start the stack (FastAPI app + PostgreSQL) with data on the managed disk.
source "$(dirname "$0")/lib.sh"
require_login
require_state VM_IP VM_FQDN

ORIGIN="http://${VM_FQDN}:${APP_PORT}"

log "Copy the application source to $REMOTE_DIR on the VM"
run ssh_vm "sudo install -d -o $ADMIN_USERNAME -g $ADMIN_USERNAME -m 0755 $REMOTE_DIR"
# Only what the image build and Compose need; no .env, no local data, no Git history.
tar --exclude='__pycache__' --exclude='*.pyc' -C "$REPO_DIR" -cf - \
    Dockerfile .dockerignore requirements.lock compose.yaml alembic.ini app migrations \
    azure-bonus/compose.azure.yaml azure-bonus/vm \
  | ssh_vm "tar -xf - -C $REMOTE_DIR && find $REMOTE_DIR -type f \( -name '*.sh' -o -name '*.py' -o -name '*.yaml' -o -name '*.ini' -o -name '*.lock' -o -name '*.mako' -o -name Dockerfile \) -exec sed -i 's/\r\$//' {} +"
# (Windows checkouts use CRLF line endings; the Linux build and shell scripts need LF.)
ok "Source copied"

log "Build the image and start the stack on the VM (first build takes a few minutes)"
run ssh_vm "sudo bash $REMOTE_DIR/azure-bonus/vm/deploy-app.sh $ORIGIN"

log "Check the app from this computer through the NSG"
for _ in $(seq 1 10); do
  if curl -fsS --max-time 5 "$ORIGIN/health"; then echo; break; fi
  sleep 3
done
curl -fsS --max-time 5 -o "$NULL_FILE" -w "Home page HTTP %{http_code}\n" "$ORIGIN/"

log "Open the app in your browser: $ORIGIN/"
echo "Use this host name, not the bare IP: the app checks the Host header against PUBLIC_ORIGIN."
log "Next: ./azure-bonus/scripts/05-storage-account.sh"
