"""Fail-closed host entry point for the AWS Compose overlay."""

from __future__ import annotations

import os
import stat
import subprocess
import sys
from pathlib import Path
from typing import Callable, Sequence

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EBS_MOUNT = Path("/srv/campus-lf/postgres")
POSTGRES_DATA_ROOT = EBS_MOUNT / "postgres"
EBS_GUARD = "/usr/local/sbin/campus-lf-ebs-guard.py"
POSTGRES_UID = 999
POSTGRES_GID = 999
PROJECT_NAME = "campus-lf"


def prepare_postgres_data_root() -> None:
    """Create only an empty child directory on the verified EBS mount."""
    if not EBS_MOUNT.is_dir() or EBS_MOUNT.is_symlink() or not os.path.ismount(EBS_MOUNT):
        raise RuntimeError("expected EBS mount is not present")
    if POSTGRES_DATA_ROOT.parent != EBS_MOUNT or POSTGRES_DATA_ROOT.is_symlink():
        raise RuntimeError("PostgreSQL data path is unsafe")

    if not POSTGRES_DATA_ROOT.exists():
        POSTGRES_DATA_ROOT.mkdir(mode=0o700)
        try:
            os.chown(POSTGRES_DATA_ROOT, POSTGRES_UID, POSTGRES_GID)
            os.chmod(POSTGRES_DATA_ROOT, 0o700)
        except OSError:
            try:
                POSTGRES_DATA_ROOT.rmdir()
            except OSError:
                pass
            raise RuntimeError("PostgreSQL data directory preparation failed") from None

    info = POSTGRES_DATA_ROOT.stat(follow_symlinks=False)
    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != POSTGRES_UID
        or info.st_gid != POSTGRES_GID
        or stat.S_IMODE(info.st_mode) != 0o700
    ):
        raise RuntimeError("PostgreSQL data directory ownership or mode is unexpected")


def _run(command: Sequence[str], *, root: Path, runner: Callable) -> int:
    result = runner(
        list(command),
        cwd=str(root),
        check=False,
        capture_output=True,
        text=True,
    )
    return int(result.returncode)


def start(
    *,
    root: Path = PROJECT_ROOT,
    guard: str = EBS_GUARD,
    runner: Callable = subprocess.run,
    prepare: Callable = prepare_postgres_data_root,
) -> int:
    """Run the M3 guard before any host data-directory or Docker operation."""
    try:
        if _run([guard], root=root, runner=runner) != 0:
            print("BLOCKED: M3 EBS mount guard failed; Compose was not started.", file=sys.stderr)
            return 1
    except OSError:
        print("BLOCKED: M3 EBS mount guard could not run; Compose was not started.", file=sys.stderr)
        return 1

    try:
        prepare()
    except (OSError, RuntimeError):
        print("BLOCKED: EBS-backed PostgreSQL directory is not ready; Compose was not started.", file=sys.stderr)
        return 1

    command = [
        "docker", "compose", "--project-name", PROJECT_NAME,
        "--file", "compose.yaml", "--file", "compose.aws.yaml",
        "up", "--detach", "--build", "--wait",
    ]
    try:
        if _run(command, root=root, runner=runner) != 0:
            print("FAILED: AWS Compose startup did not complete successfully.", file=sys.stderr)
            return 1
    except OSError:
        print("FAILED: Docker Compose could not be started.", file=sys.stderr)
        return 1

    print("PASS: M3 EBS guard passed and AWS Compose is healthy.")
    return 0


if __name__ == "__main__":
    raise SystemExit(start())
