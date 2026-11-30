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
        return SimpleNamespace(returncode=1, stdout="", stderr="synthetic guard failure")

    def prepare():
        pytest.fail("directory preparation must not follow a failed guard")

    assert start_aws_compose.start(
        root=tmp_path, guard="/synthetic/guard", runner=runner, prepare=prepare
    ) == 1
    assert calls == [["/synthetic/guard"]]
    assert "BLOCKED" in capsys.readouterr().err


def test_data_directory_failure_stops_before_docker(tmp_path, capsys):
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    def prepare():
        raise RuntimeError("synthetic ownership mismatch")

    assert start_aws_compose.start(
        root=tmp_path, guard="/synthetic/guard", runner=runner, prepare=prepare
    ) == 1
    assert calls == [["/synthetic/guard"]]
    assert "BLOCKED" in capsys.readouterr().err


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


def test_success_runs_guard_before_compose_and_waits_for_health(tmp_path, capsys):
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    prepared = []
    assert start_aws_compose.start(
        root=tmp_path,
        guard="/synthetic/guard",
        runner=runner,
        prepare=lambda: prepared.append(True),
    ) == 0
    assert calls[0] == ["/synthetic/guard"]
    assert prepared == [True]
    assert calls[1][:5] == [
        "docker", "compose", "--project-name", start_aws_compose.PROJECT_NAME, "--file"
    ]
    assert calls[1][-4:] == ["up", "--detach", "--build", "--wait"]
    assert "PASS" in capsys.readouterr().out
