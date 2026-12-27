"""Decides whether an uploaded file is an acceptable image."""

import hashlib
import os
import struct
import threading
import zlib
from dataclasses import dataclass
from typing import BinaryIO

from PIL import Image, UnidentifiedImageError

from app.core.errors import ApiError, upload_too_large
from app.core.request_checks import MAX_UPLOAD_BYTES

MIN_SIDE_PIXELS = 32
MAX_PIXELS = 25_000_000

JPEG_SIGNATURE = b"\xff\xd8\xff"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

# Pillow reports damaged files through several unrelated exception types.
DAMAGED_IMAGE_ERRORS = (OSError, SyntaxError, ValueError, EOFError, struct.error, zlib.error)

# A decoded 25-megapixel image can use 100 MB of memory, so decode only two at a time.
decoding_slots = threading.BoundedSemaphore(2)


@dataclass(frozen=True)
class ImageFacts:
    """Facts measured from the file itself, never taken from the client."""

    media_type: str
    extension: str
    byte_size: int
    width: int
    height: int
    sha256: str


def inspect_image(file: BinaryIO) -> ImageFacts:
    """Check the whole file and return its facts. Raises ApiError if it is not acceptable."""
    byte_size = file.seek(0, os.SEEK_END)
    if byte_size > MAX_UPLOAD_BYTES:
        raise upload_too_large()

    file.seek(0)
    signature = file.read(len(PNG_SIGNATURE))
    if signature.startswith(JPEG_SIGNATURE):
        image_format, media_type, extension = "JPEG", "image/jpeg", "jpg"
    elif signature == PNG_SIGNATURE:
        image_format, media_type, extension = "PNG", "image/png", "png"
    else:
        raise ApiError(415, "unsupported_image_type", "Only JPEG and PNG images are supported")

    with decoding_slots:
        width, height = _decode(file, image_format)

    return ImageFacts(media_type, extension, byte_size, width, height, _sha256(file))


def _sha256(file: BinaryIO) -> str:
    digest = hashlib.sha256()
    file.seek(0)
    while chunk := file.read(1024 * 1024):
        digest.update(chunk)
    return digest.hexdigest()


def _decode(file: BinaryIO, image_format: str) -> tuple[int, int]:
    """Decode every pixel to prove that the image is complete. Returns width and height."""
    try:
        # Opening reads only the header, so the size is known before using much memory.
        file.seek(0)
        with Image.open(file, formats=[image_format]) as image:
            width, height = image.size
            _check_dimensions(width, height)
            # Some phones store extra still pictures inside a JPEG. Only PNG can be animated.
            if image_format == "PNG" and getattr(image, "is_animated", False):
                raise ApiError(422, "animated_image", "Animated images are not supported")
            image.verify()  # checks PNG checksums, after which the file must be reopened

        file.seek(0)
        with Image.open(file, formats=[image_format]) as image:
            image.load()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise _dimensions_error() from None
    except (UnidentifiedImageError, *DAMAGED_IMAGE_ERRORS) as error:
        raise ApiError(422, "invalid_image", "The image is damaged or incomplete") from error
    return width, height


def _check_dimensions(width: int, height: int) -> None:
    if min(width, height) < MIN_SIDE_PIXELS or width * height > MAX_PIXELS:
        raise _dimensions_error()


def _dimensions_error() -> ApiError:
    return ApiError(
        422,
        "image_dimensions_not_allowed",
        "The image must be at least 32 x 32 pixels and at most 25 megapixels",
    )
