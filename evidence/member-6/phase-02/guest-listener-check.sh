#!/usr/bin/env bash
# Read-only M6 guest inspection. Run over strict SSH through the existing
# trusted host-key alias. Output is intentionally limited to booleans/counts.
set -uo pipefail

compose=$(systemctl is-active campus-lf-compose.service 2>/dev/null || true)
nginx=$(systemctl is-active nginx 2>/dev/null || true)
admin=$(systemctl is-active campus-lf-admin.service 2>/dev/null || true)

app_count=$(docker ps -q --filter label=com.docker.compose.service=app 2>/dev/null | wc -l | tr -d ' ')
db_count=$(docker ps -q --filter label=com.docker.compose.service=db 2>/dev/null | wc -l | tr -d ' ')
app_ports=$(docker ps --filter label=com.docker.compose.service=app --format '{{.Ports}}' 2>/dev/null | tr -d ' ')
db_ports=$(docker ps --filter label=com.docker.compose.service=db --format '{{.Ports}}' 2>/dev/null | tr -d ' ')
listeners=$(ss -ltnH 2>/dev/null || true)

admin_loopback=$(printf '%s\n' "$listeners" | awk '$4 == "127.0.0.1:8001" {found=1} END {print found+0}')
admin_wildcard=$(printf '%s\n' "$listeners" | awk '$4 == "0.0.0.0:8001" || $4 == "[::]:8001" || $4 == "*:8001" {found=1} END {print found+0}')
db_listener=$(printf '%s\n' "$listeners" | awk '$4 ~ /(^|:)5432$/ {found=1} END {print found+0}')
local_health=$(curl --silent --output /dev/null --write-out '%{http_code}' --max-time 5 http://127.0.0.1:8080/health 2>/dev/null || true)
app_loopback=$(printf '%s' "$app_ports" | grep -Fq '127.0.0.1:8000->8000/tcp' && echo 1 || echo 0)
db_published=$(printf '%s' "$db_ports" | grep -Eq '(:5432->|5432/tcp)' && echo 1 || echo 0)

printf 'GUEST compose=%s nginx=%s admin=%s appCount=%s dbCount=%s appLoopback=%s adminLoopback=%s adminWildcard=%s dbListener=%s dbPublished=%s health=%s\n' \
  "$compose" "$nginx" "$admin" "$app_count" "$db_count" "$app_loopback" \
  "$admin_loopback" "$admin_wildcard" "$db_listener" "$db_published" "$local_health"
