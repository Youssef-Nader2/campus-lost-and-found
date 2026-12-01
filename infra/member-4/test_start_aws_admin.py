"""Focused local tests for isolated SSH-tunnel admin startup."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "deploy"))
import start_aws_admin


def valid_app_env():
    return {
        "DATABASE_URL": "postgresql+psycopg://campus:secret@db:5432/campus",
        "STORAGE_MODE": "s3",
        "S3_BUCKET": "private-test-bucket",
        "AWS_REGION": "us-east-1",
    }


def test_admin_environment_isolated_from_instance_role():
    env = start_aws_admin.admin_environment(valid_app_env(), "x" * 48)

    assert env["ADMIN_ENABLED"] == "true"
    assert env["ADMIN_ORIGIN"] == "http://127.0.0.1:18001"
    assert env["AWS_EC2_METADATA_DISABLED"] == "true"
    assert env["DATABASE_URL"].endswith("@db:5432/campus")


def test_admin_requires_sufficient_password_length():
    with pytest.raises(ValueError, match="password"):
        start_aws_admin.admin_environment(valid_app_env(), "short")


def test_container_uses_host_loopback_network_without_published_ports():
    command = start_aws_admin.docker_command(
        "campus-lost-and-found-api:local", "172.30.10.4", Path("/run/test.env")
    )

    assert "--network" in command
    assert command[command.index("--network") + 1] == "host"
    assert "--publish" not in command and "-p" not in command
    assert command[command.index("--add-host") + 1] == "db:172.30.10.4"
    assert command[command.index("--user") + 1] == "10001:10001"
    assert command[-2:] == ["-m", "app.admin_server"]


def test_invalid_database_host_or_storage_blocks_admin():
    app_env = valid_app_env()
    app_env["DATABASE_URL"] = app_env["DATABASE_URL"].replace("@db:", "@localhost:")

    with pytest.raises(ValueError, match="hostname"):
        start_aws_admin.admin_environment(app_env, "x" * 48)
