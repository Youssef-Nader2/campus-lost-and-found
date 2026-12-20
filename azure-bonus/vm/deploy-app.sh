#!/usr/bin/env bash
# Runs on the VM as root. Creates the private runtime .env (once), then builds
# and starts the Docker Compose stack. Secrets are generated here and never
# leave the VM.
set -Eeuo pipefail
PUBLIC_ORIGIN="${1:?usage: deploy-app.sh http://<vm-fqdn>:8080}"
APP_DIR="/opt/campus-lf"
ENV_FILE="$APP_DIR/.env"

[[ "$PUBLIC_ORIGIN" =~ ^http://[a-z0-9.-]+:8080$ ]] || { echo "Unexpected origin: $PUBLIC_ORIGIN" >&2; exit 1; }

if [[ ! -f "$ENV_FILE" ]]; then
  echo "Creating $ENV_FILE with newly generated secrets"
  (
    umask 077
    {
      echo "POSTGRES_DB=campus"
      echo "POSTGRES_USER=campus"
      echo "POSTGRES_PASSWORD=$(openssl rand -hex 32)"
      echo "CSRF_SECRET=$(openssl rand -hex 32)"
      echo "PUBLIC_ORIGIN=$PUBLIC_ORIGIN"
      echo "APP_IMAGE_TAG=azure"
    } >"$ENV_FILE"
  )
else
  echo "Keeping the existing $ENV_FILE (the database was initialised with its password)"
  sed -i "s|^PUBLIC_ORIGIN=.*|PUBLIC_ORIGIN=$PUBLIC_ORIGIN|" "$ENV_FILE"
fi
chown root:root "$ENV_FILE"
chmod 600 "$ENV_FILE"

bash "$APP_DIR/azure-bonus/vm/stack.sh" up
bash "$APP_DIR/azure-bonus/vm/stack.sh" status
echo
echo "Listening sockets (8080 public through the NSG; 5432 is not published):"
ss -ltnp | grep -E ':(8080|5432|8001)\b' || true
