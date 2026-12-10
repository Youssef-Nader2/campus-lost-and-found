"""Private S3 photo storage using boto3's standard credential chain."""

from __future__ import annotations

import logging
import threading
import time
import uuid
from typing import Any, Callable
from urllib.parse import urlsplit

from app.storage.local import KEY, StorageError
from app.constants import MAX_PHOTO_BYTES, PHOTO_MEDIA_TYPES, photo_media_type

logger = logging.getLogger("campus.storage")

# Presigned photo URLs. Each signature produces a new URL, and browsers cache by
# URL, so the same URL is handed out for URL_REUSE seconds to keep caching useful.
# URL_REUSE stays well below boto3's ~10-15 minute credential refresh margin:
# a URL signed with instance-role credentials stops working when they expire.
URL_TTL = 900
URL_REUSE = 300
URL_CACHE_CONTROL = "private, max-age=86400, immutable"
MAX_CACHED_URLS = 4096

S3_CONNECT_TIMEOUT = 3
S3_READ_TIMEOUT = 5
S3_MAX_ATTEMPTS = 3


class S3Storage:
    def __init__(
        self,
        bucket: str,
        region: str,
        client: Any | None = None,
        *,
        clock: Callable[[], float] = time.monotonic,
    ):
        if not bucket or not region:
            raise ValueError("S3 bucket and region are required")
        self.bucket = bucket
        self.region = region
        self._clock = clock
        self._urls: dict[str, tuple[str, float]] = {}
        self._urls_lock = threading.Lock()
        # scheme://host of signed photo URLs, learned from the first signature;
        # pages allow images from it in their Content-Security-Policy.
        self.image_origin: str | None = None
        if client is None:
            try:
                import boto3
                from botocore.config import Config

                # Explicit SigV4: boto3 otherwise presigns S3 URLs with SigV2,
                # which buckets created after June 2020 reject.
                # Bounded calls: boto3's defaults (60 s connect/read, legacy
                # retries) can hold a request thread for minutes when S3 stalls.
                # Measured: a non-responding endpoint fails after 3 attempts, ~20 s.
                client = boto3.client(
                    "s3",
                    region_name=region,
                    config=Config(
                        signature_version="s3v4",
                        connect_timeout=S3_CONNECT_TIMEOUT,
                        read_timeout=S3_READ_TIMEOUT,
                        retries={
                            "total_max_attempts": S3_MAX_ATTEMPTS,
                            "mode": "standard",
                        },
                    ),
                )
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
        media_type = photo_media_type(data)
        if media_type is None:
            raise StorageError("Unsupported photo content")
        return media_type

    @staticmethod
    def _is_missing(exc: Exception) -> bool:
        response = getattr(exc, "response", {})
        code = str(response.get("Error", {}).get("Code", ""))
        status = response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        return code in {"NoSuchKey", "NotFound", "404"} or status == 404

    def put(self, data: bytes) -> str:
        if not isinstance(data, bytes) or not data or len(data) > MAX_PHOTO_BYTES:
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
            data = body.read(MAX_PHOTO_BYTES + 1)
        except Exception as exc:
            logger.error("S3 photo body read failed")
            raise StorageError("Unable to read photo") from exc
        finally:
            close = getattr(body, "close", None)
            if close:
                close()
        if len(data) > MAX_PHOTO_BYTES:
            raise StorageError("Stored photo is too large")
        return data

    def exists(self, key: str) -> bool:
        # HEAD only: put() sets ContentType from the verified image signature.
        try:
            key = self._key(key)
            response = self.client.head_object(Bucket=self.bucket, Key=key)
        except StorageError:
            return False
        except Exception as exc:
            if not self._is_missing(exc):
                logger.error("S3 photo check failed")
            return False
        return (
            response.get("ContentType") in PHOTO_MEDIA_TYPES
            and response.get("ContentLength", 0) > 0
        )

    def direct_url(self, key: str) -> str | None:
        key = self._key(key)
        now = self._clock()
        with self._urls_lock:
            cached = self._urls.get(key)
            if cached is not None and now - cached[1] < URL_REUSE:
                return cached[0]
        try:
            url = self.client.generate_presigned_url(
                ClientMethod="get_object",
                Params={
                    "Bucket": self.bucket,
                    "Key": key,
                    "ResponseCacheControl": URL_CACHE_CONTROL,
                },
                ExpiresIn=URL_TTL,
            )
        except Exception as exc:
            logger.error("S3 photo URL signing failed")
            raise StorageError("Unable to sign photo URL") from exc
        if self.image_origin is None:
            parts = urlsplit(url)
            self.image_origin = f"{parts.scheme}://{parts.netloc}"
        with self._urls_lock:
            if len(self._urls) >= MAX_CACHED_URLS:
                self._urls = {
                    k: v for k, v in self._urls.items() if now - v[1] < URL_REUSE
                }
                if len(self._urls) >= MAX_CACHED_URLS:
                    self._urls.clear()
            self._urls[key] = (url, now)
        return url

    def list_keys(self):
        """Stored photo keys with LastModified, for operator reconciliation.

        Needs s3:ListBucket, which the app itself never uses (Member 3's
        least-privilege design); run it with operator credentials.
        """
        token = None
        while True:
            request = {"Bucket": self.bucket, "Prefix": "reports/"}
            if token:
                request["ContinuationToken"] = token
            page = self.client.list_objects_v2(**request)
            for item in page.get("Contents", []):
                if KEY.fullmatch(item.get("Key", "")):
                    yield item["Key"], item["LastModified"]
            if not page.get("IsTruncated"):
                return
            token = page["NextContinuationToken"]

    def delete(self, key: str) -> None:
        key = self._key(key)
        with self._urls_lock:
            self._urls.pop(key, None)
        try:
            self.client.delete_object(Bucket=self.bucket, Key=key)
        except Exception as exc:
            logger.error("S3 photo delete failed")
            raise StorageError("Unable to remove photo") from exc
