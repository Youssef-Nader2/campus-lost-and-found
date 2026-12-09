"""Limits and photo formats that several modules must agree on.

Change them here only. Report kinds and statuses live in app.schemas.reports
(KINDS, STATUSES), next to the Literal types that validate them.
"""

MAX_PHOTO_BYTES = 5 * 1024 * 1024
# Text fields and multipart framing allowed on top of the photo in one request.
MAX_FORM_OVERHEAD_BYTES = 64 * 1024
MAX_NON_MULTIPART_BODY_BYTES = 64 * 1024

# Largest OFFSET PostgreSQL accepts (bigint).
MAX_OFFSET = 2**63 - 1

_PHOTO_SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
)
PHOTO_MEDIA_TYPES = frozenset(media for _, media in _PHOTO_SIGNATURES)


def photo_media_type(data: bytes | None) -> str | None:
    """The media type for stored PNG/JPEG bytes, or None for anything else."""
    for signature, media in _PHOTO_SIGNATURES:
        if data and data.startswith(signature):
            return media
    return None
