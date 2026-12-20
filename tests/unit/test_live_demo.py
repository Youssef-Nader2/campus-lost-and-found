import hashlib
import shutil
import subprocess
from datetime import datetime, timezone
from email.message import Message
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit

import pytest

from scripts.deploy import demo_probe


def exercise_photo(
    monkeypatch,
    data=b"synthetic",
    signed_host="fixture.s3.us-east-1.amazonaws.com",
    unsigned_status=403,
):
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    signed = (
        f"https://{signed_host}/reports/{'a' * 32}/photo?"
        f"X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Expires=900&X-Amz-Date={now}"
        "&X-Amz-Security-Token=fixture-token&X-Amz-Signature=fixture-signature"
    )
    requests = []

    class Reply:
        status = 307

        @staticmethod
        def getheader(name):
            assert name == "Location"
            return signed

    class LocalConnection:
        def __init__(self, host, port, timeout):
            assert (host, port) == ("127.0.0.1", 8080)

        def request(self, method, path):
            requests.append((method, path))

        def getresponse(self):
            return Reply()

        def close(self):
            pass

    class SignedReply:
        status = 200
        headers = Message()
        headers["Content-Type"] = "image/png"
        headers["x-amz-server-side-encryption"] = "AES256"

        def read(self, limit):
            return data[:limit]

        def __enter__(self):
            return self

        def __exit__(self, *exception_info):
            pass

    class Opener:
        def open(self, request, timeout):
            parsed = urlsplit(request.full_url)
            requests.append(("GET", bool(parsed.query)))
            if parsed.query:
                return SignedReply()
            raise HTTPError(parsed.geturl(), unsigned_status, "fixture", None, None)

    monkeypatch.setattr(demo_probe.http.client, "HTTPConnection", LocalConnection)
    monkeypatch.setattr(demo_probe, "build_opener", lambda handler: Opener())
    config = {
        "bucket": "fixture",
        "fixture": "synthetic-id",
        "photo_sha256": hashlib.sha256(b"synthetic").hexdigest(),
    }
    return config, requests


def test_live_demo_photo_status_checksum_and_sanitized_output(monkeypatch, capsys):
    config, requests = exercise_photo(monkeypatch)
    demo_probe.photo(config)
    assert requests == [
        ("GET", "/reports/synthetic-id/photo"),
        ("GET", True),
        ("GET", False),
    ]
    text = capsys.readouterr().out
    assert "signed GET 200; unsigned GET 403" in text
    assert config["photo_sha256"] in text
    assert "fixture-token" not in text
    assert "fixture-signature" not in text


@pytest.mark.parametrize(
    ("options", "failure"),
    [
        ({"signed_host": "unrelated.example"}, "approved AWS bucket"),
        ({"data": b"changed"}, "checksum differs"),
        ({"unsigned_status": 404}, "did not return 403"),
    ],
)
def test_live_demo_rejects_invalid_photo_proofs(monkeypatch, options, failure):
    config, _ = exercise_photo(monkeypatch, **options)
    with pytest.raises(demo_probe.CheckFailed, match=failure):
        demo_probe.photo(config)


def test_recovery_confirmation_precedes_disruptive_operations(tmp_path):
    git_bash = Path("C:/Program Files/Git/bin/bash.exe")
    bash = str(git_bash) if git_bash.is_file() else shutil.which("bash")
    if not bash:
        pytest.skip("Bash unavailable")
    source = Path("scripts/deploy/campus-lf-live-demo").read_text()
    functions = source.split("[[ $EUID", 1)[0]
    fixture = """
baseline() { :; }
probe() { :; }
df() { printf 'header\\nfixture 1 0 512 0%% fixture\\n'; }
awk() { echo 512; }
row_fingerprint() { echo synthetic-fingerprint; }
docker() { echo 'UNEXPECTED DISRUPTION'; return 2; }
recovery --execute
"""
    script = tmp_path / "confirmation.sh"
    script.write_bytes((functions + fixture).encode("utf-8"))
    result = subprocess.run(
        [bash, str(script)],
        input="NO\n",
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert result.returncode != 0
    assert "Recovery canceled before any disruption" in result.stderr
    assert "UNEXPECTED DISRUPTION" not in result.stdout
