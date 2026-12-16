"""Images for the document: size limit, output format, default width and data URI. Does not import Qt."""

from __future__ import annotations

import base64
import re
from collections.abc import Callable
from dataclasses import dataclass

from .page import content_px
from .schemas import IMAGE_WIDTHS

MAX_SIDE = 2000
JPEG_QUALITY = 90
WARNING_BYTES = 5 * 1024 * 1024
FORMATS = {"png": "image/png", "jpeg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}
# The same rule as SRC_IMAGEN in the editor (esquema.ts).
VALID_SRC = re.compile(r"^data:image/(?:png|jpeg|gif|webp);base64,[A-Za-z0-9+/]+={0,2}\Z")


class ImageError(ValueError):
    """An image that cannot be inserted, with a text key so the view translates it."""

    def __init__(self, key: str) -> None:
        super().__init__(key)
        self.key = key


@dataclass(frozen=True)
class LoadedImage:
    """A decoded image: format, size after the photo orientation, and the file bytes (none from the clipboard)."""

    image_format: str
    width: int
    height: int
    data: bytes = b""
    handle: object = None


@dataclass(frozen=True)
class PreparedImage:
    """An image ready for the editor: its data URI, its size in bytes and the width to insert it with."""

    src: str
    size: int
    reduced: bool
    width: str

    @property
    def heavy(self) -> bool:
        """Return whether the image makes the document much heavier (over 5 MB)."""
        return self.size > WARNING_BYTES


Encode = Callable[[LoadedImage, tuple[int, int], str, int], bytes]


def target_size(width: int, height: int) -> tuple[int, int] | None:
    """Return the reduced size when the longer side is over 2000 px, or None when it fits."""
    longest = max(width, height)
    if longest <= MAX_SIDE:
        return None
    scale = MAX_SIDE / longest
    return max(1, round(width * scale)), max(1, round(height * scale))


def output_format(image_format: str, reduced: bool) -> str:
    """Return the format to save: PNG and JPEG keep theirs; a reduced GIF or WebP, or any other format, is PNG."""
    if image_format in ("png", "jpeg"):
        return image_format
    if image_format in ("gif", "webp") and not reduced:
        return image_format
    return "png"


def default_width(width_px: int) -> str:
    """Return the largest width in % of the line that does not enlarge the image (at least 25 %)."""
    line_px = content_px()[0]
    fitting = [width for width in IMAGE_WIDTHS if line_px * int(width) / 100 <= width_px]
    return fitting[-1] if fitting else IMAGE_WIDTHS[0]


def data_uri(image_format: str, data: bytes) -> str:
    """Return the data URI for the image bytes."""
    return f"data:{FORMATS[image_format]};base64,{base64.b64encode(data).decode('ascii')}"


def prepare(image: LoadedImage, encode: Encode, from_file: bool) -> PreparedImage:
    """Return the image for the editor: reduced and encoded only when needed, else the file bytes as they are.

    A file must be PNG, JPEG, GIF or WebP; the clipboard has no file, so its image becomes PNG."""
    if from_file and image.image_format not in FORMATS:
        raise ImageError("error.imagen_formato")
    if image.width < 1 or image.height < 1:
        raise ImageError("error.imagen_leer")
    size = target_size(image.width, image.height)
    image_format = output_format(image.image_format, size is not None)
    if size is None and image.data and image_format == image.image_format:
        data = image.data
    else:
        data = encode(image, size or (image.width, image.height), image_format, JPEG_QUALITY)
    if not data:
        raise ImageError("error.imagen_leer")
    final_width = (size or (image.width, image.height))[0]
    return PreparedImage(data_uri(image_format, data), len(data), size is not None, default_width(final_width))
