"""L3: read-only report of photos without reports and reports without photos."""

import os
import time
from datetime import datetime, timedelta, timezone

from app.maintenance.orphans import reconcile
from app.storage.local import LocalStorage
from app.storage.s3 import S3Storage

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
OLD = NOW - timedelta(hours=2)


def key(n: int) -> str:
    return f"reports/{n:032x}/photo"


def test_reconcile_finds_orphans_and_missing_photos():
    stored = {key(1): OLD, key(2): OLD, key(3): OLD}
    referenced = {key(2), key(3), key(4)}

    result = reconcile(stored, referenced, now=NOW, min_age=timedelta(minutes=15))

    assert result.orphans == [key(1)]  # stored, no report row
    assert result.missing == [key(4)]  # report row, no stored photo
    assert result.skipped_recent == 0


def test_recent_objects_are_not_called_orphans():
    # An upload is stored before its report commits; give it time to finish.
    stored = {key(1): NOW - timedelta(minutes=5), key(2): OLD}

    result = reconcile(stored, set(), now=NOW, min_age=timedelta(minutes=15))

    assert result.orphans == [key(2)]
    assert result.skipped_recent == 1


def test_local_storage_lists_only_real_photo_keys(tmp_path):
    storage = LocalStorage(tmp_path / "photos")
    real = storage.put(b"\x89PNG\r\n\x1a\nsynthetic")
    (storage.root / "reports" / ("f" * 32)).mkdir()
    (storage.root / "reports" / ("f" * 32) / ".upload-temp").write_bytes(b"partial")
    (storage.root / "reports" / "not-a-key").mkdir()
    old = time.time() - 3600
    os.utime(storage.root / real, (old, old))

    listed = dict(storage.list_keys())

    assert list(listed) == [real]
    assert listed[real] < datetime.now(timezone.utc) - timedelta(minutes=30)


class PagedS3:
    def __init__(self, pages):
        self.pages = pages
        self.requests = []

    def list_objects_v2(self, **kwargs):
        self.requests.append(kwargs)
        index = int(kwargs.get("ContinuationToken", "0"))
        page = {"Contents": self.pages[index]}
        if index + 1 < len(self.pages):
            page.update(IsTruncated=True, NextContinuationToken=str(index + 1))
        return page


def test_s3_listing_follows_pages_and_ignores_foreign_objects():
    client = PagedS3(
        [
            [{"Key": key(1), "LastModified": OLD}],
            [
                {"Key": key(2), "LastModified": OLD},
                {"Key": "reports/manual-upload.jpg", "LastModified": OLD},
            ],
        ]
    )
    storage = S3Storage("project-bucket", "us-east-1", client=client)

    listed = dict(storage.list_keys())

    assert sorted(listed) == [key(1), key(2)]
    assert all(r["Prefix"] == "reports/" for r in client.requests)
    assert all(r["Bucket"] == "project-bucket" for r in client.requests)
