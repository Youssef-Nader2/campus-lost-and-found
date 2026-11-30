"""Private S3 photo storage using boto3's standard credential chain."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from app.storage.local import KEY, StorageError

logger = logging.getLogger("campus.storage")
MAX_OBJECT = 5 * 1024 * 1024


class S3Storage:
    def __init__(self, bucket: str, region: str, client: Any | None = None):
        if not bucket or not region:
            raise ValueError("S3 bucket and region are required")
        self.bucket = bucket
        self.region = region
        if client is None:
            try:
                import boto3

                client = boto3.client("s3", region_name=region)
            except Exception as exc:
                raise StorageError("Unable to initialize S3 storage") from exc
        self.client = client

    @staticmethod
    def _key(key: str) -> str:
        if not isinstance(key, str) or not KEY.fullmatch(key):
            raise StorageError("Invalid object key")
        return key

    @staticmethod
    def _content_type(data: bytes) -> str:
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            return "image/png"
        if data.startswith(b"\xff\xd8\xff"):
            return "image/jpeg"
        raise StorageError("Unsupported photo content")

    @staticmethod
    def _is_missing(exc: Exception) -> bool:
        response = getattr(exc, "response", {})
        code = str(response.get("Error", {}).get("Code", ""))
        status = response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        return code in {"NoSuchKey", "NotFound", "404"} or status == 404

    def put(self, data: bytes) -> str:
        if not isinstance(data, bytes) or not data or len(data) > MAX_OBJECT:
            raise StorageError("Invalid photo size")
        content_type = self._content_type(data)
        key = f"reports/{uuid.uuid4().hex}/photo"
        try:
            self.client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
            )
            return key
        except Exception as exc:
            logger.error("S3 photo upload failed")
            raise StorageError("Unable to store photo") from exc

    def read(self, key: str) -> bytes | None:
        key = self._key(key)
        try:
            response = self.client.get_object(Bucket=self.bucket, Key=key)
        except Exception as exc:
            if self._is_missing(exc):
                return None
            logger.error("S3 photo read failed")
            raise StorageError("Unable to read photo") from exc
        body = response.get("Body")
        if body is None:
            raise StorageError("Invalid S3 photo response")
        try:
            data = body.read(MAX_OBJECT + 1)
        except Exception as exc:
            logger.error("S3 photo body read failed")
            raise StorageError("Unable to read photo") from exc
        finally:
            close = getattr(body, "close", None)
            if close:
                close()
        if len(data) > MAX_OBJECT:
            raise StorageError("Stored photo is too large")
        return data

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
        key = self._key(key)
        try:
            self.client.delete_object(Bucket=self.bucket, Key=key)
        except Exception as exc:
            logger.error("S3 photo delete failed")
            raise StorageError("Unable to remove photo") from exc
