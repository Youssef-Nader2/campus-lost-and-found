from io import BytesIO

import pytest
from PIL import Image, PngImagePlugin

from app.storage.images import ImageError, MAX_PHOTO, normalize_image
from app.storage.local import LocalStorage, StorageError, make_storage


def png_bytes(size=(12, 12), *, metadata=False):
    image = Image.new("RGB", size, "teal")
    output = BytesIO()
    info = PngImagePlugin.PngInfo()
    if metadata:
        info.add_text("Description", "private-metadata-marker")
    image.save(output, format="PNG", pnginfo=info)
    return output.getvalue()


def test_normalization_strips_metadata_and_extraneous_data():
    original = png_bytes(metadata=True) + b"extra-private-marker"
    normalized = normalize_image(original, "item.png", "image/png")
    assert (
        b"private-metadata-marker" not in normalized
        and b"extra-private-marker" not in normalized
    )
    with Image.open(BytesIO(normalized)) as image:
        assert image.format == "PNG" and image.size == (12, 12)


@pytest.mark.parametrize(
    "data,filename,mime,status",
    [
        (b"", "x.png", "image/png", 422),
        (b"<svg></svg>", "x.svg", "image/svg+xml", 415),
        (b"not an image", "x.png", "image/png", 422),
        (png_bytes(), "x.jpg", "image/jpeg", 415),
        (png_bytes(), "x.png", "image/jpeg", 415),
        pytest.param(b"x" * (MAX_PHOTO + 1), "x.png", "image/png", 413, id="oversize"),
        (png_bytes((6001, 1)), "x.png", "image/png", 422),
    ],
)
def test_rejects_bad_images(data, filename, mime, status):
    with pytest.raises(ImageError) as error:
        normalize_image(data, filename, mime)
    assert error.value.status == status


def test_local_storage_unique_keys_and_persistence(tmp_path):
    storage = LocalStorage(tmp_path / "photos")
    first = storage.put(b"first")
    second = storage.put(b"second")
    assert first != second and storage.read(first) == b"first"
    assert LocalStorage(tmp_path / "photos").read(first) == b"first"
    storage.delete(first)
    assert storage.read(first) is None and storage.read(second) == b"second"


@pytest.mark.parametrize(
    "key",
    [
        "../secret",
        "/reports/a/photo",
        "reports/../photo",
        "reports\\x\\photo",
        "reports/private/photo",
    ],
)
def test_storage_rejects_untrusted_keys(tmp_path, key):
    with pytest.raises(StorageError):
        LocalStorage(tmp_path / "photos").read(key)


def test_storage_rejects_linked_object_directory(tmp_path, monkeypatch):
    root = tmp_path / "photos"
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "reports").mkdir(parents=True)
    linked = root / "reports" / ("a" * 32)
    try:
        linked.symlink_to(outside, target_is_directory=True)
    except OSError:
        # Windows may prohibit creating symlinks; still check the rejection branch.
        import app.storage.local as module

        original = module._link
        monkeypatch.setattr(
            module, "_link", lambda path: path == linked or original(path)
        )
    with pytest.raises(StorageError):
        LocalStorage(root).read("reports/" + "a" * 32 + "/photo")


def test_unknown_storage_modes_do_not_fall_back(monkeypatch):
    for mode in ("unknown",):
        monkeypatch.setenv("STORAGE_MODE", mode)
        with pytest.raises(ValueError, match="STORAGE_MODE"):
            make_storage()


class FakeS3:
    def __init__(self):
        self.objects = {}
        self.last_put = None

    def put_object(self, **kwargs):
        self.last_put = kwargs
        self.objects[kwargs["Key"]] = kwargs["Body"]

    def get_object(self, **kwargs):
        key = kwargs["Key"]
        if key not in self.objects:
            error = RuntimeError("missing")
            error.response = {"Error": {"Code": "NoSuchKey"}}
            raise error
        return {"Body": BytesIO(self.objects[key])}

    def head_object(self, **kwargs):
        key = kwargs["Key"]
        if key not in self.objects:
            error = RuntimeError("missing")
            error.response = {"Error": {"Code": "404"}}
            raise error
        return {
            "ContentType": self.last_put["ContentType"],
            "ContentLength": len(self.objects[key]),
        }

    def delete_object(self, **kwargs):
        self.objects.pop(kwargs["Key"], None)


def test_s3_storage_round_trip_and_mime_type():
    from app.storage.s3 import S3Storage

    client = FakeS3()
    storage = S3Storage("project-bucket", "us-east-1", client=client)
    payload = b"\x89PNG\r\n\x1a\nsynthetic-png"
    key = storage.put(payload)
    assert key.startswith("reports/") and key.endswith("/photo")
    assert client.last_put["ContentType"] == "image/png"
    assert storage.read(key) == payload and storage.exists(key)
    storage.delete(key)
    assert storage.read(key) is None


@pytest.mark.parametrize("key", ["../other", "reports/private/photo"])
def test_s3_storage_rejects_untrusted_keys(key):
    from app.storage.s3 import S3Storage

    with pytest.raises(StorageError, match="Invalid object key"):
        S3Storage("project-bucket", "us-east-1", client=FakeS3()).read(key)


def test_s3_storage_factory_uses_configured_bucket(monkeypatch):
    import app.storage.s3 as s3_module

    monkeypatch.setenv("STORAGE_MODE", "s3")
    monkeypatch.setenv("S3_BUCKET", "project-bucket")
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setattr(
        s3_module,
        "S3Storage",
        lambda bucket, region: (bucket, region),
    )
    assert make_storage() == ("project-bucket", "us-east-1")


def test_s3_storage_factory_rejects_placeholder_bucket(monkeypatch):
    monkeypatch.setenv("STORAGE_MODE", "s3")
    monkeypatch.setenv("S3_BUCKET", "REPLACE_WHEN_NEEDED")
    with pytest.raises(ValueError, match="S3_BUCKET"):
        make_storage()


def test_failed_session_creation_compensates_s3_upload():
    from app.schemas.reports import ReportCreate
    from app.services.report_creation import create
    from app.storage.s3 import S3Storage

    client = FakeS3()
    storage = S3Storage("project-bucket", "us-east-1", client=client)
    payload = ReportCreate.model_validate(
        {
            "title": "Synthetic",
            "description": "Example",
            "kind": "lost",
            "category": "other",
            "location": "Library",
            "event_date": "2026-11-01",
        }
    )

    def fail_factory():
        raise RuntimeError("injected failure")

    with pytest.raises(RuntimeError, match="injected"):
        create(fail_factory, storage, payload, png_bytes())
    assert not client.objects


def test_failed_atomic_write_leaves_no_photo(tmp_path, monkeypatch):
    import app.storage.local as module

    storage = LocalStorage(tmp_path / "photos")

    def fail_link(*args):
        raise OSError("injected link failure")

    monkeypatch.setattr(module.os, "link", fail_link)
    with pytest.raises(StorageError):
        storage.put(b"data")
    assert not list(storage.root.rglob("photo"))
    assert not list(storage.root.rglob(".upload-*"))


def test_failed_session_creation_compensates_storage(tmp_path):
    from app.schemas.reports import ReportCreate
    from app.services.report_creation import create

    storage = LocalStorage(tmp_path / "photos")
    payload = ReportCreate.model_validate(
        {
            "title": "Synthetic",
            "description": "Example",
            "kind": "lost",
            "category": "other",
            "location": "Library",
            "event_date": "2026-11-01",
        }
    )

    def fail_factory():
        raise RuntimeError("injected failure")

    with pytest.raises(RuntimeError, match="injected"):
        create(fail_factory, storage, payload, png_bytes())
    assert not list(storage.root.rglob("photo"))


def test_jpeg_exif_is_removed():
    image = Image.new("RGB", (8, 8), "navy")
    exif = Image.Exif()
    exif[270] = "synthetic-private-exif-marker"
    output = BytesIO()
    image.save(output, format="JPEG", exif=exif)
    normalized = normalize_image(output.getvalue(), "item.jpg", "image/jpeg")
    assert b"synthetic-private-exif-marker" not in normalized
    with Image.open(BytesIO(normalized)) as cleaned:
        assert not cleaned.getexif()
