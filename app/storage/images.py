"""Bounded image validation and metadata-stripping re-encoding."""

from io import BytesIO
from pathlib import PurePath
import threading
import warnings

from PIL import Image, ImageOps, UnidentifiedImageError

from app.constants import MAX_PHOTO_BYTES

MAX_PHOTO = MAX_PHOTO_BYTES  # kept for existing imports
MAX_PIXELS = 16_000_000
MAX_SIDE = 6000

# Decoding holds several full-size bitmaps in memory at once. Without a bound,
# a burst of uploads (up to the 40-thread pool) can exhaust a 2 GB instance.
MAX_CONCURRENT_DECODES = 2
_DECODE_SLOTS = threading.BoundedSemaphore(MAX_CONCURRENT_DECODES)


class ImageError(ValueError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def normalize_image(data: bytes, filename: str, declared: str) -> bytes:
    if len(data) > MAX_PHOTO:
        raise ImageError(413, "Photo exceeds 5 MiB")
    if not data:
        raise ImageError(422, "Photo is empty")
    suffix = PurePath(filename or "").suffix.lower()
    if declared not in {"image/png", "image/jpeg"} or suffix not in {
        ".png",
        ".jpg",
        ".jpeg",
    }:
        raise ImageError(415, "Only PNG and JPEG images are supported")
    with _DECODE_SLOTS:
        return _decode_and_reencode(data, suffix, declared)


def _decode_and_reencode(data: bytes, suffix: str, declared: str) -> bytes:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as probe:
                fmt = probe.format
                if fmt not in {"PNG", "JPEG"}:
                    raise ImageError(415, "Only PNG and JPEG images are supported")
                if (fmt == "PNG") != (declared == "image/png") or (fmt == "PNG") != (
                    suffix == ".png"
                ):
                    raise ImageError(415, "Photo format does not match its type")
                if (
                    probe.width > MAX_SIDE
                    or probe.height > MAX_SIDE
                    or probe.width * probe.height > MAX_PIXELS
                ):
                    raise ImageError(422, "Photo dimensions are too large")
                if getattr(probe, "n_frames", 1) != 1:
                    raise ImageError(422, "Animated images are not supported")
                probe.verify()
            with Image.open(BytesIO(data)) as image:
                image.load()
                image = ImageOps.exif_transpose(image)
                image = image.convert(
                    "RGBA" if fmt == "PNG" and "A" in image.getbands() else "RGB"
                )
                clean = Image.new(image.mode, image.size)
                clean.paste(image)
                output = BytesIO()
                clean.save(
                    output, format=fmt, **({"quality": 90} if fmt == "JPEG" else {})
                )
        result = output.getvalue()
        if len(result) > MAX_PHOTO:
            raise ImageError(413, "Processed photo exceeds 5 MiB")
        return result
    except ImageError:
        raise
    except (
        UnidentifiedImageError,
        OSError,
        SyntaxError,
        ValueError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ):
        raise ImageError(422, "Photo is invalid or unsafe") from None
