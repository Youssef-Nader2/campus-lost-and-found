#!/usr/bin/env bash
# Shared settings and helpers for the Azure bonus scripts. Sourced, not executed.
# Works in Git Bash on Windows and in Azure Cloud Shell (bash).
set -Eeuo pipefail

# Git Bash rewrites arguments that start with "/" (for example /subscriptions/...)
# into Windows paths. Azure resource IDs must reach az unchanged.
export MSYS_NO_PATHCONV=1
export MSYS2_ARG_CONV_EXCL='*'
export AZURE_CORE_NO_COLOR=1

BONUS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO_DIR="$(cd "$BONUS_DIR/.." && pwd)"
STATE_DIR="$BONUS_DIR/.state"
STATE_FILE="$STATE_DIR/state.env"
LOG_FILE="$STATE_DIR/commands.log"
mkdir -p "$STATE_DIR"
chmod 700 "$STATE_DIR" 2>/dev/null || true

if [[ ! -f "$BONUS_DIR/config.env" ]]; then
  echo "Missing azure-bonus/config.env. Run: cp azure-bonus/config.example.env azure-bonus/config.env" >&2
  exit 1
fi
# Strip Windows line endings in case config.env was edited with Notepad.
# shellcheck disable=SC1090
source <(tr -d '\r' <"$BONUS_DIR/config.env")
# shellcheck disable=SC1090
[[ -f "$STATE_FILE" ]] && source "$STATE_FILE"

: "${PREFIX:=campuslf}" "${LOCATION:=uaenorth}" "${VM_SIZE:=Standard_B2als_v2}"
: "${VM_IMAGE:=Canonical:ubuntu-24_04-lts:server:latest}" "${ADMIN_USERNAME:=azureuser}"
: "${APP_ACCESS:=admin}" "${VNET_CIDR:=10.20.0.0/16}"
: "${PUBLIC_SUBNET_CIDR:=10.20.1.0/24}" "${PRIVATE_SUBNET_CIDR:=10.20.2.0/24}"
: "${DATA_DISK_SIZE_GB:=8}" "${DISK_SKU:=StandardSSD_LRS}" "${AUTO_SHUTDOWN_UTC:=2000}"
: "${SSH_KEY:=$HOME/.ssh/campus_lf_azure}"

[[ "$PREFIX" =~ ^[a-z][a-z0-9]{2,11}$ ]] || { echo "PREFIX must be 3-12 lowercase letters/digits" >&2; exit 1; }

# Resource names (one resource group holds everything, so cleanup is one command).
RG="rg-${PREFIX}-azure-bonus"
VNET="vnet-${PREFIX}"
SUBNET_PUBLIC="snet-public"
SUBNET_PRIVATE="snet-private"
NSG_PUBLIC="nsg-${PREFIX}-public"
NSG_PRIVATE="nsg-${PREFIX}-private"
PIP="pip-${PREFIX}-vm"
VM="vm-${PREFIX}-app"
OS_DISK="osdisk-${PREFIX}-app"
DATA_DISK="disk-${PREFIX}-data"
: "${DATA_DISK_ACTIVE:=$DATA_DISK}"   # changes after a snapshot restore
CONTAINER_UPLOADS="uploads"
CONTAINER_BACKUPS="backups"
PRIVATE_DNS_ZONE="privatelink.blob.core.windows.net"
REMOTE_DIR="/opt/campus-lf"
APP_PORT=8080
KNOWN_HOSTS="$HOME/.ssh/campus_lf_azure_known_hosts"
TAGS=(project=campus-lost-and-found course=CSE363 purpose=azure-bonus data=synthetic)

log()  { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
ok()   { printf '\033[1;32m[ OK ]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[WARN]\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31m[FAIL]\033[0m %s\n' "$*" >&2; exit 1; }

# Print a command, append it to the local command log, then run it.
run() {
  local line
  line="$(printf '%q ' "$@")"
  printf '\033[0;33m$ %s\033[0m\n' "$line"
  printf '%s  %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$line" >>"$LOG_FILE"
  "$@"
}

# az with tab-separated output and Windows carriage returns removed.
azv() { az "$@" -o tsv | tr -d '\r'; }

# True when an az "show" command finds the resource.
exists() { az "$@" -o none >/dev/null 2>&1; }

# Azure CLI on Windows is a native program: give it Windows paths for files.
native_path() {
  if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else printf '%s' "$1"; fi
}

# curl on Windows is native too: with the path setting above, "-o /dev/null"
# fails with exit code 23 and stops the script.
NULL_FILE="$(native_path /dev/null)"

save_state() {
  local key=$1 value=$2 tmp
  tmp="$(mktemp)"
  [[ -f "$STATE_FILE" ]] && grep -v "^${key}=" "$STATE_FILE" >"$tmp" || true
  printf '%s=%q\n' "$key" "$value" >>"$tmp"
  mv "$tmp" "$STATE_FILE"
  chmod 600 "$STATE_FILE" 2>/dev/null || true
  printf -v "$key" '%s' "$value"
}

require_state() {
  local key
  for key in "$@"; do
    [[ -n "${!key:-}" ]] || die "State value $key is missing. Run the earlier numbered scripts first."
  done
}

require_login() {
  az account show -o none 2>/dev/null || die "Not signed in. Run: az login"
}

vm_ip() { azv network public-ip show -g "$RG" -n "$PIP" --query ipAddress; }
vm_fqdn() { azv network public-ip show -g "$RG" -n "$PIP" --query dnsSettings.fqdn; }

ssh_vm() {
  [[ -n "${VM_IP:-}" ]] || VM_IP="$(vm_ip)"
  ssh -i "$SSH_KEY" -o IdentitiesOnly=yes -o BatchMode=yes \
    -o StrictHostKeyChecking=yes -o "UserKnownHostsFile=$KNOWN_HOSTS" \
    -o ConnectTimeout=15 "$ADMIN_USERNAME@$VM_IP" "$@"
}

# Run a local script on the VM as root, removing any Windows line endings first.
ssh_vm_script() {
  local script=$1
  shift
  tr -d '\r' <"$script" | ssh_vm "sudo bash -s -- $(printf '%q ' "$@")"
}

# Ask the user to type an exact word before a destructive step.
confirm_word() {
  local word=$1 prompt=$2 answer
  read -r -p "$prompt Type $word to continue: " answer
  [[ "$answer" == "$word" ]] || die "Cancelled."
}
