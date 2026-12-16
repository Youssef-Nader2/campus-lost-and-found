#!/usr/bin/env bash
# Runs on the VM as root. Thin wrapper around Docker Compose for this deployment.
#   stack.sh up | start | stop | status | health | logs [n] | compose <args...>
set -Eeuo pipefail
APP_DIR="/opt/campus-lf"
cd "$APP_DIR"

compose() {
  docker compose --project-name campus-lf --env-file "$APP_DIR/.env" \
    -f compose.yaml -f azure-bonus/compose.azure.yaml "$@"
}

require_disk() {
  if ! mountpoint -q /datadisk || [[ ! -d /datadisk/postgres || ! -d /datadisk/photos ]]; then
    echo "Data disk is not mounted at /datadisk: refusing to start (fail closed)" >&2
    exit 3
  fi
}

health() {
  for _ in $(seq 1 30); do
    if curl -fsS http://127.0.0.1:8080/health; then echo; return 0; fi
    sleep 2
  done
  echo "Health check failed" >&2
  return 1
}

case "${1:-status}" in
  up) require_disk; compose build app; compose up --detach --wait; health ;;
  start) require_disk; compose up --detach --wait; health ;;
  stop) compose stop ;;
  status) compose ps ;;
  health) health ;;
  logs) compose logs --tail="${2:-50}" ;;
  compose) shift; compose "$@" ;;
  *) echo "usage: stack.sh up|start|stop|status|health|logs [n]|compose <args>" >&2; exit 2 ;;
esac
