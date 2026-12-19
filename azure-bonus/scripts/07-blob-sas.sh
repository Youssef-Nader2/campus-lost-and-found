#!/usr/bin/env bash
# Upload, list and download files in Blob Storage, then issue a short-lived,
# read-only, HTTPS-only user-delegation SAS and prove what it can and cannot do.
#   ./07-blob-sas.sh          upload / download / SAS tests
#   ./07-blob-sas.sh revoke   revoke all user-delegation keys (kills every SAS) and re-test
source "$(dirname "$0")/lib.sh"
require_login
require_state STORAGE_ACCOUNT

BLOB_URL="https://${STORAGE_ACCOUNT}.blob.core.windows.net"
SAS_FILE="$STATE_DIR/sas-url.txt"
redact() { sed -E 's/sig=[^&]+/sig=REDACTED/'; }
code() { curl -s -o "$NULL_FILE" -w '%{http_code}' --max-time 15 "$@"; }

if [[ "${1:-}" == "revoke" ]]; then
  [[ -f "$SAS_FILE" ]] || die "No SAS issued yet"
  SAS_URL="$(cat "$SAS_FILE")"
  echo "Before revoke: HTTP $(code "$SAS_URL")"
  log "Revoke all user delegation keys of $STORAGE_ACCOUNT"
  run az storage account revoke-delegation-keys -g "$RG" -n "$STORAGE_ACCOUNT" -o none
  for _ in $(seq 1 12); do
    status="$(code "$SAS_URL")"
    [[ "$status" == "403" ]] && break
    sleep 10
  done
  echo "After revoke:  HTTP $status (403 = the SAS no longer works)"
  rm -f "$SAS_FILE"
  exit 0
fi

WORK="$STATE_DIR/blob-demo"
mkdir -p "$WORK/download"
cat >"$WORK/lost-item-report.txt" <<EOF
Campus Lost & Found - synthetic sample for the Azure Blob demo
Item: Blue water bottle (synthetic)
Found at: Library, 2nd floor (synthetic)
Created: $(date -u +%Y-%m-%dT%H:%M:%SZ)
EOF
cp "$REPO_DIR/app/static/favicon.svg" "$WORK/campus-logo.svg"

log "Upload two files to the $CONTAINER_UPLOADS container (Entra ID auth, no keys)"
for f in lost-item-report.txt campus-logo.svg; do
  run az storage blob upload --account-name "$STORAGE_ACCOUNT" -c "$CONTAINER_UPLOADS" \
    -n "samples/$f" -f "$(native_path "$WORK/$f")" --auth-mode login --overwrite -o none
done

log "List the container"
run az storage blob list --account-name "$STORAGE_ACCOUNT" -c "$CONTAINER_UPLOADS" --auth-mode login \
  --query "[].{name:name, bytes:properties.contentLength, type:properties.contentSettings.contentType, tier:properties.blobTier}" -o table

log "Download and verify integrity"
run az storage blob download --account-name "$STORAGE_ACCOUNT" -c "$CONTAINER_UPLOADS" \
  -n samples/lost-item-report.txt -f "$(native_path "$WORK/download/lost-item-report.txt")" \
  --auth-mode login --overwrite -o none
a="$(sha256sum "$WORK/lost-item-report.txt" | cut -d' ' -f1)"
b="$(sha256sum "$WORK/download/lost-item-report.txt" | cut -d' ' -f1)"
[[ "$a" == "$b" ]] && ok "SHA-256 matches after round trip: $a" || die "Checksum mismatch"

log "Issue a user-delegation SAS: read-only, HTTPS-only, valid 60 minutes, one blob"
expiry="$(date -u -d '+60 minutes' '+%Y-%m-%dT%H:%MZ')"
SAS_URL="$(az storage blob generate-sas --account-name "$STORAGE_ACCOUNT" -c "$CONTAINER_UPLOADS" \
  -n samples/lost-item-report.txt --permissions r --expiry "$expiry" --https-only \
  --as-user --auth-mode login --full-uri -o tsv | tr -d '\r')"
printf '%s  az storage blob generate-sas ... --permissions r --expiry %s --https-only --as-user --auth-mode login\n' \
  "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$expiry" >>"$LOG_FILE"
( umask 077; printf '%s\n' "$SAS_URL" >"$SAS_FILE" )
echo "SAS URL (signature hidden): $(printf '%s' "$SAS_URL" | redact)"
echo "Full URL saved to: $SAS_FILE   (open it in a browser for the screenshot)"

log "What the SAS allows and denies"
plain="$BLOB_URL/$CONTAINER_UPLOADS/samples/lost-item-report.txt"
for _ in $(seq 1 6); do
  read_code="$(code "$SAS_URL")"
  [[ "$read_code" == "200" ]] && break
  sleep 10   # a new delegation key can take a few seconds to become valid
done
printf '%-55s HTTP %s\n' "GET with SAS (read allowed)" "$read_code"
printf '%-55s HTTP %s\n' "GET without SAS (anonymous access disabled)" "$(code "$plain")"
printf '%-55s HTTP %s\n' "PUT with the same SAS (write not granted)" \
  "$(code -X PUT -H 'x-ms-blob-type: BlockBlob' --data 'tamper' "$SAS_URL")"
printf '%-55s HTTP %s\n' "GET other blob with this SAS (scoped to one blob)" \
  "$(code "${plain%/*}/campus-logo.svg?${SAS_URL#*\?}")"
printf '%-55s HTTP %s\n' "GET over plain HTTP (HTTPS-only)" "$(code "${SAS_URL/https:/http:}")"
echo
echo "Content fetched with the SAS:"
curl -fsS "$SAS_URL"
log "Done. After the browser screenshot, run: ./azure-bonus/scripts/07-blob-sas.sh revoke"
