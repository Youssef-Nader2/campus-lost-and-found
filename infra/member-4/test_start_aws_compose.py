"""Local tests for the fail-closed AWS startup wrapper; no AWS or Docker calls."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "deploy"))
import start_aws_compose


def test_guard_failure_stops_before_directory_preparation_or_docker(tmp_path, capsys):
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(
            returncode=1, stdout="", stderr="synthetic guard failure"
        )

    def prepare():
        pytest.fail("directory preparation must not follow a failed guard")

    assert (
        start_aws_compose.start(
            root=tmp_path, guard="/synthetic/guard", runner=runner, prepare=prepare
        )
        == 1
    )
    assert calls == [[sys.executable, "/synthetic/guard"]]
    assert "BLOCKED" in capsys.readouterr().err


def test_data_directory_failure_stops_before_docker(tmp_path, capsys):
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    def prepare():
        raise RuntimeError("synthetic ownership mismatch")

    assert (
        start_aws_compose.start(
            root=tmp_path, guard="/synthetic/guard", runner=runner, prepare=prepare
        )
        == 1
    )
    assert calls[0] == [sys.executable, "/synthetic/guard"]
    assert any(command[:2] == ["iptables", "-S"] for command in calls)
    assert not any(command[:2] == ["docker", "compose"] for command in calls)
    assert "BLOCKED" in capsys.readouterr().err


def test_metadata_firewall_failure_stops_before_directory_preparation_or_compose(
    tmp_path, capsys
):
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        result = 1 if command == ["iptables", "-S", "DOCKER-USER"] else 0
        return SimpleNamespace(
            returncode=result, stdout="", stderr="synthetic firewall failure"
        )

    def prepare():
        pytest.fail("directory preparation must not follow a failed metadata firewall")

    assert (
        start_aws_compose.start(
            root=tmp_path, guard="/synthetic/guard", runner=runner, prepare=prepare
        )
        == 1
    )
    assert calls[0] == [sys.executable, "/synthetic/guard"]
    assert not any(command[:2] == ["docker", "compose"] for command in calls)
    assert "metadata access" in capsys.readouterr().err


def test_metadata_firewall_creates_app_allow_and_bridge_deny_rules():
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        if command == ["iptables", "-S", "CAMPUS-LF-IMDS"]:
            return SimpleNamespace(returncode=1, stdout="", stderr="chain absent")
        if command == ["iptables", "-S", "DOCKER-USER"]:
            return SimpleNamespace(returncode=0, stdout="-N DOCKER-USER\n", stderr="")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    assert start_aws_compose.ensure_metadata_firewall(runner=runner)
    assert ["iptables", "-N", "CAMPUS-LF-IMDS"] in calls
    assert [
        "iptables",
        "-A",
        "CAMPUS-LF-IMDS",
        "-s",
        "172.30.240.10/32",
        "-d",
        "169.254.169.254/32",
        "-j",
        "ACCEPT",
    ] in calls
    assert [
        "iptables",
        "-A",
        "CAMPUS-LF-IMDS",
        "-i",
        "br+",
        "-d",
        "169.254.169.254/32",
        "-j",
        "DROP",
    ] in calls
    assert [
        "iptables",
        "-I",
        "DOCKER-USER",
        "1",
        "-d",
        "169.254.169.254/32",
        "-j",
        "CAMPUS-LF-IMDS",
    ] in calls


def test_metadata_firewall_accepts_iptables_canonical_match_order():
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        if command == ["iptables", "-S", "DOCKER-USER"]:
            return SimpleNamespace(
                returncode=0,
                stdout=(
                    "-N DOCKER-USER\n"
                    "-A DOCKER-USER -d 169.254.169.254/32 -j CAMPUS-LF-IMDS\n"
                    "-A DOCKER-USER -j RETURN\n"
                ),
                stderr="",
            )
        if command == ["iptables", "-S", "CAMPUS-LF-IMDS"]:
            return SimpleNamespace(
                returncode=0,
                stdout=(
                    "-N CAMPUS-LF-IMDS\n"
                    "-A CAMPUS-LF-IMDS -s 172.30.240.10/32 "
                    "-d 169.254.169.254/32 -j ACCEPT\n"
                    "-A CAMPUS-LF-IMDS -d 169.254.169.254/32 "
                    "-i docker0 -j DROP\n"
                    "-A CAMPUS-LF-IMDS -d 169.254.169.254/32 "
                    "-i br+ -j DROP\n"
                    "-A CAMPUS-LF-IMDS -d 169.254.169.254/32 -j DROP\n"
                ),
                stderr="",
            )
        pytest.fail(f"unexpected firewall mutation: {command}")

    assert start_aws_compose.ensure_metadata_firewall(runner=runner)
    assert calls == [
        ["iptables", "-S", "DOCKER-USER"],
        ["iptables", "-S", "CAMPUS-LF-IMDS"],
    ]


def test_absent_ebs_mount_does_not_create_postgres_directory(tmp_path, monkeypatch):
    mount = tmp_path / "verified-mount"
    mount.mkdir()
    data_root = mount / "postgres"
    monkeypatch.setattr(start_aws_compose, "EBS_MOUNT", mount)
    monkeypatch.setattr(start_aws_compose, "POSTGRES_DATA_ROOT", data_root)
    monkeypatch.setattr(start_aws_compose.os.path, "ismount", lambda _path: False)

    with pytest.raises(RuntimeError, match="expected EBS mount"):
        start_aws_compose.prepare_postgres_data_root()
    assert not data_root.exists()


def test_data_directory_check_supports_older_path_stat_api(tmp_path, monkeypatch):
    mount = tmp_path / "verified-mount"
    mount.mkdir()
    data_root = mount / "postgres"
    data_root.mkdir(mode=0o700)
    actual = data_root.stat()
    real_path_stat = Path.stat

    monkeypatch.setattr(start_aws_compose, "EBS_MOUNT", mount)
    monkeypatch.setattr(start_aws_compose, "POSTGRES_DATA_ROOT", data_root)
    monkeypatch.setattr(start_aws_compose, "POSTGRES_UID", actual.st_uid)
    monkeypatch.setattr(start_aws_compose, "POSTGRES_GID", actual.st_gid)
    monkeypatch.setattr(start_aws_compose.os.path, "ismount", lambda _path: True)
    monkeypatch.setattr(start_aws_compose.stat, "S_IMODE", lambda _mode: 0o700)
    monkeypatch.setattr(
        Path, "is_dir", lambda self: start_aws_compose.os.path.isdir(self)
    )
    monkeypatch.setattr(
        Path, "is_symlink", lambda self: start_aws_compose.os.path.islink(self)
    )

    def older_path_stat(self, *args, **kwargs):
        if self == data_root and kwargs.get("follow_symlinks") is False:
            raise TypeError("unexpected keyword argument 'follow_symlinks'")
        if self == data_root:
            kwargs.pop("follow_symlinks", None)
        return real_path_stat(self, *args, **kwargs)

    monkeypatch.setattr(Path, "stat", older_path_stat)
    start_aws_compose.prepare_postgres_data_root()


def test_success_runs_guard_before_compose_and_waits_for_health(tmp_path, capsys):
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    prepared = []
    assert (
        start_aws_compose.start(
            root=tmp_path,
            guard="/synthetic/guard",
            runner=runner,
            prepare=lambda: prepared.append(True),
        )
        == 0
    )
    assert calls[0] == [sys.executable, "/synthetic/guard"]
    assert any(command[:2] == ["iptables", "-S"] for command in calls)
    assert prepared == [True]
    assert calls[-1][:5] == [
        "docker",
        "compose",
        "--project-name",
        start_aws_compose.PROJECT_NAME,
        "--file",
    ]
    assert calls[-1][-3:] == ["up", "--detach", "--wait"]
    assert "PASS" in capsys.readouterr().out
