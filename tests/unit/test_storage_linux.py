"""Exercise real Linux special-file behavior in a killable child process."""

import os
import subprocess
import sys

import pytest


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="FIFO is unavailable")
def test_fifo_photo_is_rejected_without_blocking(tmp_path):
    object_dir = tmp_path / "reports" / ("a" * 32)
    object_dir.mkdir(parents=True)
    os.mkfifo(object_dir / "photo")
    script = """
import sys
from pathlib import Path
from app.storage.local import LocalStorage, StorageError
try:
    LocalStorage(Path(sys.argv[1])).read('reports/' + 'a' * 32 + '/photo')
except StorageError:
    sys.exit(0)
sys.exit(1)
"""
    result = subprocess.run(
        [sys.executable, "-c", script, str(tmp_path)],
        timeout=3,
        check=False,
        capture_output=True,
    )
    assert result.returncode == 0
