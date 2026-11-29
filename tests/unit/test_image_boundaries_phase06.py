from io import BytesIO

import pytest
from PIL import Image

from app.storage.images import ImageError, normalize_image


def test_truncated_png_is_rejected():
    output = BytesIO()
    Image.new("RGB", (12, 12), "teal").save(output, format="PNG")
    with pytest.raises(ImageError) as error:
        normalize_image(output.getvalue()[:35], "photo.png", "image/png")
    assert error.value.status == 422


def test_animated_png_is_rejected():
    output = BytesIO()
    frame = Image.new("RGB", (8, 8), "red")
    frame.save(
        output,
        format="PNG",
        save_all=True,
        append_images=[Image.new("RGB", (8, 8), "blue")],
        duration=100,
        loop=0,
    )
    with pytest.raises(ImageError) as error:
        normalize_image(output.getvalue(), "photo.png", "image/png")
    assert error.value.status == 422


def test_excessive_pixel_area_is_rejected():
    output = BytesIO()
    Image.new("RGB", (4001, 4001), "black").save(output, format="PNG")
    with pytest.raises(ImageError) as error:
        normalize_image(output.getvalue(), "photo.png", "image/png")
    assert error.value.status == 422
