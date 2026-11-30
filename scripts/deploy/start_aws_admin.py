"""Run the isolated AWS admin app on host loopback for SSH-tunnel access."""

from __future__ import annotations

import ipaddress
import json
import os
import stat
import subprocess
import sys
from pathlib import Path
from typing import Callable, Mapping, Sequence

PROJECT_NAME = "campus-lf"
APP_CONTAINER = "campus-lf-app-1"
DB_CONTAINER = "campus-lf-db-1"
ADMIN_CONTAINER = "campus-lf-admin"
PASSWORD_FILE = Path("/opt/campus-lf/admin-password")
RUNTIME_ENV = Path("/run/campus-lf-admin.env")
ADMIN_ORIGIN = "http://127.0.0.1:18001"
ADMIN_UID_GID = "10001:10001"


def admin_environment(app_env: Mapping[str, str], password: str) -> dict[str, str]:
    """Build only the runtime settings needed by the isolated admin process."""
    if not app_env.get("DATABASE_URL", "").startswith("postgresql+psycopg://"):
        raise ValueError("database configuration is unavailable")
    if "@db:5432/" not in app_env["DATABASE_URL"]:
        raise ValueError("database service hostname is unexpected")
    if app_env.get("STORAGE_MODE") != "s3" or not app_env.get("S3_BUCKET"):
        raise ValueError("S3 configuration is unavailable")
    if not app_env.get("AWS_REGION"):
        raise ValueError("AWS region is unavailable")
    if len(password) < 32 or password != password.strip():
        raise ValueError("admin password does not meet the local policy")
    return {
        "DATABASE_URL": app_env["DATABASE_URL"],
        "STORAGE_MODE": app_env["STORAGE_MODE"],
        "S3_BUCKET": app_env["S3_BUCKET"],
        "AWS_REGION": app_env["AWS_REGION"],
        "ADMIN_ENABLED": "true",
        "ADMIN_PASSWORD": password,
        "ADMIN_ORIGIN": ADMIN_ORIGIN,
        # The admin panel only updates database state. It must not inherit LabRole.
        "AWS_EC2_METADATA_DISABLED": "true",
        "PYTHONUNBUFFERED": "1",
    }


def docker_command(
    image: str, database_ip: str, env_file: Path = RUNTIME_ENV
) -> list[str]:
    if not image:
        raise ValueError("application image is unavailable")
    ipaddress.IPv4Address(database_ip)
    return [
        "docker",
        "run",
        "--rm",
        "--init",
        "--name",
        ADMIN_CONTAINER,
        "--network",
        "host",
        "--add-host",
        f"db:{database_ip}",
        "--env-file",
        str(env_file),
        "--user",
        ADMIN_UID_GID,
        "--read-only",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=64m",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges:true",
        "--pids-limit",
        "128",
        "--memory",
        "256m",
        "--cpus",
        "0.5",
        "--stop-timeout",
        "15",
        "--entrypoint",
        "python",
        image,
        "-m",
        "app.admin_server",
    ]


def _run(
    command: Sequence[str], runner: Callable = subprocess.run
) -> subprocess.CompletedProcess:
    return runner(
        list(command), check=False, capture_output=True, text=True, timeout=15
    )


def _inspect_container(name: str, runner: Callable) -> dict:
    result = _run(["docker", "inspect", name], runner)
    if result.returncode != 0:
        raise RuntimeError("required project container is unavailable")
    try:
        return json.loads(result.stdout)[0]
    except (IndexError, json.JSONDecodeError, TypeError):
        raise RuntimeError("container state is unreadable") from None


def _service_env(container: dict, service: str) -> dict[str, str]:
    labels = container.get("Config", {}).get("Labels", {}) or {}
    if (
        labels.get("com.docker.compose.project") != PROJECT_NAME
        or labels.get("com.docker.compose.service") != service
        or container.get("State", {}).get("Status") != "running"
        or container.get("State", {}).get("Health", {}).get("Status") != "healthy"
    ):
        raise RuntimeError("project service is not healthy")
    values: dict[str, str] = {}
    for entry in container.get("Config", {}).get("Env", []) or []:
        key, separator, value = entry.partition("=")
        if separator:
            values[key] = value
    return values


def _database_ip(app: dict, database: dict) -> str:
    app_networks = app.get("NetworkSettings", {}).get("Networks", {}) or {}
    db_networks = database.get("NetworkSettings", {}).get("Networks", {}) or {}
    common = set(app_networks) & set(db_networks)
    if len(common) != 1:
        raise RuntimeError("project app/database network is unexpected")
    try:
        ip = db_networks[next(iter(common))]["IPAddress"]
        return str(ipaddress.IPv4Address(ip))
    except (KeyError, ipaddress.AddressValueError):
        raise RuntimeError("database address is unavailable") from None


def _read_password(path: Path = PASSWORD_FILE) -> str:
    try:
        info = path.stat()
        if info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o600:
            raise RuntimeError("admin password file permissions are unsafe")
        password = path.read_text(encoding="utf-8")
    except OSError:
        raise RuntimeError("admin password file is unavailable") from None
    if (
        len(password) < 32
        or password != password.strip()
        or any(character in password for character in "\r\n\x00")
    ):
        raise RuntimeError("admin password file is invalid")
    return password


def _write_runtime_env(values: Mapping[str, str], path: Path = RUNTIME_ENV) -> None:
    for key, value in values.items():
        if not key.replace("_", "").isalnum() or "\n" in value or "\r" in value:
            raise ValueError("admin runtime environment contains an invalid value")
    content = "".join(f"{key}={value}\n" for key, value in values.items())
    fd = os.open(
        path,
        os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0),
        0o600,
    )
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            fd = -1
            stream.write(content)
    finally:
        if fd >= 0:
            os.close(fd)


def start(
    *,
    runner: Callable = subprocess.run,
    password_file: Path = PASSWORD_FILE,
    runtime_env: Path = RUNTIME_ENV,
) -> int:
    """Start the loopback-only admin listener in the verified app image."""
    try:
        app = _inspect_container(APP_CONTAINER, runner)
        database = _inspect_container(DB_CONTAINER, runner)
        app_env = _service_env(app, "app")
        _service_env(database, "db")
        if app_env.get("ADMIN_ENABLED", "").lower() != "false":
            raise RuntimeError("public app admin setting is unexpected")
        password = _read_password(password_file)
        env = admin_environment(app_env, password)
        database_ip = _database_ip(app, database)
        image = app.get("Config", {}).get("Image", "")
        command = docker_command(image, database_ip, runtime_env)
        _write_runtime_env(env, runtime_env)
    except (OSError, RuntimeError, ValueError) as exc:
        # Error messages are deliberately generic and never include credentials.
        message = str(exc)
        print(f"BLOCKED: {message}.", file=sys.stderr)
        return 1

    try:
        result = runner(command, check=False, timeout=None)
        return int(result.returncode)
    except OSError:
        print(
            "FAILED: Docker could not start the isolated admin service.",
            file=sys.stderr,
        )
        return 1
    finally:
        try:
            runtime_env.unlink()
        except FileNotFoundError:
            pass


if __name__ == "__main__":
    raise SystemExit(start())
