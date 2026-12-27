import hashlib
import io

import pytest
from PIL import Image

from app.core.errors import ApiError
from app.core.request_checks import MAX_UPLOAD_BYTES
from app.services.image_validation import inspect_image
from tests.helpers import make_image, make_png_claiming_size


def error_code(content: bytes) -> str:
    with pytest.raises(ApiError) as caught:
        inspect_image(io.BytesIO(content))
    return caught.value.code


@pytest.mark.parametrize(
    ("image_format", "media_type", "extension"),
    [
        ("PNG", "image/png", "png"),
        ("JPEG", "image/jpeg", "jpg"),
        # Many phones save photos as JPEG files with extra still pictures inside.
        ("MPO", "image/jpeg", "jpg"),
    ],
)
def test_facts_are_measured_from_the_file(
    image_format: str, media_type: str, extension: str
) -> None:
    content = make_image(image_format, size=(120, 80))

    facts = inspect_image(io.BytesIO(content))

    assert (facts.media_type, facts.extension) == (media_type, extension)
    assert (facts.width, facts.height) == (120, 80)
    assert facts.byte_size == len(content)
    assert facts.sha256 == hashlib.sha256(content).hexdigest()


@pytest.mark.parametrize("image_format", ["GIF", "BMP", "TIFF", "WEBP"])
def test_other_image_formats_are_rejected(image_format: str) -> None:
    assert error_code(make_image(image_format)) == "unsupported_image_type"


@pytest.mark.parametrize("content", [b"", b"hello", b"<svg></svg>", b"%PDF-1.7", b"MZ\x90\x00"])
def test_files_that_are_not_images_are_rejected(content: bytes) -> None:
    assert error_code(content) == "unsupported_image_type"


@pytest.mark.parametrize("image_format", ["PNG", "JPEG"])
def test_truncated_image_is_rejected(image_format: str) -> None:
    content = make_image(image_format, size=(400, 400))

    assert error_code(content[: len(content) // 2]) == "invalid_image"


def test_png_without_its_end_marker_is_rejected() -> None:
    assert error_code(make_image("PNG")[:-12]) == "invalid_image"


def test_png_with_one_damaged_byte_is_rejected() -> None:
    content = bytearray(make_image("PNG", size=(400, 400)))
    content[content.index(b"IDAT") + 50] ^= 0xFF

    assert error_code(bytes(content)) == "invalid_image"


@pytest.mark.parametrize("signature", [b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n"])
def test_garbage_after_a_valid_signature_is_rejected(signature: bytes) -> None:
    assert error_code(signature + b"not an image" * 100) == "invalid_image"


def test_animated_png_is_rejected() -> None:
    frames = [Image.new("RGB", (64, 64), color) for color in ("red", "blue")]
    buffer = io.BytesIO()
    frames[0].save(buffer, "PNG", save_all=True, append_images=frames[1:])

    assert error_code(buffer.getvalue()) == "animated_image"


@pytest.mark.parametrize("size", [(32, 32), (5000, 5000)])
def test_sizes_at_the_limits_are_accepted(size: tuple[int, int]) -> None:
    facts = inspect_image(io.BytesIO(make_image("PNG", size=size)))

    assert (facts.width, facts.height) == size


@pytest.mark.parametrize("size", [(31, 32), (32, 31), (5001, 5000)])
def test_sizes_beyond_the_limits_are_rejected(size: tuple[int, int]) -> None:
    assert error_code(make_image("PNG", size=size)) == "image_dimensions_not_allowed"


@pytest.mark.parametrize("side", [10_000, 60_000])
def test_small_file_claiming_huge_dimensions_is_rejected(side: int) -> None:
    content = make_png_claiming_size(side, side)

    assert len(content) < 1000
    assert error_code(content) == "image_dimensions_not_allowed"


def test_file_size_limit_is_exact() -> None:
    at_limit = make_image("JPEG").ljust(MAX_UPLOAD_BYTES, b"\0")

    assert inspect_image(io.BytesIO(at_limit)).byte_size == MAX_UPLOAD_BYTES
    assert error_code(at_limit + b"\0") == "upload_too_large"
