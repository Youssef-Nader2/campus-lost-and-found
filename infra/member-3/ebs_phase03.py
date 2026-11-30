"""Fail-closed EBS device, fstab, and mount checks for Member 3 Phase 03.

The module does not format, mount, edit /etc/fstab, or call AWS. Pure helpers
are exercised with synthetic data; the CLI is intended as a guest startup guard
after an approved volume is provisioned and verified.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import posixpath
import re
import subprocess
import sys
from typing import Any, Iterable, Mapping, Sequence

DATA_MOUNTPOINT = "/srv/campus-lf/postgres"
DATA_FILESYSTEM = "xfs"
UUID_FILE = Path("/etc/campus-lf/postgres-data-volume.uuid")
EXPECTED_DATA_SIZE_BYTES = 8 * 1024**3
_UUID_RE = re.compile(r"\A[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\Z")
_EBS_SERIAL_RE = re.compile(r"\Avol-?[0-9a-fA-F]{8,}\Z")


class SafetyError(ValueError):
    """A generic safety gate failure with no resource values in its text."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _get(mapping: Mapping[str, Any], key: str, default: Any = None) -> Any:
    wanted = key.casefold()
    for actual, value in mapping.items():
        if isinstance(actual, str) and actual.casefold() == wanted:
            return value
    return default


def _has(mapping: Mapping[str, Any], key: str) -> bool:
    wanted = key.casefold()
    return any(isinstance(actual, str) and actual.casefold() == wanted for actual in mapping)


def _device_path(value: object) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    value = value.strip()
    if not value.startswith("/dev/"):
        value = "/dev/" + value
    return posixpath.normpath(value)


def normalize_ebs_volume_id(value: object) -> str | None:
    """Normalize AWS volume IDs and Linux NVMe serials for exact comparison."""
    if not isinstance(value, str):
        return None
    value = value.strip().lower()
    if not _EBS_SERIAL_RE.fullmatch(value):
        return None
    return "vol" + value[4:] if value.startswith("vol-") else value


def _flatten_devices(tree: object) -> tuple[dict[str, Mapping[str, Any]], dict[str, str | None], dict[str, set[str]]]:
    if isinstance(tree, dict):
        roots = _get(tree, "blockdevices")
    else:
        roots = tree
    if not isinstance(roots, list):
        raise SafetyError("BLOCK_DEVICE_INVENTORY_INVALID")

    devices: dict[str, Mapping[str, Any]] = {}
    parents: dict[str, str | None] = {}
    children_by_parent: dict[str, set[str]] = {}

    def visit(rows: object, inherited_parent: str | None = None) -> None:
        if not isinstance(rows, list):
            raise SafetyError("BLOCK_DEVICE_TREE_INVALID")
        for row in rows:
            if not isinstance(row, dict):
                raise SafetyError("BLOCK_DEVICE_TREE_INVALID")
            path = _device_path(_get(row, "path") or _get(row, "name"))
            if path is None or path in devices:
                raise SafetyError("BLOCK_DEVICE_PATH_AMBIGUOUS")
            parent = _device_path(_get(row, "pkname")) or inherited_parent
            devices[path] = row
            parents[path] = parent
            if parent:
                children_by_parent.setdefault(parent, set()).add(path)
            children = _get(row, "children", [])
            if children is not None:
                if not isinstance(children, list):
                    raise SafetyError("BLOCK_DEVICE_TREE_INVALID")
                if children:
                    children_by_parent.setdefault(path, set()).update(
                        candidate for item in children
                        if isinstance(item, dict)
                        and (candidate := _device_path(_get(item, "path") or _get(item, "name")))
                    )
                    visit(children, path)

    visit(roots)
    return devices, parents, children_by_parent


def _ancestors(path: str, parents: Mapping[str, str | None]) -> set[str]:
    result: set[str] = set()
    current: str | None = path
    while current and current not in result:
        result.add(current)
        current = parents.get(current)
    return result


def _descends_from(path: str, ancestor: str, parents: Mapping[str, str | None]) -> bool:
    return ancestor in _ancestors(path, parents)


def _mountpoints(row: Mapping[str, Any]) -> list[str]:
    values = _get(row, "mountpoints")
    if values is None:
        single = _get(row, "mountpoint")
        values = [single] if isinstance(single, str) else []
    if isinstance(values, str):
        values = [values]
    if not isinstance(values, list):
        raise SafetyError("MOUNT_INVENTORY_INVALID")
    return [item for item in values if isinstance(item, str) and item]


def select_blank_data_device(
    lsblk_tree: object,
    *,
    expected_volume_id: str,
    root_source: str,
    mounted_sources: Iterable[str] | None,
    wipefs_signatures: Mapping[str, Sequence[object]] | None,
    holders: Mapping[str, Sequence[object]] | None,
    expected_size_bytes: int = EXPECTED_DATA_SIZE_BYTES,
) -> str:
    """Return one exact, blank EBS disk or fail closed without naming it."""
    expected = normalize_ebs_volume_id(expected_volume_id)
    if expected is None:
        raise SafetyError("EXPECTED_VOLUME_ID_INVALID")
    if mounted_sources is None or wipefs_signatures is None or holders is None:
        raise SafetyError("DEVICE_SAFETY_INVENTORY_INCOMPLETE")

    devices, parents, children = _flatten_devices(lsblk_tree)
    root_path = _device_path(root_source)
    root_nodes = {
        path for path, row in devices.items()
        if path == root_path or "/" in _mountpoints(row)
    }
    if len(root_nodes) != 1:
        raise SafetyError("ROOT_DEVICE_UNRESOLVED")
    root_node = next(iter(root_nodes))
    root_ancestors = _ancestors(root_node, parents)
    root_top = next((item for item in root_ancestors if parents.get(item) is None), None)
    if root_top is None:
        raise SafetyError("ROOT_DEVICE_UNRESOLVED")

    mounted = {_device_path(item) for item in mounted_sources if isinstance(item, str)}
    mounted.discard(None)
    mounted_closure: set[str] = set()
    for path in mounted:
        if path in devices:
            mounted_closure.update(_ancestors(path, parents))
            mounted_closure.update(
                node for node in devices if _descends_from(node, path, parents)
            )

    signatures = {_device_path(key): value for key, value in wipefs_signatures.items()}
    holder_map = {_device_path(key): value for key, value in holders.items()}
    matches = [
        path for path, row in devices.items()
        if normalize_ebs_volume_id(_get(row, "serial")) == expected
    ]
    if len(matches) != 1:
        raise SafetyError("EXPECTED_VOLUME_DEVICE_NOT_UNIQUE")
    path = matches[0]
    row = devices[path]

    if path in root_ancestors or _descends_from(path, root_top, parents):
        raise SafetyError("ROOT_DEVICE_EXCLUDED")
    if _get(row, "type") != "disk":
        raise SafetyError("TARGET_NOT_WHOLE_DISK")
    if children.get(path):
        raise SafetyError("TARGET_HAS_CHILD_DEVICES")
    if path in mounted_closure or _mountpoints(row):
        raise SafetyError("TARGET_IS_MOUNTED")
    if not _has(row, "mountpoints") and not _has(row, "mountpoint"):
        raise SafetyError("MOUNT_INVENTORY_INCOMPLETE")

    size = _get(row, "size")
    try:
        observed_size = int(size)
    except (TypeError, ValueError):
        raise SafetyError("TARGET_SIZE_UNAVAILABLE") from None
    if observed_size != expected_size_bytes:
        raise SafetyError("TARGET_SIZE_MISMATCH")
    read_only = _get(row, "ro")
    if read_only not in (False, 0, "0"):
        raise SafetyError("TARGET_READ_ONLY_OR_UNKNOWN")

    for field in ("uuid", "fstype", "label", "partuuid", "pttype", "parttype"):
        value = _get(row, field)
        if value not in (None, ""):
            raise SafetyError("TARGET_HAS_EXISTING_SIGNATURE")
    if path not in signatures or signatures[path] is None:
        raise SafetyError("WIPEFS_INVENTORY_INCOMPLETE")
    if len(signatures[path]) != 0:
        raise SafetyError("TARGET_HAS_EXISTING_SIGNATURE")
    if path not in holder_map or holder_map[path] is None:
        raise SafetyError("HOLDER_INVENTORY_INCOMPLETE")
    if len(holder_map[path]) != 0:
        raise SafetyError("TARGET_HAS_HOLDERS")
    return path


def valid_filesystem_uuid(value: object) -> bool:
    return isinstance(value, str) and bool(_UUID_RE.fullmatch(value.strip()))


def fstab_entry(filesystem_uuid: str) -> str:
    if not valid_filesystem_uuid(filesystem_uuid):
        raise SafetyError("FILESYSTEM_UUID_INVALID")
    return f"UUID={filesystem_uuid.lower()} {DATA_MOUNTPOINT} {DATA_FILESYSTEM} defaults,nofail 0 2"


def ensure_fstab_entry(existing: str, filesystem_uuid: str) -> tuple[str, bool]:
    """Append one canonical entry; preserve identical entries and reject conflicts."""
    desired = fstab_entry(filesystem_uuid)
    fields = desired.split()
    desired_source, desired_mount = fields[0], fields[1]
    conflicts: list[str] = []
    for line in existing.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split()
        if len(parts) < 4:
            raise SafetyError("FSTAB_ACTIVE_ENTRY_MALFORMED")
        if parts[0] == desired_source or parts[1] == desired_mount:
            conflicts.append(stripped)
    if not conflicts:
        updated = existing + ("" if not existing or existing.endswith("\n") else "\n") + desired + "\n"
        return updated, True
    if conflicts == [desired]:
        return existing, False
    raise SafetyError("FSTAB_ENTRY_CONFLICT")


def mount_guard_result(
    *,
    expected_uuid: str,
    expected_mountpoint: str,
    actual_target: str | None,
    actual_uuid: str | None,
    actual_fstype: str | None,
    directory_exists: bool,
    is_mountpoint: bool,
) -> dict[str, str]:
    """Return a value-free PASS/BLOCKED decision for the startup guard."""
    if not valid_filesystem_uuid(expected_uuid):
        return {"status": "BLOCKED", "reason": "expected_uuid_invalid"}
    if not directory_exists:
        return {"status": "BLOCKED", "reason": "mount_directory_missing"}
    if not is_mountpoint or actual_target != expected_mountpoint:
        return {"status": "BLOCKED", "reason": "expected_mount_not_active"}
    if not isinstance(actual_uuid, str) or actual_uuid.casefold() != expected_uuid.casefold():
        return {"status": "BLOCKED", "reason": "mounted_volume_uuid_mismatch"}
    if actual_fstype != DATA_FILESYSTEM:
        return {"status": "BLOCKED", "reason": "filesystem_type_mismatch"}
    return {"status": "PASS", "reason": "expected_data_mount_verified"}


def _findmnt_row(document: object) -> dict[str, Any] | None:
    rows = _get(document, "filesystems") if isinstance(document, dict) else None
    if not isinstance(rows, list):
        return None
    stack = list(rows)
    found: list[dict[str, Any]] = []
    while stack:
        row = stack.pop()
        if not isinstance(row, dict):
            continue
        if _get(row, "target") == DATA_MOUNTPOINT:
            found.append(row)
        children = _get(row, "children") or []
        if isinstance(children, list):
            stack.extend(children)
    return found[0] if len(found) == 1 else None


def guard_main(
    expected_uuid_file: Path = UUID_FILE,
    *,
    runner=subprocess.run,
) -> int:
    """Guest startup guard. Its output never includes device or UUID values."""
    try:
        path = Path(expected_uuid_file)
        if path.is_symlink() or not path.is_file():
            raise SafetyError("EXPECTED_UUID_FILE_UNAVAILABLE")
        if os.name == "posix":
            stat = path.stat()
            if stat.st_uid != 0 or stat.st_mode & 0o022:
                raise SafetyError("EXPECTED_UUID_FILE_PERMISSIONS_UNSAFE")
        lines = [line.strip() for line in path.read_text(encoding="ascii").splitlines() if line.strip()]
        if len(lines) != 1 or not valid_filesystem_uuid(lines[0]):
            raise SafetyError("FILESYSTEM_UUID_INVALID")
        expected_uuid = lines[0]
    except (OSError, UnicodeError, SafetyError) as exc:
        code = exc.code if isinstance(exc, SafetyError) else "EXPECTED_UUID_FILE_UNAVAILABLE"
        print(f"BLOCKED: {code}", file=sys.stderr)
        return 2

    try:
        directory_exists = Path(DATA_MOUNTPOINT).is_dir()
        if not directory_exists:
            print("BLOCKED: mount_directory_missing", file=sys.stderr)
            return 3
        mounted = runner(
            ["mountpoint", "-q", DATA_MOUNTPOINT],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if mounted.returncode != 0:
            print("BLOCKED: expected_mount_not_active", file=sys.stderr)
            return 4
        result = runner(
            ["findmnt", "--json", "--target", DATA_MOUNTPOINT, "--output", "TARGET,UUID,FSTYPE"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if result.returncode != 0:
            print("BLOCKED: mount_inspection_failed", file=sys.stderr)
            return 5
        row = _findmnt_row(json.loads(result.stdout))
        actual = row or {}
        decision = mount_guard_result(
            expected_uuid=expected_uuid,
            expected_mountpoint=DATA_MOUNTPOINT,
            actual_target=_get(actual, "target"),
            actual_uuid=_get(actual, "uuid"),
            actual_fstype=_get(actual, "fstype"),
            directory_exists=directory_exists,
            is_mountpoint=mounted.returncode == 0,
        )
        if decision["status"] != "PASS":
            print(f"BLOCKED: {decision['reason']}", file=sys.stderr)
            return 6
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError, SafetyError):
        print("BLOCKED: mount_inspection_failed", file=sys.stderr)
        return 7

    print("PASS: expected EBS data mount verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(guard_main())
