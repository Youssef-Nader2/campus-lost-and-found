#!/usr/bin/env bash
# Runs on the VM as root. Backs up PostgreSQL (pg_dump) and the photo directory
# to Blob Storage using the VM's managed identity (token from the Instance
# Metadata Service; no keys, no SAS, no secrets on disk). Traffic goes to the
# storage private endpoint. Then runs least-privilege negative tests.
#   backup-to-blob.sh <account> <backup-container> <other-container> <subscription-id> <resource-group>
set -Eeuo pipefail
ACCOUNT="$1"; CONTAINER="$2"; OTHER="$3"; SUBSCRIPTION="$4"; RG="$5"
STACK="/opt/campus-lf/azure-bonus/vm/stack.sh"
BLOB="https://$ACCOUNT.blob.core.windows.net"
API="x-ms-version: 2023-11-03"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

token() {
  curl -fsS -H Metadata:true --noproxy '*' \
    "http://169.254.169.254/metadata/identity/oauth2/token?api-version=2018-02-01&resource=$1" \
    | jq -r .access_token
}
status_of() { curl -s -o /dev/null -w '%{http_code}' --max-time 15 "$@"; }
check() {  # description expected actual
  if [[ "$3" == "$2" ]]; then echo "[PASS] $1 -> $3"; else echo "[FAIL] $1 -> got $3, expected $2"; FAILED=1; fi
}
FAILED=0

echo "== Storage DNS from the VM (private endpoint) =="
getent hosts "$ACCOUNT.blob.core.windows.net"

echo "== Managed identity token for Azure Storage =="
ST="$(token 'https%3A%2F%2Fstorage.azure.com%2F')"
[[ -n "$ST" && "$ST" != null ]] || { echo "No token: is the system-assigned identity enabled?" >&2; exit 1; }
echo "Token received (not printed)."

stamp="$(date -u +%Y%m%dT%H%M%SZ)"
echo "== Create backup set $stamp =="
# </dev/null: this script arrives on stdin (ssh ... bash -s), and "exec -T" would
# read the rest of it, ending the run here with exit 0 and nothing uploaded.
bash "$STACK" compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' </dev/null >"$WORK/campus-db.dump"
tar -C /datadisk -czf "$WORK/photos.tar.gz" photos
( cd "$WORK" && sha256sum campus-db.dump photos.tar.gz >SHA256SUMS )
ls -l "$WORK"

echo "== Upload to $CONTAINER/$stamp/ =="
for f in campus-db.dump photos.tar.gz SHA256SUMS; do
  code="$(status_of -X PUT -T "$WORK/$f" -H "Authorization: Bearer $ST" -H "$API" \
    -H "x-ms-blob-type: BlockBlob" "$BLOB/$CONTAINER/$stamp/$f")"
  check "PUT $CONTAINER/$stamp/$f" 201 "$code"
done

echo "== List what was uploaded =="
curl -fsS -H "Authorization: Bearer $ST" -H "$API" \
  "$BLOB/$CONTAINER?restype=container&comp=list&prefix=$stamp/" \
  | grep -oE '<Name>[^<]+</Name>|<Content-Length>[0-9]+</Content-Length>' | sed -E 's/<[^>]+>//g' | paste - -

echo "== Least-privilege negative tests (all must be denied) =="
check "List the '$OTHER' container (no role there)" 403 \
  "$(status_of -H "Authorization: Bearer $ST" -H "$API" "$BLOB/$OTHER?restype=container&comp=list")"
check "Write a blob into the '$OTHER' container (no role there)" 403 \
  "$(status_of -X PUT --data 'denied' -H "Authorization: Bearer $ST" -H "$API" \
     -H "x-ms-blob-type: BlockBlob" "$BLOB/$OTHER/should-not-exist.txt")"
MT="$(token 'https%3A%2F%2Fmanagement.azure.com%2F')"
check "Read the resource group through Azure Resource Manager (no management role)" 403 \
  "$(status_of -H "Authorization: Bearer $MT" "https://management.azure.com/subscriptions/$SUBSCRIPTION/resourceGroups/$RG?api-version=2021-04-01")"
app_ct="$(bash "$STACK" compose ps -q app)"
if docker exec "$app_ct" python -c "import urllib.request as u; u.urlopen(u.Request('http://169.254.169.254/metadata/instance?api-version=2021-02-01', headers={'Metadata': 'true'}), timeout=3)" >/dev/null 2>&1; then
  check "App container reaching the metadata service (token theft path)" blocked reachable
else
  check "App container reaching the metadata service (token theft path)" blocked blocked
fi
exit "$FAILED"
