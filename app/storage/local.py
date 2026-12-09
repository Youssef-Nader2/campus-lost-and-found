"""Local object adapter. The storage root must not be writable by untrusted users."""

import logging
import os
import re
import stat
import uuid
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

from app.constants import MAX_PHOTO_BYTES, photo_media_type

logger = logging.getLogger("campus.storage")

KEY = re.compile(r"reports/[0-9a-f]{32}/photo\Z")


class StorageError(Exception):
    pass


def is_object_key(key: object) -> bool:
    """True only for keys this app generates; anything else is never exposed."""
    return isinstance(key, str) and KEY.fullmatch(key) is not None


class PhotoStorage(Protocol):
    def put(self, data: bytes) -> str: ...
    def read(self, key: str) -> bytes | None: ...
    def delete(self, key: str) -> None: ...
    def exists(self, key: str) -> bool: ...

    def direct_url(self, key: str) -> str | None:
        """URL a browser can fetch directly, or None when the app serves the bytes."""
        ...


def _link(path: Path) -> bool:
    return path.is_symlink() or (
        hasattr(os.path, "isjunction") and os.path.isjunction(path)
    )


class LocalStorage:
    # Photos are served by the app itself, so pages need no extra image host.
    image_origin = None

    def __init__(self, root: Path):
        root = root.expanduser().absolute()
        if any(_link(part) for part in (root, *root.parents)):
            raise StorageError("Storage root cannot contain a link")
        self.root = root.resolve()

    def _path(self, key: str) -> Path:
        if not isinstance(key, str) or not KEY.fullmatch(key):
            raise StorageError("Invalid object key")
        path = self.root.joinpath(*key.split("/"))
        for candidate in (self.root, self.root / "reports", path.parent, path):
            if _link(candidate):
                raise StorageError("Storage link is not allowed")
        if not path.resolve().is_relative_to(self.root):
            raise StorageError("Object escaped storage root")
        return path

    def put(self, data: bytes) -> str:
        key = f"reports/{uuid.uuid4().hex}/photo"
        path = self._path(key)
        temp = path.parent / f".upload-{uuid.uuid4().hex}"
        linked = False
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            (self.root / "reports").mkdir(exist_ok=True)
            self._path(key)
            path.parent.mkdir(exist_ok=False)
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(temp, flags, 0o600)
            with os.fdopen(fd, "wb") as output:
                output.write(data)
                output.flush()
                os.fsync(output.fileno())
            self._path(key)
            # Link creates the target atomically and fails if it already exists.
            os.link(temp, path)
            linked = True
            temp.unlink()
            return key
        except (OSError, StorageError) as exc:
            try:
                temp.unlink(missing_ok=True)
                if linked:
                    path.unlink(missing_ok=True)
                path.parent.rmdir()
            except OSError:
                logger.error(
                    "Photo upload cleanup failed; reconcile local storage inventory"
                )
            raise StorageError("Unable to store photo") from exc

    def _read_prefix(self, key: str, size: int) -> bytes | None:
        path = self._path(key)
        try:
            # A FIFO can block open() before fstat() rejects non-regular files.
            flags = (
                os.O_RDONLY
                | getattr(os, "O_NOFOLLOW", 0)
                | getattr(os, "O_NONBLOCK", 0)
            )
            fd = os.open(path, flags)
            with os.fdopen(fd, "rb") as source:
                if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                    raise StorageError("Invalid photo file")
                return source.read(size)
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise StorageError("Unable to read photo") from exc

    def read(self, key: str) -> bytes | None:
        data = self._read_prefix(key, MAX_PHOTO_BYTES + 1)
        if data is not None and len(data) > MAX_PHOTO_BYTES:
            raise StorageError("Stored photo is too large")
        return data

    def exists(self, key: str) -> bool:
        # Only the signature bytes are needed; never load the whole photo.
        try:
            data = self._read_prefix(key, 8)
        except StorageError:
            return False
        return photo_media_type(data) is not None

    def direct_url(self, key: str) -> str | None:
        # Local files have no browser-reachable URL; the app route serves them.
        return None

    def list_keys(self) -> Iterator[tuple[str, datetime]]:
        """Stored photo keys with their modification time (UTC); for reconciliation."""
        reports = self.root / "reports"
        if not reports.is_dir():
            return
        for folder in sorted(reports.iterdir()):
            key = f"reports/{folder.name}/photo"
            if not is_object_key(key):
                continue
            try:
                path = self._path(key)
                info = path.lstat()
            except (OSError, StorageError):
                continue
            if stat.S_ISREG(info.st_mode):
                yield key, datetime.fromtimestamp(info.st_mtime, timezone.utc)

    def delete(self, key: str) -> None:
        path = self._path(key)
        try:
            path.unlink(missing_ok=True)
            path.parent.rmdir()
        except FileNotFoundError:
            pass
        except OSError as exc:
            raise StorageError("Unable to remove photo") from exc


def make_storage() -> PhotoStorage:
    mode = os.getenv("STORAGE_MODE", "local").lower()
    if mode == "s3":
        from app.storage.s3 import S3Storage

        bucket = os.getenv("S3_BUCKET", "").strip()
        if not bucket or bucket == "REPLACE_WHEN_NEEDED":
            raise ValueError("S3_BUCKET must name the configured project bucket")
        region = os.getenv("AWS_REGION", "us-east-1").strip()
        if not region:
            raise ValueError("AWS_REGION must not be empty")
        return S3Storage(bucket=bucket, region=region)
    if mode != "local":
        raise ValueError("STORAGE_MODE must be 'local' or 's3'")
    location = os.getenv("LOCAL_STORAGE_DIR", ".local-data/photos")
    if not location.strip():
        raise ValueError("LOCAL_STORAGE_DIR must not be empty")
    return LocalStorage(Path(location))
