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
    for mode in ("s3", "unknown"):
        monkeypatch.setenv("STORAGE_MODE", mode)
        with pytest.raises(ValueError, match="Only local"):
            make_storage()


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
