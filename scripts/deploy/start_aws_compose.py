"""Fail-closed host entry point for the AWS Compose overlay."""

from __future__ import annotations

import os
import shlex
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
IMDS_ADDRESS = "169.254.169.254/32"
IMDS_CHAIN = "CAMPUS-LF-IMDS"
APP_EGRESS_IP = "172.30.240.10/32"

IMDS_RULES = [
    ["-A", IMDS_CHAIN, "-s", APP_EGRESS_IP, "-d", IMDS_ADDRESS, "-j", "ACCEPT"],
    ["-A", IMDS_CHAIN, "-i", "docker0", "-d", IMDS_ADDRESS, "-j", "DROP"],
    ["-A", IMDS_CHAIN, "-i", "br+", "-d", IMDS_ADDRESS, "-j", "DROP"],
    ["-A", IMDS_CHAIN, "-d", IMDS_ADDRESS, "-j", "DROP"],
]
IMDS_JUMP = ["-A", "DOCKER-USER", "-d", IMDS_ADDRESS, "-j", IMDS_CHAIN]


def _iptables(command: Sequence[str], runner: Callable) -> tuple[int | None, str]:
    try:
        result = runner(
            ["iptables", *command],
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError:
        return None, ""
    return int(result.returncode), str(result.stdout or "")


def _normalize_iptables_rule(tokens: list[str]) -> list[str]:
    """Compare rules independent of iptables' match-option print order."""
    if len(tokens) < 4 or tokens[0] != "-A":
        return tokens
    match_tokens = tokens[2:-2]
    if len(match_tokens) % 2:
        return tokens
    matches = list(zip(match_tokens[::2], match_tokens[1::2]))
    normalized_matches = [token for pair in sorted(matches) for token in pair]
    return [*tokens[:2], *normalized_matches, *tokens[-2:]]


def ensure_metadata_firewall(*, runner: Callable = subprocess.run) -> bool:
    """Allow IMDS only from the static app IP; block all Docker bridges."""
    docker_user_status, docker_user_output = _iptables(["-S", "DOCKER-USER"], runner)
    if docker_user_status != 0:
        return False

    chain_status, chain_output = _iptables(["-S", IMDS_CHAIN], runner)
    if chain_status != 0:
        created, _ = _iptables(["-N", IMDS_CHAIN], runner)
        if created != 0:
            return False
        existing_rules: list[list[str]] = []
    else:
        try:
            existing_rules = [
                _normalize_iptables_rule(shlex.split(line))
                for line in chain_output.splitlines()
                if line.startswith("-A ")
            ]
        except ValueError:
            return False

    expected_rules = [_normalize_iptables_rule(rule) for rule in IMDS_RULES]
    if existing_rules != expected_rules[: len(existing_rules)]:
        return False
    for rule in IMDS_RULES[len(existing_rules) :]:
        status, _ = _iptables(rule, runner)
        if status != 0:
            return False

    try:
        user_rules = [
            shlex.split(line)
            for line in docker_user_output.splitlines()
            if line.startswith("-A DOCKER-USER ")
        ]
    except ValueError:
        return False
    jumps = [rule for rule in user_rules if rule == IMDS_JUMP]
    if len(jumps) > 1:
        return False
    if not jumps:
        inserted, _ = _iptables(["-I", "DOCKER-USER", "1", *IMDS_JUMP[2:]], runner)
        return inserted == 0
    if user_rules[0] == IMDS_JUMP:
        return True
    removed, _ = _iptables(["-D", "DOCKER-USER", *IMDS_JUMP[2:]], runner)
    if removed != 0:
        return False
    inserted, _ = _iptables(["-I", "DOCKER-USER", "1", *IMDS_JUMP[2:]], runner)
    return inserted == 0


def prepare_postgres_data_root() -> None:
    """Create only an empty child directory on the verified EBS mount."""
    if (
        not EBS_MOUNT.is_dir()
        or EBS_MOUNT.is_symlink()
        or not os.path.ismount(EBS_MOUNT)
    ):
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

    info = os.stat(POSTGRES_DATA_ROOT, follow_symlinks=False)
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
        if _run([sys.executable, guard], root=root, runner=runner) != 0:
            print(
                "BLOCKED: M3 EBS mount guard failed; Compose was not started.",
                file=sys.stderr,
            )
            return 1
    except OSError:
        print(
            "BLOCKED: M3 EBS mount guard could not run; Compose was not started.",
            file=sys.stderr,
        )
        return 1

    if not ensure_metadata_firewall(runner=runner):
        print(
            "BLOCKED: instance metadata access could not be restricted to the app container.",
            file=sys.stderr,
        )
        return 1

    try:
        prepare()
    except (OSError, RuntimeError):
        print(
            "BLOCKED: EBS-backed PostgreSQL directory is not ready; Compose was not started.",
            file=sys.stderr,
        )
        return 1

    command = [
        "docker",
        "compose",
        "--project-name",
        PROJECT_NAME,
        "--file",
        "compose.yaml",
        "--file",
        "compose.aws.yaml",
        "up",
        "--detach",
        "--wait",
    ]
    try:
        if _run(command, root=root, runner=runner) != 0:
            print(
                "FAILED: AWS Compose startup did not complete successfully.",
                file=sys.stderr,
            )
            return 1
    except OSError:
        print("FAILED: Docker Compose could not be started.", file=sys.stderr)
        return 1

    print("PASS: M3 EBS guard passed and AWS Compose is healthy.")
    return 0


if __name__ == "__main__":
    raise SystemExit(start())
