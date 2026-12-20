#!/usr/bin/env bash
# Runs on the VM as root. Formats the Azure data disk at the given LUN only if it
# is blank, mounts it at /datadisk by filesystem UUID, and prepares the
# application directories. A disk restored from a snapshot already carries the
# "campusdata" filesystem (and the same UUID), so it is mounted, never formatted.
set -Eeuo pipefail
LUN="${1:-0}"
LABEL="campusdata"
MOUNT="/datadisk"

device=""
for _ in $(seq 1 30); do
  for link in "/dev/disk/azure/data/by-lun/$LUN" "/dev/disk/azure/scsi1/lun$LUN"; do
    if [[ -e "$link" ]]; then device="$(readlink -f "$link")"; break 2; fi
  done
  udevadm settle || true
  sleep 2
done
[[ -b "$device" ]] || { echo "No data disk found at LUN $LUN" >&2; exit 1; }

root_disk="/dev/$(lsblk -no PKNAME "$(findmnt -no SOURCE /)" 2>/dev/null | head -n1 || true)"
[[ "$device" != "$root_disk" ]] || { echo "Refusing: $device is the OS disk" >&2; exit 1; }
echo "Data disk at LUN $LUN is $device"

label="$(blkid -o value -s LABEL "$device" 2>/dev/null || true)"
if [[ "$label" == "$LABEL" ]]; then
  echo "Existing $LABEL filesystem found: mounting it without formatting"
elif [[ -n "$(blkid -p -o value -s TYPE "$device" 2>/dev/null || true)" || -n "$(lsblk -no NAME "$device" | tail -n +2)" ]]; then
  echo "Refusing: $device has data that is not ours (no $LABEL label)" >&2
  exit 1
else
  echo "Blank disk: creating ext4 filesystem labelled $LABEL"
  mkfs.ext4 -q -L "$LABEL" "$device"
fi

uuid="$(blkid -o value -s UUID "$device")"
cp /etc/fstab "/etc/fstab.bak.$(date +%s)"
grep -v "[[:space:]]${MOUNT}[[:space:]]" /etc/fstab >/etc/fstab.new || true
# nofail: the VM still boots if the disk is detached; the app then refuses to start
# because its bind-mount sources do not exist (fail closed, no writes to the OS disk).
echo "UUID=$uuid $MOUNT ext4 defaults,nofail,x-systemd.device-timeout=10s 0 2" >>/etc/fstab.new
mv /etc/fstab.new /etc/fstab
systemctl daemon-reload

if ! mountpoint -q "$MOUNT"; then
  mkdir -p "$MOUNT"
  chattr +i "$MOUNT" 2>/dev/null || true   # nothing can write into the empty mount point
  mount "$MOUNT"
fi
mountpoint -q "$MOUNT" || { echo "Mount failed" >&2; exit 1; }

# PostgreSQL runs as uid 999, the app as uid 10001 (see Dockerfile).
install -d -o 999 -g 999 -m 0700 "$MOUNT/postgres"
install -d -o 10001 -g 10001 -m 0750 "$MOUNT/photos"

echo
lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,MOUNTPOINTS "$device"
df -h "$MOUNT"
grep "$MOUNT" /etc/fstab
