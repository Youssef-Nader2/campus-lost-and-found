"""Local object adapter. The storage root must not be writable by untrusted users."""

import logging
import os
import re
import stat
import uuid
from pathlib import Path
from typing import Protocol

logger = logging.getLogger("campus.storage")

KEY = re.compile(r"reports/[0-9a-f]{32}/photo\Z")


class StorageError(Exception):
    pass


class PhotoStorage(Protocol):
    def put(self, data: bytes) -> str: ...
    def read(self, key: str) -> bytes | None: ...
    def delete(self, key: str) -> None: ...
    def exists(self, key: str) -> bool: ...


def _link(path: Path) -> bool:
    return path.is_symlink() or (
        hasattr(os.path, "isjunction") and os.path.isjunction(path)
    )


class LocalStorage:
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

    def read(self, key: str) -> bytes | None:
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
                data = source.read(5 * 1024 * 1024 + 1)
                if len(data) > 5 * 1024 * 1024:
                    raise StorageError("Stored photo is too large")
                return data
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise StorageError("Unable to read photo") from exc

    def exists(self, key: str) -> bool:
        try:
            data = self.read(key)
            return bool(
                data
                and (
                    data.startswith(b"\x89PNG\r\n\x1a\n")
                    or data.startswith(b"\xff\xd8\xff")
                )
            )
        except StorageError:
            return False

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
